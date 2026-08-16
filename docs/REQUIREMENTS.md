# meltdown — requirements

A terminal timer app. A table of live timers on top, a prompt line at the bottom.

## Stack

- Python + [Textual](https://textual.textualize.io/).
- State persists to `~/meltdown/config.json` and is restored on launch (see [Persistence](#persistence)).

## Layout

```
 id  remaining   name        start    end
 c     -0:42     eggs        13:02    13:05     <- fired, inverted
 a     04:12     food        13:01    13:10
 d     22:07     laundry     13:04    13:30
 b    [PAUSED]   tea         13:00      —

> start 5 pasta
```

- The table redraws ~4×/second; times are shown at second granularity.
- Columns: `id`, `remaining`, `name`, `start time`, `end time`.
- `remaining` is `M:SS`, or `H:MM:SS` once an hour or more remains.
- Times in `start`/`end` are `HH:MM` local, 24h.

## Timer states

| state | meaning |
|---|---|
| `running` | counting down |
| `paused` | frozen; keeps its remaining time, has no end time |
| `fired` | reached zero; counts **up** showing overtime as a negative value (`-0:42`) |

- A **fired** row is displayed with inverted colors, permanently — inversion is how you
  see, later, that the timer went off. `ack` silences the sound but does not clear it.
- A **paused** row shows `[PAUSED]` in `remaining` and `—` in `end`.
- Fired and paused timers are never removed automatically. Only `del` removes a timer.

## Sorting

Sorted by the moment the timer fires / fired, soonest first. In practice:

1. Fired timers, most overdue first (their remaining is the most negative).
2. Running timers, soonest to fire first.
3. Paused timers last (no end time to sort by), in id order.

## Ids

- Ids are `a`, `b`, `c`, … `z`, then `aa`, `ab`, ….
- A new timer takes the lowest currently-unused id, so ids freed by `del` are reused.
- Ids are stable for the lifetime of a timer — sorting never renumbers rows.

## Time syntax

Used by `start <time> [name]`.

| input | meaning |
|---|---|
| `5` | 5 minutes |
| `5:30` | 5 minutes 30 seconds |
| `1:05:30` | 1 hour 5 minutes 30 seconds |
| `#17:20` | fires at 17:20 local time |
| `#17:20:30` | fires at 17:20:30 local time |

- Bare number = minutes. Colon form is smallest-unit-last (`m:ss`, `h:mm:ss`).
- `#` means an absolute wall-clock moment. If that moment is already past today, it is
  taken as tomorrow (`#7:00` typed at 23:00 fires in 8 hours).

## Commands

| command | effect |
|---|---|
| `start <time> [name]` | start a new timer; name may contain spaces and is optional |
| `start <id>` | resume a paused timer |
| `stop <id>` | pause a running timer |
| `restart <id>` | restart a timer from its original duration, whatever state it is in |
| `del <id>` | delete a timer |
| `ack [id]` | silence the alarm; with no id, silences all fired timers |
| `quit` | exit the app |

- Multiple timers may run at once; there is no limit.
- `start` disambiguates by first character: a digit or `#` means a new timer, a letter
  means an id to resume. So a timer cannot be named such that this is ambiguous —
  the name always comes *after* the time.
- `restart` on a `#17:20` timer re-arms it for the same wall-clock time (tomorrow if
  that has passed); on a duration timer it re-runs the same duration from now.
- An unrecognised command, bad time syntax, or unknown id prints an error line above the
  prompt and changes nothing.

## Alarm

- When a timer reaches zero it plays a sound and its row inverts.
- The sound **repeats every 5 seconds** until acknowledged with `ack`.
- Several fired-but-unacknowledged timers produce one alarm sound, not overlapping ones.
- Sound is a bundled short audio file played through the system player, falling back to
  the terminal bell (`\a`) if no player is available.

## Persistence

- Timers are written to `~/.config/meltdown/config.json` on every change and on exit.
- On launch the file is restored with elapsed wall-clock time accounted for:
  - a running timer whose end time has passed comes back as `fired` (silently — no
    alarm sound for timers that fired while the app was closed), showing its overtime;
  - a running timer still in the future resumes counting down;
  - a paused timer comes back paused with the same remaining time.

## Out of scope (v1)

- Editing a timer's name or duration in place.
- Notifications outside the terminal (desktop notifications, etc.).
- Configuration file / custom sounds / colour themes.
