"""Timers and the store that owns them. No UI, no I/O — all of it is testable."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .ids import id_order, next_free_id
from .timeparse import Absolute, Duration, Spec

RUNNING = "running"
PAUSED = "paused"
FIRED = "fired"


@dataclass
class Timer:
    id: str
    name: str
    spec: Spec
    state: str
    start: float
    #: Epoch moment the timer fires (or fired). `None` while paused.
    end: float | None = None
    #: Seconds left, frozen while paused. `None` in every other state.
    remaining: float | None = None
    #: A fired timer stays inverted forever; `acked` only silences the sound.
    acked: bool = False

    def remaining_seconds(self, now: float) -> float:
        """Seconds left; negative once the timer has fired."""
        if self.state == PAUSED:
            assert self.remaining is not None
            return self.remaining
        assert self.end is not None
        return self.end - now

    def sort_key(self, now: float) -> tuple[int, float, tuple[int, str]]:
        """Soonest to fire first; paused timers last, in id order.

        Fired timers all have an `end` in the past, so ordering running and fired
        timers together by `end` already puts the most overdue at the top.
        """
        if self.state == PAUSED:
            return (1, 0.0, id_order(self.id))
        assert self.end is not None
        return (0, self.end, id_order(self.id))

    # -- state transitions ------------------------------------------------

    def pause(self, now: float) -> None:
        self.remaining = self.remaining_seconds(now)
        self.end = None
        self.state = PAUSED

    def resume(self, now: float) -> None:
        assert self.remaining is not None
        self.end = now + self.remaining
        self.remaining = None
        self.state = RUNNING

    def restart(self, now: float) -> None:
        """Re-arm from the original spec, whatever state the timer is in."""
        self.start = now
        self.end = self.spec.resolve(now)
        self.remaining = None
        self.state = RUNNING
        self.acked = False

    def fire(self) -> None:
        self.state = FIRED

    # -- persistence ------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "spec": _spec_to_dict(self.spec),
            "state": self.state,
            "start": self.start,
            "end": self.end,
            "remaining": self.remaining,
            "acked": self.acked,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Timer:
        return cls(
            id=str(data["id"]),
            name=str(data.get("name", "")),
            spec=_spec_from_dict(data["spec"]),
            state=str(data["state"]),
            start=float(data["start"]),
            end=None if data.get("end") is None else float(data["end"]),
            remaining=(
                None if data.get("remaining") is None else float(data["remaining"])
            ),
            acked=bool(data.get("acked", False)),
        )


def _spec_to_dict(spec: Spec) -> dict[str, Any]:
    if isinstance(spec, Duration):
        return {"kind": "duration", "seconds": spec.seconds}
    return {
        "kind": "absolute",
        "hour": spec.hour,
        "minute": spec.minute,
        "second": spec.second,
    }


def _spec_from_dict(data: dict[str, Any]) -> Spec:
    if data.get("kind") == "absolute":
        return Absolute(
            int(data["hour"]), int(data["minute"]), int(data.get("second", 0))
        )
    return Duration(int(data["seconds"]))


@dataclass
class TimerStore:
    timers: list[Timer] = field(default_factory=list)

    def __iter__(self):
        return iter(self.timers)

    def __len__(self) -> int:
        return len(self.timers)

    def get(self, timer_id: str) -> Timer | None:
        for timer in self.timers:
            if timer.id == timer_id:
                return timer
        return None

    def create(self, spec: Spec, name: str, now: float) -> Timer:
        timer = Timer(
            id=next_free_id(t.id for t in self.timers),
            name=name,
            spec=spec,
            state=RUNNING,
            start=now,
            end=spec.resolve(now),
        )
        self.timers.append(timer)
        return timer

    def delete(self, timer_id: str) -> bool:
        timer = self.get(timer_id)
        if timer is None:
            return False
        self.timers.remove(timer)
        return True

    def in_display_order(self, now: float) -> list[Timer]:
        return sorted(self.timers, key=lambda t: t.sort_key(now))

    def tick(self, now: float) -> list[Timer]:
        """Move any running timers that reached zero into `fired`.

        Returns the timers that fired on this tick.
        """
        just_fired = []
        for timer in self.timers:
            if timer.state == RUNNING and timer.remaining_seconds(now) <= 0:
                timer.fire()
                just_fired.append(timer)
        return just_fired

    def unacked(self) -> list[Timer]:
        return [t for t in self.timers if t.state == FIRED and not t.acked]
