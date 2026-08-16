"""Rendering the timer table.

Rows are laid out by hand rather than with a table widget so that a fired row can be
inverted edge to edge, including the gaps between columns.
"""

from __future__ import annotations

from rich.text import Text

from .model import FIRED, PAUSED, Timer
from .timeparse import format_clock, format_remaining

HEADERS = ("id", "remaining", "name", "start", "end")
GAP = "  "
EMPTY_HINT = "no timers — try:  start 5 pasta"


def _cells(timer: Timer, now: float) -> tuple[str, str, str, str, str]:
    if timer.state == PAUSED:
        remaining = "[PAUSED]"
        end = "—"
    else:
        remaining = format_remaining(timer.remaining_seconds(now))
        assert timer.end is not None
        end = format_clock(timer.end)
    return (timer.id, remaining, timer.name, format_clock(timer.start), end)


def render(timers: list[Timer], now: float) -> Text:
    """Render the whole table, fired rows inverted."""
    if not timers:
        return Text(EMPTY_HINT, style="dim")

    rows = [_cells(timer, now) for timer in timers]
    widths = [
        max(len(header), *(len(row[i]) for row in rows))
        for i, header in enumerate(HEADERS)
    ]
    # id and name read left to right; times line up on the right.
    justify = ("<", ">", "<", ">", ">")
    total = sum(widths) + len(GAP) * (len(widths) - 1)

    def line(cells: tuple[str, ...]) -> str:
        parts = [f"{c:{j}{w}}" for c, j, w in zip(cells, justify, widths)]
        return GAP.join(parts).ljust(total)

    out = Text()
    out.append(line(HEADERS), style="bold")
    for timer, cells in zip(timers, rows):
        out.append("\n")
        # Inversion is permanent: it is how you see, later, that a timer went off.
        out.append(line(cells), style="reverse" if timer.state == FIRED else "")
    return out
