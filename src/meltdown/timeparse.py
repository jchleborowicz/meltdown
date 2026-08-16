"""Parsing and formatting of the time syntax used by the `start` command."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


class TimeSyntaxError(ValueError):
    """Raised when a time argument cannot be understood."""


@dataclass(frozen=True)
class Duration:
    """A relative amount of time, e.g. `5`, `5:30`, `1:05:30`."""

    seconds: int

    def resolve(self, now: float) -> float:
        """The epoch moment this spec fires at, starting from `now`."""
        return now + self.seconds


@dataclass(frozen=True)
class Absolute:
    """A wall-clock moment, e.g. `#17:20`, `#17:20:30`."""

    hour: int
    minute: int
    second: int = 0

    def resolve(self, now: float) -> float:
        """The next epoch moment matching this wall-clock time, today or tomorrow."""
        local = dt.datetime.fromtimestamp(now)
        target = local.replace(
            hour=self.hour, minute=self.minute, second=self.second, microsecond=0
        )
        if target.timestamp() <= now:
            target += dt.timedelta(days=1)
        return target.timestamp()


Spec = Duration | Absolute


def parse_spec(text: str) -> Spec:
    """Parse a time argument into a `Duration` or an `Absolute`.

    Raises `TimeSyntaxError` for anything unrecognised.
    """
    text = text.strip()
    if not text:
        raise TimeSyntaxError("missing time")
    if text.startswith("#"):
        return _parse_absolute(text[1:])
    return _parse_duration(text)


def _parts(text: str, what: str) -> list[int]:
    if not text:
        raise TimeSyntaxError(f"bad {what}: empty")
    out = []
    for part in text.split(":"):
        if not part.isdigit():
            raise TimeSyntaxError(f"bad {what}: {text!r}")
        out.append(int(part))
    return out


def _parse_duration(text: str) -> Duration:
    parts = _parts(text, "duration")
    if len(parts) == 1:
        # A bare number is minutes.
        seconds = parts[0] * 60
    elif len(parts) == 2:
        minutes, secs = parts
        _check_range(secs, 59, "seconds", text)
        seconds = minutes * 60 + secs
    elif len(parts) == 3:
        hours, minutes, secs = parts
        _check_range(minutes, 59, "minutes", text)
        _check_range(secs, 59, "seconds", text)
        seconds = hours * 3600 + minutes * 60 + secs
    else:
        raise TimeSyntaxError(f"bad duration: {text!r}")
    if seconds <= 0:
        raise TimeSyntaxError("duration must be greater than zero")
    return Duration(seconds)


def _parse_absolute(text: str) -> Absolute:
    parts = _parts(text, "time of day")
    if len(parts) == 2:
        hour, minute, second = parts[0], parts[1], 0
    elif len(parts) == 3:
        hour, minute, second = parts
    else:
        raise TimeSyntaxError(f"bad time of day: #{text}")
    _check_range(hour, 23, "hour", "#" + text)
    _check_range(minute, 59, "minutes", "#" + text)
    _check_range(second, 59, "seconds", "#" + text)
    return Absolute(hour, minute, second)


def _check_range(value: int, maximum: int, what: str, text: str) -> None:
    if value > maximum:
        raise TimeSyntaxError(f"bad {what} in {text!r}")


def format_remaining(seconds: float) -> str:
    """Render a remaining time at second granularity.

    Positive values count down (`04:12`, `1:05:30`); once a timer has fired the value
    goes negative and shows overtime (`-0:42`).
    """
    if seconds >= 0:
        # Count down: a timer with 4:11.4 left still has "4:12" showing.
        total = int(-(-seconds // 1))  # ceil
        sign = ""
    else:
        # Count up: overtime only ticks over once the full second has elapsed.
        total = int(-seconds)
        sign = "-"
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{sign}{hours}:{minutes:02d}:{secs:02d}"
    if sign:
        return f"-{minutes}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_clock(epoch: float) -> str:
    """Render an epoch moment as local `HH:MM`, 24h."""
    return dt.datetime.fromtimestamp(epoch).strftime("%H:%M")
