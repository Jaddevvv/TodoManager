# todo_manager

A quiet macOS menu bar app for **Microsoft To Do**: what's due today and what's late, one click away.

- Menu bar shows `☑ 4 · 3 late`. Click it: a panel opens. Click anywhere else: it closes.
- At set times (default 10:00, 14:00, 19:30) the panel pops up by itself, **without stealing keyboard focus**.
  Ignore it and it hides after 3 min, then comes back 45 min later.
- A "Start with" card picks one task to do first (starred late, then starred today, then oldest late).
- Per task: ✓ marks it done, "Tomorrow →" moves its due date. Both change your real Microsoft To Do.
- Footer: "Later" 30m / 1h / 2h, or Open To Do.

Also includes `todo.py`, a small script to list, add, complete or delete To Do tasks from the terminal.

## Install

Needs macOS, Python 3.10+ (`brew install python`) and a personal Microsoft account.

```bash
git clone https://github.com/<you>/todo_manager.git
cd todo_manager
./install.sh
```

The first time, a browser opens: sign in and accept the To Do permission. Then `☑` appears in your menu bar
and starts by itself at every login.

Nothing to register: `.env` uses Microsoft's own public app (Microsoft Graph Command Line Tools).
For a work/school account, set `TENANT=organizations` in `.env`.

## Settings

Edit the CONFIG block at the top of `notify.py`, then run `./install.sh` again to restart.

| Setting | Default | What it does |
|---|---|---|
| `NOTIFY_TIMES` | `["10:00", "14:00", "19:30"]` | When the panel pops by itself |
| `AUTO_CLOSE_MIN` | `3` | Ignored this long → hides |
| `IGNORED_SNOOZE_MIN` | `45` | ...and pops again after this |
| `PLAY_SOUND` | `False` | Soft sound on pop |
| `IGNORE_TITLES` | `[]` | Task titles never shown |

Tasks you'd rather not list in code: put their titles in `ignore_titles.txt`, one per line (not committed).

## todo.py (terminal)

Edit the CONFIG block at the top of `todo.py`, then `.venv/bin/python todo.py`. Example, add a starred task:

```python
ACTION = "add"
LIST_NAME = "Tasks"
TASK_TITLE = "Call the accountant"
TASK_DUE = "2026-12-10"
TASK_IMPORTANT = True
```

Actions: `lists`, `tasks`, `all`, `today`, `add`, `complete`, `delete`.

## Uninstall

```bash
./uninstall.sh
```

## Privacy

Your login is saved only on your Mac in `token_cache.json` (git-ignored). Never commit or share it.
Logs (`reminder.log`) and state files stay local too.
