"""
Shared brain of the TODO Manager tray / menu bar apps (macOS: notify.py, Windows + Linux: tray.py).
Reads Microsoft To Do, picks the "Start with" task, decides when the panel pops, and answers panel.html buttons.
The front-end plugs in its own UI through HOOKS (show/hide panel, notifications, title updates, open To Do).
"""

# ============================ CONFIG ============================
NOTIFY_TIMES        = ["10:00", "14:00", "19:30"]   # 24h format, add/remove freely
ACTIVE_SECONDS      = 120       # you count as "back" if you touched mouse/keyboard in the last 2 min
REFRESH_MIN         = 5         # re-read To Do this often (menu bar / tray count)
PANEL_W, PANEL_H    = 380, 520  # panel size
AUTO_CLOSE_MIN      = 3         # auto-popped panel hides itself if your mouse never goes over it for this long...
IGNORED_SNOOZE_MIN  = 45        # ...and pops again this many minutes later
PLAY_SOUND          = False     # soft sound when the panel pops by itself
POP_ON_START        = False     # True -> pop the panel as soon as the app starts (handy to test)
IGNORE_TITLES       = []        # never shown (exact task title, case ignored), e.g. ["Read more books"]
                                # private titles: put them one per line in ignore_titles.txt (not committed)
# ================================================================

import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import msal

import todo

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "last_notified.txt")   # last slot auto-popped, e.g. "2026-12-13 14:00"
SNOOZE_FILE = os.path.join(HERE, "snooze_until.txt")   # "pop again at" time after Later / ignored
IGNORE_FILE = os.path.join(HERE, "ignore_titles.txt")  # optional, one task title per line

S = {"hero": None, "today": [], "late": [], "error": "", "auto": False, "visible": False, "hidden_at": 0.0,
     "edits": 0}  # edits: +1 around each Done / Tomorrow click
refresh_lock = threading.Lock()  # one refresh at a time

# Filled by the front-end. Each one is called with no UI-thread guarantee: front-ends make them thread-safe.
HOOKS = {
    "notify": lambda msg: None,       # small system notification
    "on_change": lambda: None,        # counts / error changed -> update menu bar or tray
    "place_panel": lambda: (0, 0),    # (x, y) where the panel opens
    "sound": lambda: None,            # soft sound for auto-pops (PLAY_SOUND)
    "open_todo": lambda: None,
    "idle_seconds": lambda: 0,        # seconds since last keyboard/mouse input, None = unknown
}
window = None  # the pywebview window, set by the front-end


def now():
    return datetime.now(ZoneInfo(todo.LOCAL_TZ))


def log(msg):
    print(f"{now():%Y-%m-%d %H:%M} {msg}", flush=True)


def bg(fn, *args):
    """pywebview window calls wait for the main thread -> never call them FROM the main thread (deadlock)."""
    threading.Thread(target=fn, args=args, daemon=True).start()


# ---------- Microsoft To Do ----------
def token():
    """Silent login only (no browser from a background app)."""
    cache = msal.SerializableTokenCache()
    if os.path.exists(todo.CACHE_FILE):
        cache.deserialize(open(todo.CACHE_FILE).read())
    app = msal.PublicClientApplication(todo.CLIENT_ID, authority=f"https://login.microsoftonline.com/{todo.TENANT}",
                                       token_cache=cache, timeout=todo.HTTP_TIMEOUT)
    accounts = app.get_accounts()
    result = app.acquire_token_silent(todo.SCOPES, account=accounts[0]) if accounts else None
    if not result or "access_token" not in result:
        return None
    if cache.has_state_changed:
        open(todo.CACHE_FILE, "w").write(cache.serialize())
    return result["access_token"]


