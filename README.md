# TODO Manager for Microsoft To Do

**A calm macOS menu bar companion for Microsoft To Do.** See what's due today and what's overdue at a glance, and act on it in one click, without breaking your focus.

![macOS](https://img.shields.io/badge/macOS-12%2B-black?logo=apple)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Microsoft To Do](https://img.shields.io/badge/Microsoft%20To%20Do-Graph%20API-2564CF)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

![TODO Manager panel in light and dark mode, opened from the macOS menu bar](docs/screenshot.png)

---

## Why

Reminder pop-ups that steal focus get dismissed without being read. TODO Manager does the opposite: it stays in your
menu bar, shows up at the moments you choose, never takes over your keyboard, and gets out of the way when you're busy.

## Features

- **Menu bar counter**: `☑ 4 · 3 late` is always visible. Click to open, click anywhere else to close.
- **Scheduled check-ins**: the panel appears at set times (default 10:00, 14:00, 19:30) without taking keyboard focus.
  Ignored? It hides after 3 minutes and checks back 45 minutes later.
- **"Start with" focus card**: one task to start with, picked by priority (starred overdue → starred today → oldest overdue).
- **One-click actions**: complete a task, or move it to tomorrow. Changes sync to Microsoft To Do instantly.
- **Snooze**: "Later" in 30 min, 1 h or 2 h.
- **Light and dark mode**, following your macOS appearance.
- **Command-line companion** (`todo.py`): list, add, complete and delete tasks from the terminal.

## Install

Requirements: macOS, Python 3.10+ (`brew install python`), a Microsoft account.

```bash
git clone https://github.com/Jaddevvv/todo-manager-for-microsoft-todo.git
cd todo-manager-for-microsoft-todo
./install.sh
```

On first run your browser opens: sign in and approve access to your tasks. `☑` then appears in your menu bar
and starts automatically at every login.

No app registration needed: it uses Microsoft's public *Microsoft Graph Command Line Tools* client.
Work or school account? Set `TENANT=organizations` in `.env`.

## Usage

| Action | How |
|---|---|
| Open the panel | Click `☑` in the menu bar |
| Close it | Click anywhere else, press Esc, or click ✕ |
| Complete a task | Click its circle ✓ |
| Move a task to tomorrow | Hover it, click **Tomorrow →** |
| Snooze the check-in | **Later**: 30m / 1h / 2h |
| Refresh or quit | Right-click `☑` |

> ✓ and **Tomorrow →** change your real Microsoft To Do. To undo a completion, open the list in To Do,
> expand **Completed**, and untick the task.

## Configuration

Edit the CONFIG block at the top of `notify.py`, then run `./install.sh` again to apply.

| Setting | Default | Description |
|---|---|---|
| `NOTIFY_TIMES` | `["10:00", "14:00", "19:30"]` | When the panel appears on its own |
| `AUTO_CLOSE_MIN` | `3` | Minutes before an ignored panel hides |
| `IGNORED_SNOOZE_MIN` | `45` | Minutes before it checks back |
| `REFRESH_MIN` | `5` | How often the menu bar count updates |
| `PLAY_SOUND` | `False` | Soft sound when the panel appears |
| `IGNORE_TITLES` | `[]` | Task titles to never show |

Task titles you prefer to keep out of the code can go in `ignore_titles.txt`, one per line (git-ignored).

### Command line (`todo.py`)

Set the CONFIG block at the top of `todo.py`, then run `.venv/bin/python todo.py`:

```python
ACTION = "add"              # lists | tasks | all | today | add | complete | delete
LIST_NAME = "Tasks"
TASK_TITLE = "Send Q4 report"
TASK_DUE = "2026-12-10"
TASK_IMPORTANT = True
```

## Privacy & security

- Runs entirely on your Mac and talks only to Microsoft Graph (`graph.microsoft.com`).
- Requests a single permission: `Tasks.ReadWrite`.
- Your sign-in token is stored locally in `token_cache.json` (git-ignored). Never share or commit it.
- No analytics, no telemetry, no third-party servers.

## Uninstall

```bash
./uninstall.sh
```

This stops the app and removes auto-start. Delete the folder to remove everything, including your local sign-in.

## Troubleshooting

| Problem | Fix |
|---|---|
| Menu bar shows `☑ sign in` | Run `.venv/bin/python todo.py` once to sign in again |
| Nothing in the menu bar | Run `./install.sh` again, then check `reminder.log` |
| Wrong times or dates | Set `LOCAL_TZ` in `todo.py` (empty = your Mac's timezone) |

## License

[MIT](LICENSE): free to use, modify and share.

---

*Not affiliated with or endorsed by Microsoft. Microsoft To Do is a trademark of Microsoft Corporation.*
