from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .model import FIRED, PAUSED, RUNNING, Timer, TimerStore

VERSION = 1

DEFAULT_PATH = Path.home() / "meltdown/config.json"


def load(path: Path = DEFAULT_PATH, now: float | None = None) -> TimerStore:
    """Restore timers, accounting for the wall-clock time the app was closed for.

    A corrupt or unreadable file is treated as "no timers" rather than a crash.
    """
    now = time.time() if now is None else now
    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError):
        return TimerStore()

    store = TimerStore()
    for entry in raw.get("timers", []):
        try:
            timer = Timer.from_dict(entry)
        except (KeyError, TypeError, ValueError):
            continue
        if timer.state == RUNNING and timer.end is not None and timer.end <= now:
            # It went off while we were away: show the overtime, but stay quiet.
            timer.fire()
            timer.acked = True
        elif timer.state == FIRED:
            timer.acked = True
        elif timer.state not in (RUNNING, PAUSED):
            continue
        store.timers.append(timer)
    return store


def save(store: TimerStore, path: Path = DEFAULT_PATH) -> None:
    """Write the store out atomically, so a crash mid-write can't lose the file."""
    payload = {
        "version": VERSION,
        "timers": [timer.to_dict() for timer in store.timers],
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp.write_text(json.dumps(payload, indent=2))
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
