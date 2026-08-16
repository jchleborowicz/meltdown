# meltdown

A terminal timer app: a table of live timers on top, a prompt line at the bottom.
See [REQ.md](docs/REQUIREMENTS.md) for the full specification.

```
 id  remaining  name     start    end
 c       -0:42  eggs     13:02  13:05     <- fired, inverted
 a       04:18  pasta    13:01  13:10
 d       24:18  laundry  13:04  13:30
 b    [PAUSED]  tea      13:00      —

> start 5 pasta
```

## Install

```sh
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Run

```sh
.venv/bin/meltdown      # or: .venv/bin/python -m meltdown
```

## Commands

| command | effect |
|---|---|
| `start <time> [name]` | start a new timer |
| `start <id>` | resume a paused timer |
| `stop <id>` | pause a running timer |
| `restart <id>` | restart from the original duration |
| `del <id>` | delete a timer |
| `ack [id]` | silence the alarm (all fired timers if no id) |
| `quit` | exit (`ctrl+c` also works) |

Times: `5` = 5 minutes, `5:30` = 5m30s, `1:05:30` = 1h5m30s, `#17:20` = at 17:20
local (tomorrow if that is already past).

State lives in `~/.config/meltdown/config.json` and is restored on launch, with the time the app was
closed for accounted for.

## Layout

| module | role                                                   |
|---|--------------------------------------------------------|
| `timeparse.py` | the time syntax, and formatting times back out         |
| `ids.py` | `a`…`z`, `aa`… ids, lowest free one reused             |
| `model.py` | `Timer` and `TimerStore`: states, ticking, sort order  |
| `commands.py` | the prompt language                                    |
| `storage.py` | `~/.config/meltdown/config.json`              |
| `table.py` | rendering the table, including the inverted fired rows |
| `sound.py` | the bundled alarm and the system player that plays it  |
| `app.py` | the Textual app wiring the above together              |

Everything except `app.py` is UI-free and covered by `tests/`.

## Tests

```sh
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```