def refresh():
    """Read every list -> S['hero'], S['today'], S['late'] + title update."""
    try:
        tok = token()
    except Exception as e:  # no network -> keep the last data
        log(f"Refresh failed: {e}")
        S["error"] = "offline"
        HOOKS["on_change"]()
        return
    if not tok:
        if S["error"] != "login":
            HOOKS["notify"]("Login expired: run todo.py once to sign in again.")
        S["error"] = "login"
        HOOKS["on_change"]()
        return
    today = now().date()
    ignore = [x.strip().lower() for x in IGNORE_TITLES]
    if os.path.exists(IGNORE_FILE):
        ignore += [x.strip().lower() for x in open(IGNORE_FILE, encoding="utf-8") if x.strip()]
    late, due_today = [], []
    try:
        for l in todo.get_all("/me/todo/lists", tok):
            for t in todo.get_all(f"/me/todo/lists/{l['id']}/tasks?$filter=status ne 'completed'", tok):
                if t["title"].strip().lower() in ignore:
                    continue
                d = todo.due_date(t)
                if not d or d > today:
                    continue
                reminder = ""
                if t.get("isReminderOn") and t.get("reminderDateTime"):
                    r = t["reminderDateTime"]
                    tz = "UTC" if (r.get("timeZone") or "UTC").upper() in ("UTC", "Z") else r["timeZone"]
                    rl = datetime.fromisoformat(r["dateTime"][:19]).replace(tzinfo=ZoneInfo(tz)).astimezone(
                        ZoneInfo(todo.LOCAL_TZ))
                    reminder = rl.strftime("%H:%M") if rl.date() == today else ""
                item = {"id": t["id"], "list_id": l["id"], "list": l["displayName"], "title": t["title"].strip(),
                        "star": t.get("importance") == "high", "days": (today - d).days, "reminder": reminder}
                (late if d < today else due_today).append(item)
    except (SystemExit, Exception) as e:  # offline / Graph error -> keep the last data
        log(f"Refresh failed: {e}")
        S["error"] = "offline"
        HOOKS["on_change"]()
        return

    late.sort(key=lambda x: (not x["star"], -x["days"]))                  # starred first, then oldest
    due_today.sort(key=lambda x: (not x["star"], x["reminder"] or "99"))  # starred first, then reminder time
    # "Start with": starred late, else starred today, else oldest late, else first today
    hero = None
    for pool in ([x for x in late if x["star"]], [x for x in due_today if x["star"]], late, due_today):
        if pool:
            hero = pool[0]
            break
    if hero:
        (late if hero in late else due_today).remove(hero)
    S.update(hero=hero, today=due_today, late=late, error="")
    HOOKS["on_change"]()


def counts():
    h = S["hero"]
    return len(S["today"]) + (h is not None and h["days"] == 0), len(S["late"]) + (h is not None and h["days"] > 0)


def title():
    """'☑ 4 · 3 late' / '☑ sign in' / '☑'."""
    n_today, n_late = counts()
    if S["error"] == "login":
        return "☑ sign in"
    if not n_today and not n_late:
        return "☑"
    return f"☑ {n_today}" + (f" · {n_late} late" if n_late else "")


def data():
    h = now().hour
    return {"greeting": "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening",
            "date": now().strftime("%a %d %b"), "hero": S["hero"], "today": S["today"], "late": S["late"],
            "auto": S["auto"], "auto_close_min": AUTO_CLOSE_MIN, "platform": sys.platform}


# ---------- panel ----------
def show_panel(auto):
    S["auto"], S["visible"] = auto, True
    window.move(*HOOKS["place_panel"]())
    window.evaluate_js(f"setData({json.dumps(data())})")
    window.show()
    if auto and PLAY_SOUND:
        HOOKS["sound"]()


def hide_panel():
    if S["visible"]:
        S["visible"], S["hidden_at"] = False, time.time()
        window.hide()


def toggle_panel():
    """Tray / menu bar left click."""
    if S["visible"]:
        bg(hide_panel)
    elif time.time() - S["hidden_at"] > 0.4:  # the click that just closed it shouldn't reopen it
        bg(open_panel)


def open_panel():
    """Opens instantly with the last data, then re-reads To Do and updates the open panel (a few seconds)."""
    show_panel(False)
    refresh_and_push()
    if S["error"] and S["visible"]:
        msg = "Login expired: run todo.py" if S["error"] == "login" else "Couldn't reach To Do: old tasks shown"
        window.evaluate_js(f"toast({json.dumps(msg)})")


