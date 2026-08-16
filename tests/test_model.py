from __future__ import annotations

import datetime as dt

import pytest

from meltdown import storage
from meltdown.commands import execute
from meltdown.ids import next_free_id
from meltdown.model import FIRED, PAUSED, RUNNING, TimerStore
from meltdown.timeparse import Absolute, Duration

NOW = dt.datetime(2026, 8, 16, 13, 0).timestamp()


@pytest.fixture
def store():
    return TimerStore()


def ids(store, now=NOW):
    return [t.id for t in store.in_display_order(now)]


# -- ids ------------------------------------------------------------------


def test_ids_start_at_a_and_roll_over_after_z():
    used = []
    for _ in range(27):
        used.append(next_free_id(used))
    assert used[:3] == ["a", "b", "c"]
    assert used[25:27] == ["z", "aa"]


def test_freed_ids_are_reused(store):
    for _ in range(3):
        store.create(Duration(60), "", NOW)
    store.delete("b")
    assert store.create(Duration(60), "", NOW).id == "b"


# -- commands -------------------------------------------------------------


def test_start_creates_a_timer_with_a_name_containing_spaces(store):
    assert execute(store, "start 5 pasta with sauce", NOW).changed
    timer = store.get("a")
    assert (timer.name, timer.state, timer.end) == (
        "pasta with sauce",
        RUNNING,
        NOW + 300,
    )


def test_name_is_optional(store):
    execute(store, "start 5", NOW)
    assert store.get("a").name == ""


def test_start_with_a_letter_resumes_a_paused_timer(store):
    execute(store, "start 5 tea", NOW)
    execute(store, "stop a", NOW + 60)
    assert store.get("a").state == PAUSED
    assert store.get("a").remaining == 240
    assert store.get("a").end is None

    execute(store, "start a", NOW + 600)
    assert store.get("a").state == RUNNING
    assert store.get("a").end == NOW + 840


def test_stop_of_a_fired_timer_is_refused(store):
    execute(store, "start 5", NOW)
    store.tick(NOW + 300)
    result = execute(store, "stop a", NOW + 301)
    assert result.error and not result.changed
    assert store.get("a").state == FIRED


@pytest.mark.parametrize(
    "line",
    ["frobnicate", "start 5x", "start #99:00", "stop q", "del q", "restart q", "ack q"],
)
def test_errors_change_nothing(store, line):
    execute(store, "start 5 keep", NOW)
    before = [t.to_dict() for t in store]
    result = execute(store, line, NOW)
    assert result.error and not result.changed
    assert [t.to_dict() for t in store] == before


def test_del_removes_only_the_named_timer(store):
    execute(store, "start 5 a", NOW)
    execute(store, "start 6 b", NOW)
    assert execute(store, "del a", NOW).changed
    assert ids(store) == ["b"]


def test_restart_reruns_a_duration_from_now(store):
    execute(store, "start 5 eggs", NOW)
    store.tick(NOW + 300)
    execute(store, "restart a", NOW + 400)
    timer = store.get("a")
    assert (timer.state, timer.start, timer.end) == (RUNNING, NOW + 400, NOW + 700)
    assert not timer.acked


def test_restart_rearms_an_absolute_timer_for_the_same_wall_clock(store):
    execute(store, "start #17:20 pickup", NOW)
    fires_at = store.get("a").end
    store.tick(fires_at)
    execute(store, "restart a", fires_at + 60)
    assert store.get("a").end == fires_at + 86400


def test_restart_works_on_a_paused_timer(store):
    execute(store, "start 5 x", NOW)
    execute(store, "stop a", NOW + 60)
    execute(store, "restart a", NOW + 100)
    assert store.get("a").state == RUNNING
    assert store.get("a").end == NOW + 400


def test_ack_silences_but_keeps_the_timer_fired(store):
    execute(store, "start 5 eggs", NOW)
    store.tick(NOW + 300)
    assert execute(store, "ack a", NOW + 301).changed
    assert store.get("a").state == FIRED
    assert store.unacked() == []


