from __future__ import annotations

import datetime as dt

from meltdown import table
from meltdown.commands import execute
from meltdown.model import TimerStore

NOW = dt.datetime(2026, 8, 16, 13, 5).timestamp()


def build():
    store = TimerStore()
    start = dt.datetime(2026, 8, 16, 13, 1).timestamp()
    execute(store, "start 9 food", start)  # a, fires 13:10
    execute(store, "start 90 tea", start - 60)  # b, paused
    execute(store, "start 3 eggs", start + 60)  # c, fired at 13:05
    execute(store, "start 26 laundry", start + 180)  # d, fires 13:30
    execute(store, "stop b", start)
    store.tick(NOW + 42)
    return store


def test_layout_matches_the_spec():
    store = build()
    now = NOW + 42  # 13:05:42
    rendered = table.render(store.in_display_order(now), now)
    assert rendered.plain.splitlines() == [
        "id  remaining  name     start    end",
        "c       -0:42  eggs     13:02  13:05",
        "a       04:18  food     13:01  13:10",
        "d       24:18  laundry  13:04  13:30",
        "b    [PAUSED]  tea      13:00      —",
    ]


def test_fired_rows_are_inverted():
    store = build()
    now = NOW + 42
    rendered = table.render(store.in_display_order(now), now)
    inverted = {
        rendered.plain[span.start : span.end].split()[0]
        for span in rendered.spans
        if span.style == "reverse"
    }
    assert inverted == {"c"}


def test_empty_table_shows_a_hint():
    assert table.render([], NOW).plain == table.EMPTY_HINT
