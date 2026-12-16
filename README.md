# TODO Manager for Microsoft To Do

**A calm menu bar / tray companion for Microsoft To Do, on macOS, Windows and Linux.** See what's due today and what's overdue at a glance, and act on it in one click, without breaking your focus.

![macOS](https://img.shields.io/badge/macOS-12%2B-black?logo=apple)
![Windows](https://img.shields.io/badge/Windows-10%2B-0078D4?logo=windows)
![Linux](https://img.shields.io/badge/Linux-GTK-FCC624?logo=linux&logoColor=black)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Microsoft To Do](https://img.shields.io/badge/Microsoft%20To%20Do-Graph%20API-2564CF)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

![TODO Manager panel in light and dark mode, opened from the macOS menu bar](docs/screenshot.png)

---

## Why

Reminder pop-ups that steal focus get dismissed without being read. TODO Manager does the opposite: it stays in your
menu bar, shows up at the moments you choose, never takes over your keyboard, and gets out of the way when you're busy.

## Features

- **Menu bar counter**: `☑ 4 · 3 late` is always visible (Windows/Linux: a tray badge with the count, red when late).
  Click to open, click anywhere else to close.
- **Scheduled check-ins**: the panel appears at set times (default 10:00, 14:00, 19:30) without taking keyboard focus.
  Ignored? It hides after 3 minutes and checks back 45 minutes later.
- **"Start with" focus card**: one task to start with, picked by priority (starred overdue → starred today → oldest overdue).
- **One-click actions**: complete a task, or move it to tomorrow. Changes sync to Microsoft To Do instantly.
- **Snooze**: "Later" in 30 min, 1 h or 2 h.
- **Light and dark mode**, following your system appearance.
- **Command-line companion** (`todo.py`): list, add, complete and delete tasks from the terminal.

## Install

Pick your system. Each command sets up Python packages, opens your browser once to sign in, and starts the app
automatically at every login. It also adds **TODO Manager** to your Applications folder, Start Menu or app menu. Safe to run again after a `git pull`.

```bash
git clone https://github.com/Jaddevvv/TodoManager.git
cd TodoManager
```

| System | Needs | Install | Uninstall |
|---|---|---|---|
| macOS | Python 3.10+ (`brew install python`) | `./install.sh` | `./uninstall.sh` |
| Windows 10/11 | Python 3.10+ (`winget install Python.Python.3.12`) | `powershell -ExecutionPolicy Bypass -File .\install-windows.ps1` | `powershell -ExecutionPolicy Bypass -File .\uninstall-windows.ps1` |
| Linux | Python 3.10+, GTK desktop with a tray | `./install-linux.sh` | `./uninstall-linux.sh` |

- **Linux**: the script checks the GTK, WebKit and tray libraries and offers the exact `apt` / `dnf` / `pacman` command
  if any are missing. On stock GNOME, enable the *AppIndicator and KStatusNotifierItem Support* extension to see tray icons
  (Ubuntu has it on by default).
- **Windows**: the panel needs the Microsoft Edge WebView2 runtime, already installed on Windows 10/11.
- **Windows/Linux difference**: the scheduled panel takes keyboard focus when it appears (on macOS it never does).

No app registration needed: it uses Microsoft's public *Microsoft Graph Command Line Tools* client.
Work or school account? Set `TENANT=organizations` in `.env`.

| File | Role |
|---|---|
| `core.py` | Shared logic and settings (all systems) |
| `notify.py` | macOS menu bar app |
| `tray.py` | Windows + Linux tray app |
| `panel.html` | The panel (all systems) |
| `todo.py` | Sign-in + command-line companion |

## Usage

| Action | How |
|---|---|
| Open the panel | macOS: click `☑` in the menu bar. Windows: click the tray badge. Linux: tray badge → **Open TODO Manager** |
| Close it | Click anywhere else, press Esc, or click ✕ |
| Complete a task | Click its circle ✓ |
| Move a task to tomorrow | Hover it, click **Tomorrow →** |
| Snooze the check-in | **Later**: 30m / 1h / 2h |
| Refresh or quit | Right-click `☑` / the tray badge |
| Reopen it after quitting | Open **TODO Manager** from Applications (macOS), the Start Menu (Windows) or your app menu (Linux) |

> ✓ and **Tomorrow →** change your real Microsoft To Do. To undo a completion, open the list in To Do,
> expand **Completed**, and untick the task.

## Configuration

Edit the CONFIG block at the top of `core.py` (same settings on every system), then run your install command again to apply.
Windows/Linux only: the panel's screen corner is set in the CONFIG block of `tray.py`.

| Setting | Default | Description |
|---|---|---|
| `NOTIFY_TIMES` | `["10:00", "14:00", "19:30"]` | When the panel appears on its own |
| `AUTO_CLOSE_MIN` | `3` | Minutes before an ignored panel hides |
| `IGNORED_SNOOZE_MIN` | `45` | Minutes before it checks back |
| `REFRESH_MIN` | `5` | How often the menu bar count updates (opening the panel also refreshes) |
| `PLAY_SOUND` | `False` | Soft sound when the panel appears |
| `IGNORE_TITLES` | `[]` | Task titles to never show |

Task titles you prefer to keep out of the code can go in `ignore_titles.txt`, one per line (git-ignored).

### Command line (`todo.py`)

Set the CONFIG block at the top of `todo.py`, then run `.venv/bin/python todo.py` (Windows: `.venv\Scripts\python.exe todo.py`):

```python
ACTION = "add"              # lists | tasks | all | today | add | complete | delete
LIST_NAME = "Tasks"
TASK_TITLE = "Send Q4 report"
TASK_DUE = "2026-12-10"
TASK_IMPORTANT = True
```

## Privacy & security

- Runs entirely on your computer and talks only to Microsoft Graph (`graph.microsoft.com`).
- Requests a single permission: `Tasks.ReadWrite`.
- Your sign-in token is stored locally in `token_cache.json` (git-ignored). Never share or commit it.
- No analytics, no telemetry, no third-party servers.

## Uninstall

Run the uninstall command for your system (table in [Install](#install)). It stops the app and removes auto-start and the launcher.
Delete the folder to remove everything, including your local sign-in.

## Troubleshooting

| Problem | Fix |
|---|---|
| Menu bar shows `☑ sign in` (tray: grey `!`) | Run `todo.py` once to sign in again |
| Nothing in the menu bar / tray | Open **TODO Manager** from Applications / Start Menu / app menu. Still nothing? Run your install command again, then check `reminder.log` |
| No tray icon on GNOME | Enable the *AppIndicator and KStatusNotifierItem Support* extension, then log out and in |
| Windows: "running scripts is disabled" | Use the full `powershell -ExecutionPolicy Bypass -File ...` command above |
| Wrong times or dates | Set `LOCAL_TZ` in `todo.py` (empty = your computer's timezone) |

## License

[MIT](LICENSE): free to use, modify and share.

---

*Not affiliated with or endorsed by Microsoft. Microsoft To Do is a trademark of Microsoft Corporation.*
