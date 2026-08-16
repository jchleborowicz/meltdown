from __future__ import annotations

import datetime as dt

import pytest

from meltdown.timeparse import (
    Absolute,
    Duration,
    TimeSyntaxError,
    format_clock,
    format_remaining,
    parse_spec,
)


@pytest.mark.parametrize(
    "text,seconds",
    [("5", 300), ("90", 5400), ("5:30", 330), ("0:07", 7), ("1:05:30", 3930)],
)
def test_durations(text, seconds):
    assert parse_spec(text) == Duration(seconds)


@pytest.mark.parametrize(
    "text,spec",
    [("#17:20", Absolute(17, 20, 0)), ("#17:20:30", Absolute(17, 20, 30))],
)
def test_absolutes(text, spec):
    assert parse_spec(text) == spec


@pytest.mark.parametrize(
    "text", ["", "x", "5m", "5:70", "1:70:00", "1:2:3:4", "#24:00", "#17:60", "0", "#9"]
)
def test_rejected(text):
    with pytest.raises(TimeSyntaxError):
        parse_spec(text)


def at(hour, minute, second=0, day=16):
    return dt.datetime(2026, 8, day, hour, minute, second).timestamp()


def test_absolute_resolves_later_today():
    now = at(13, 0)
    assert Absolute(17, 20).resolve(now) == at(17, 20)


def test_absolute_past_today_means_tomorrow():
    now = at(23, 0)
    assert Absolute(7, 0).resolve(now) == at(7, 0, day=17)
    assert Absolute(7, 0).resolve(now) - now == 8 * 3600


def test_duration_resolves_from_now():
    assert Duration(300).resolve(1000.0) == 1300.0


@pytest.mark.parametrize(
    "seconds,text",
    [
        (300, "05:00"),
        (299.4, "05:00"),
        (252, "04:12"),
        (1327, "22:07"),
        (0, "00:00"),
        (3600, "1:00:00"),
        (3930, "1:05:30"),
        (-42, "-0:42"),
        (-42.6, "-0:42"),
        (-0.2, "-0:00"),
        (-3661, "-1:01:01"),
    ],
)
def test_format_remaining(seconds, text):
    assert format_remaining(seconds) == text


def test_format_clock():
    assert format_clock(at(9, 5)) == "09:05"
