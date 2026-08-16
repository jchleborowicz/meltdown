from __future__ import annotations

import datetime as dt

import pytest

from meltdown import sound
from meltdown.app import ALARM_PERIOD, MeltdownApp
from meltdown.commands import execute

NOW = dt.datetime(2026, 8, 16, 13, 0).timestamp()


class FakeAlarm:
    def __init__(self):
        self.plays = 0

    def play(self):
        self.plays += 1

    def stop(self):
        pass


@pytest.fixture
def app(tmp_path):
    app = MeltdownApp(path=tmp_path / "state.json")
    app.alarm = FakeAlarm()
    return app


def fire(app, seconds, now=NOW):
    execute(app.store, f"start 0:{seconds:02d}", now)
    app.store.tick(now + seconds)


def test_alarm_repeats_every_five_seconds_until_acked(app):
    fire(app, 10)
    fired_at = NOW + 10

    app.sound_alarm(fired_at)
    assert app.alarm.plays == 1

    # Quiet in between.
    app.sound_alarm(fired_at + ALARM_PERIOD - 0.25)
    assert app.alarm.plays == 1

    app.sound_alarm(fired_at + ALARM_PERIOD)
    assert app.alarm.plays == 2

    execute(app.store, "ack", fired_at + ALARM_PERIOD)
    app.sound_alarm(fired_at + 2 * ALARM_PERIOD)
    assert app.alarm.plays == 2


def test_several_fired_timers_share_one_alarm(app):
    execute(app.store, "start 0:10 a", NOW)
    execute(app.store, "start 0:10 b", NOW)
    execute(app.store, "start 0:10 c", NOW)
    app.store.tick(NOW + 10)

    app.sound_alarm(NOW + 10)
    assert app.alarm.plays == 1


def test_a_newly_fired_timer_alarms_immediately(app):
    fire(app, 10)
    app.sound_alarm(NOW + 10)
    execute(app.store, "ack", NOW + 11)

    execute(app.store, "start 0:20 later", NOW)
    app.store.tick(NOW + 20)
    app.sound_alarm(NOW + 20)  # not made to wait out the previous period
    assert app.alarm.plays == 2


class FakeProcess:
    def __init__(self, alive=True):
        self.alive = alive

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive = False


def test_alarm_does_not_layer_sounds(tmp_path, monkeypatch):
    spawned = []

    def fake_popen(args, **kwargs):
        spawned.append(args)
        return FakeProcess()

    monkeypatch.setattr(sound.subprocess, "Popen", fake_popen)
    alarm = sound.Alarm()
    if alarm.uses_bell:
        pytest.skip("no system player available")

    alarm.play()
    alarm.play()
    assert len(spawned) == 1

    alarm._process.alive = False  # sound finished
    alarm.play()
    assert len(spawned) == 2


def test_alarm_falls_back_to_the_bell_without_a_player(monkeypatch):
    monkeypatch.setattr(sound.shutil, "which", lambda name: None)
    alarm = sound.Alarm()
    assert alarm.uses_bell
    alarm.play()  # must not raise


def test_bundled_sound_is_present():
    assert sound.ALARM_PATH.exists()
