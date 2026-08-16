"""The Textual application: a table of live timers on top, a prompt at the bottom."""

from __future__ import annotations

import time
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Input, Label, Static

from . import commands, storage, table
from .sound import Alarm

#: The table redraws four times a second; times show at second granularity.
TICK = 0.25
#: The alarm repeats this often until acknowledged.
ALARM_PERIOD = 5.0


class MeltdownApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }
    #timers {
        height: 1fr;
        padding: 1 1 0 1;
    }
    #error {
        height: auto;
        padding: 0 1;
        color: $error;
    }
    #error.hidden {
        display: none;
    }
    #prompt {
        height: 1;
        padding: 0 1;
    }
    #prompt-marker {
        width: 2;
    }
    #prompt Input {
        border: none;
        height: 1;
        padding: 0;
        background: transparent;
    }
    """

    BINDINGS = [("ctrl+c", "quit", "Quit"), ("ctrl+q", "quit", "Quit")]

    def __init__(self, path: Path = storage.DEFAULT_PATH) -> None:
        super().__init__()
        self.path = path
        self.store = storage.load(path)
        self.alarm = Alarm()
        self._next_alarm = 0.0

    def compose(self) -> ComposeResult:
        yield Static(id="timers")
        yield Static("", id="error", classes="hidden")
        with Horizontal(id="prompt"):
            yield Label(">", id="prompt-marker")
            yield Input(placeholder="start 5 pasta")

    def on_mount(self) -> None:
        self.query_one(Input).focus()
        self.refresh_table()
        self.set_interval(TICK, self.tick)

    # -- the clock --------------------------------------------------------

    def tick(self) -> None:
        now = time.time()
        if self.store.tick(now):
            # Something just reached zero: sound off immediately, then persist.
            self._next_alarm = 0.0
            self.save()
        self.sound_alarm(now)
        self.refresh_table(now)

    def sound_alarm(self, now: float) -> None:
        if not self.store.unacked():
            # Nothing pending, so the next timer to fire alarms straight away.
            self._next_alarm = 0.0
            return
        if now >= self._next_alarm:
            self.alarm.play()
            self._next_alarm = now + ALARM_PERIOD

    def refresh_table(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        self.query_one("#timers", Static).update(
            table.render(self.store.in_display_order(now), now)
        )

    # -- the prompt -------------------------------------------------------

    def on_input_submitted(self, event: Input.Submitted) -> None:
        line = event.value
        event.input.value = ""
        result = commands.execute(self.store, line, time.time())
        self.show_error(result.error)
        if result.changed:
            self.save()
            self.refresh_table()
        if result.quit:
            self.exit()

    def show_error(self, message: str | None) -> None:
        error = self.query_one("#error", Static)
        error.update(message or "")
        error.set_class(message is None, "hidden")

    # -- persistence ------------------------------------------------------

    def save(self) -> None:
        storage.save(self.store, self.path)

    def on_unmount(self) -> None:
        self.save()
        self.alarm.stop()
