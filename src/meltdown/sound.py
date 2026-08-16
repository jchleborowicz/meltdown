"""The alarm: one bundled sound, played through whatever the system has."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ALARM_PATH = Path(__file__).with_name("assets") / "alarm.wav"

#: Players tried in order; the first one present on PATH wins.
PLAYERS: tuple[tuple[str, list[str]], ...] = (
    ("paplay", []),
    ("aplay", ["-q"]),
    ("afplay", []),
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("play", ["-q"]),
)


def find_player() -> list[str] | None:
    """The command prefix for the first available player, or `None`."""
    for name, args in PLAYERS:
        path = shutil.which(name)
        if path:
            return [path, *args]
    return None


class Alarm:
    """Plays the alarm sound, at most one at a time.

    Several fired-but-unacknowledged timers share one alarm: a request that arrives
    while the previous sound is still playing is dropped rather than layered on top.
    """

    def __init__(self, path: Path = ALARM_PATH) -> None:
        self.path = path
        self._player = find_player()
        self._process: subprocess.Popen | None = None

    @property
    def uses_bell(self) -> bool:
        return self._player is None or not self.path.exists()

    def play(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return  # still sounding
        if self.uses_bell:
            self._bell()
            return
        assert self._player is not None
        try:
            self._process = subprocess.Popen(
                [*self._player, str(self.path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            # The player vanished or refused to start; fall back for good.
            self._player = None
            self._bell()

    @staticmethod
    def _bell() -> None:
        try:
            sys.__stdout__.write("\a")
            sys.__stdout__.flush()
        except (OSError, AttributeError, ValueError):
            pass

    def stop(self) -> None:
        """Stop any sound in flight, e.g. on exit."""
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
        self._process = None