def refresh_and_push():
    with refresh_lock:
        before, edits = data(), S["edits"]
        refresh()
        # Task ticked meanwhile -> this read may still contain it; the refresh that follows the click pushes instead
        if S["visible"] and S["edits"] == edits and data() != before:
            window.evaluate_js(f"setData({json.dumps(data())}, true)")


def snooze_for(minutes):
    at = now() + timedelta(minutes=minutes)
    open(SNOOZE_FILE, "w").write(at.isoformat())
    log(f"Snoozed {minutes} min -> {at:%H:%M}")
    return at


class Api:
    """Buttons of panel.html (window.pywebview.api.*)."""

    def data(self):
        return data()

    def _patch(self, list_id, task_id, body):
        S["edits"] += 1
        try:
            todo.graph("PATCH", f"/me/todo/lists/{list_id}/tasks/{task_id}", token(), body)
        except (SystemExit, Exception) as e:  # todo.graph sys.exit()s on HTTP errors
            log(f"Update failed: {e}")
            return False
        S["edits"] += 1
        bg(refresh_and_push)  # count follows
        return True

    def complete(self, list_id, task_id):
        return self._patch(list_id, task_id, {"status": "completed"})

    def push_tomorrow(self, list_id, task_id):
        tomorrow = now().date() + timedelta(days=1)
        return self._patch(list_id, task_id, {"dueDateTime": {"dateTime": f"{tomorrow}T00:00:00",
                                                              "timeZone": todo.LOCAL_TZ}})

    def snooze(self, minutes):
        at = snooze_for(int(minutes))
        HOOKS["notify"](f"Back at {at:%H:%M}")
        hide_panel()

    def ignored(self):
        snooze_for(IGNORED_SNOOZE_MIN)  # you didn't look at it -> pop again later
        hide_panel()

    def hide(self):
        hide_panel()

    def blur(self):
        """Panel lost focus (Windows/Linux): close it, unless it popped by itself."""
        if sys.platform != "darwin" and not S["auto"]:
            hide_panel()

    def open_todo(self):
        HOOKS["open_todo"]()
        hide_panel()


# ---------- background loop: refresh + auto-pop at slots ----------
def due_to_pop():
    """Returns the slot key to mark, '' for a snooze, or None if nothing is due."""
    n = now()
    if os.path.exists(SNOOZE_FILE) and n >= datetime.fromisoformat(open(SNOOZE_FILE).read().strip()):
        os.remove(SNOOZE_FILE)
        return ""
    slot = None
    for t in sorted(NOTIFY_TIMES):  # latest slot already started today, e.g. 15:12 -> "14:00"
        if n.strftime("%H:%M") >= t:
            slot = t
    if slot is None:
        return None
    key = f"{n.date()} {slot}"
    if os.path.exists(STATE_FILE) and open(STATE_FILE).read().strip() == key:
        return None
    return key


def loop():
    last_refresh = 0
    first = POP_ON_START
    while True:
        try:  # an error must never kill this thread: the count and the pops would stop until a restart
            if time.time() - last_refresh > REFRESH_MIN * 60:
                last_refresh = time.time()
                refresh_and_push()
            try:
                idle = HOOKS["idle_seconds"]()
            except Exception:
                idle = None
            here = idle is None or idle <= ACTIVE_SECONDS
            key = due_to_pop()
            if (key is not None or first) and here and not S["visible"]:
                first = False
                if key:
                    open(STATE_FILE, "w").write(key)  # mark first so it can't double-pop
                refresh()
                last_refresh = time.time()
                n_today, n_late = counts()
                log(f"Pop: {n_today} today, {n_late} late" + (f" | start with: {S['hero']['title']}" if S["hero"] else ""))
                show_panel(auto=True)
        except Exception as e:
            log(f"Loop error: {e!r}")
        time.sleep(60 if not first else 1)