def test_bare_ack_silences_every_fired_timer(store):
    execute(store, "start 1 a", NOW)
    execute(store, "start 2 b", NOW)
    execute(store, "start 90 c", NOW)
    store.tick(NOW + 130)
    assert len(store.unacked()) == 2
    execute(store, "ack", NOW + 130)
    assert store.unacked() == []
    assert store.get("c").state == RUNNING


def test_quit_asks_to_exit(store):
    assert execute(store, "quit", NOW).quit


# -- ticking and sorting --------------------------------------------------


def test_tick_reports_only_newly_fired_timers(store):
    execute(store, "start 1 a", NOW)
    assert store.tick(NOW + 30) == []
    assert [t.id for t in store.tick(NOW + 60)] == ["a"]
    assert store.tick(NOW + 61) == []


def test_paused_timers_never_fire(store):
    execute(store, "start 1 a", NOW)
    execute(store, "stop a", NOW + 10)
    assert store.tick(NOW + 600) == []
    assert store.get("a").state == PAUSED


def test_sort_order_is_fired_then_running_then_paused(store):
    execute(store, "start 10 food", NOW)  # a
    execute(store, "start 30 tea", NOW)  # b
    execute(store, "start 3 eggs", NOW)  # c
    execute(store, "start 25 laundry", NOW)  # d
    execute(store, "start 2 toast", NOW)  # e
    execute(store, "stop b", NOW)
    later = NOW + 5 * 60
    store.tick(later)
    # c and e have fired; e is the more overdue of the two.
    assert ids(store, later) == ["e", "c", "a", "d", "b"]


def test_paused_timers_sort_last_in_id_order(store):
    for _ in range(3):
        execute(store, "start 5", NOW)
    for timer_id in ("a", "b", "c"):
        execute(store, f"stop {timer_id}", NOW)
    assert ids(store) == ["a", "b", "c"]


# -- persistence ----------------------------------------------------------


def test_round_trip_preserves_timers(tmp_path, store):
    execute(store, "start 5 pasta", NOW)
    execute(store, "start #17:20 pickup", NOW)
    execute(store, "start 9 tea", NOW)
    execute(store, "stop c", NOW + 60)
    path = tmp_path / "state.json"
    storage.save(store, path)

    restored = storage.load(path, now=NOW + 120)
    assert [t.to_dict() for t in restored] == [t.to_dict() for t in store]
    assert restored.get("b").spec == Absolute(17, 20, 0)


def test_running_timer_that_expired_while_closed_comes_back_fired_and_silent(
    tmp_path, store
):
    execute(store, "start 5 eggs", NOW)
    path = tmp_path / "state.json"
    storage.save(store, path)

    restored = storage.load(path, now=NOW + 342)
    timer = restored.get("a")
    assert timer.state == FIRED
    assert timer.remaining_seconds(NOW + 342) == -42
    assert restored.unacked() == []  # no alarm for timers that fired while away


def test_running_timer_still_in_the_future_keeps_counting_down(tmp_path, store):
    execute(store, "start 5 eggs", NOW)
    path = tmp_path / "state.json"
    storage.save(store, path)

    restored = storage.load(path, now=NOW + 60)
    assert restored.get("a").state == RUNNING
    assert restored.get("a").remaining_seconds(NOW + 60) == 240


def test_paused_timer_comes_back_with_the_same_remaining_time(tmp_path, store):
    execute(store, "start 5 tea", NOW)
    execute(store, "stop a", NOW + 60)
    path = tmp_path / "state.json"
    storage.save(store, path)

    restored = storage.load(path, now=NOW + 99999)
    assert restored.get("a").state == PAUSED
    assert restored.get("a").remaining_seconds(NOW + 99999) == 240


def test_missing_or_corrupt_file_yields_an_empty_store(tmp_path):
    assert len(storage.load(tmp_path / "nope.json", now=NOW)) == 0
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert len(storage.load(bad, now=NOW)) == 0
