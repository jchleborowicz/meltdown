"""The prompt language: `start`, `stop`, `restart`, `del`, `ack`, `quit`."""

from __future__ import annotations

from dataclasses import dataclass

from .model import FIRED, PAUSED, RUNNING, TimerStore
from .timeparse import TimeSyntaxError, parse_spec


@dataclass
class Result:
    """What a command did. `error` is shown above the prompt and nothing changed."""

    error: str | None = None
    changed: bool = False
    quit: bool = False


OK = Result()


def execute(store: TimerStore, line: str, now: float) -> Result:
    """Run one prompt line against the store."""
    line = line.strip()
    if not line:
        return OK
    verb, _, rest = line.partition(" ")
    rest = rest.strip()
    handler = _HANDLERS.get(verb.lower())
    if handler is None:
        return Result(error=f"unknown command: {verb}")
    return handler(store, rest, now)


def _start(store: TimerStore, rest: str, now: float) -> Result:
    if not rest:
        return Result(error="usage: start <time> [name] | start <id>")
    # A digit or `#` starts a new timer; a letter names a paused timer to resume.
    if rest[0].isdigit() or rest[0] == "#":
        arg, _, name = rest.partition(" ")
        try:
            spec = parse_spec(arg)
        except TimeSyntaxError as exc:
            return Result(error=str(exc))
        store.create(spec, name.strip(), now)
        return Result(changed=True)

    timer_id = rest.split(" ")[0]
    timer = store.get(timer_id)
    if timer is None:
        return Result(error=f"no such timer: {timer_id}")
    if timer.state != PAUSED:
        return Result(error=f"timer {timer_id} is not paused")
    timer.resume(now)
    return Result(changed=True)


def _stop(store: TimerStore, rest: str, now: float) -> Result:
    timer = store.get(rest)
    if not rest:
        return Result(error="usage: stop <id>")
    if timer is None:
        return Result(error=f"no such timer: {rest}")
    if timer.state == PAUSED:
        return Result(error=f"timer {rest} is already paused")
    if timer.state == FIRED:
        # Pausing would hide the overtime and the fired marker; refuse instead.
        return Result(error=f"timer {rest} has fired; use restart or del")
    timer.pause(now)
    return Result(changed=True)


def _restart(store: TimerStore, rest: str, now: float) -> Result:
    if not rest:
        return Result(error="usage: restart <id>")
    timer = store.get(rest)
    if timer is None:
        return Result(error=f"no such timer: {rest}")
    timer.restart(now)
    return Result(changed=True)


def _delete(store: TimerStore, rest: str, now: float) -> Result:
    if not rest:
        return Result(error="usage: del <id>")
    if not store.delete(rest):
        return Result(error=f"no such timer: {rest}")
    return Result(changed=True)


def _ack(store: TimerStore, rest: str, now: float) -> Result:
    if not rest:
        targets = store.unacked()
        if not targets:
            return Result(error="nothing to acknowledge")
    else:
        timer = store.get(rest)
        if timer is None:
            return Result(error=f"no such timer: {rest}")
        if timer.state != FIRED:
            return Result(error=f"timer {rest} has not fired")
        targets = [timer]
    for timer in targets:
        timer.acked = True
    return Result(changed=True)


def _quit(store: TimerStore, rest: str, now: float) -> Result:
    return Result(quit=True)


_HANDLERS = {
    "start": _start,
    "+": _start,
    "stop": _stop,
    "restart": _restart,
    "r": _restart,
    "del": _delete,
    "d": _delete,
    "ack": _ack,
    "a": _ack,
    "quit": _quit,
    "q": _quit,
}

__all__ = ["Result", "execute", "RUNNING", "PAUSED", "FIRED"]
