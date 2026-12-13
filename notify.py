"""
TODO Manager for Microsoft To Do: menu bar app. launchd starts it at login and keeps it running.
- Menu bar shows  ☑ 4 · 3 late . Click it -> panel opens under it. Click outside -> it closes.
  Right-click -> Refresh / Quit.
- At each NOTIFY_TIMES slot it pops the panel by itself, ONCE, the first time:
    - the slot's time has passed
    - you're at the computer (keyboard/mouse used in the last ACTIVE_SECONDS)
    - that slot hasn't already been shown today
  Mac asleep / you away at 10:00 -> it pops as soon as you're back. Missed several slots -> one pop.
- The auto-pop never takes keyboard focus. Ignore it for AUTO_CLOSE_MIN -> it hides and comes back IGNORED_SNOOZE_MIN later.
Run it yourself:  .venv/bin/python notify.py   (stop the launchd one first, see README)
"""

# ============================ CONFIG ============================
NOTIFY_TIMES        = ["10:00", "14:00", "19:30"]   # 24h format, add/remove freely
ACTIVE_SECONDS      = 120       # you count as "back" if you touched mouse/keyboard in the last 2 min
REFRESH_MIN         = 5         # re-read To Do this often (menu bar count)
PANEL_W, PANEL_H    = 380, 520  # panel size
AUTO_CLOSE_MIN      = 3         # auto-popped panel hides itself if your mouse never goes over it for this long...
IGNORED_SNOOZE_MIN  = 45        # ...and pops again this many minutes later
PLAY_SOUND          = False     # soft "tink" when the panel pops by itself
POP_ON_START        = False     # True -> pop the panel as soon as the app starts (handy to test)
IGNORE_TITLES       = []        # never shown (exact task title, case ignored), e.g. ["Read more books"]
                                # private titles: put them one per line in ignore_titles.txt (not committed)
# ================================================================

import json
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import msal
import webview
from AppKit import (NSApplication, NSEvent, NSEventMaskLeftMouseDown, NSEventMaskLeftMouseUp,
                    NSEventMaskRightMouseDown, NSEventMaskRightMouseUp, NSEventTypeRightMouseUp,
                    NSMenu, NSMenuItem, NSScreen, NSStatusBar, NSVariableStatusItemLength)
from Foundation import NSObject
from PyObjCTools import AppHelper

import todo

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "last_notified.txt")   # last slot auto-popped, e.g. "2026-12-13 14:00"
SNOOZE_FILE = os.path.join(HERE, "snooze_until.txt")   # "pop again at" time after Later / ignored
IGNORE_FILE = os.path.join(HERE, "ignore_titles.txt")  # optional, one task title per line

S = {"hero": None, "today": [], "late": [], "error": "", "auto": False, "visible": False, "hidden_at": 0.0}


def now():
    return datetime.now(ZoneInfo(todo.LOCAL_TZ))


def log(msg):
    print(f"{now():%Y-%m-%d %H:%M} {msg}", flush=True)


def osa(script):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True)


# ---------- Microsoft To Do ----------
def token():
    """Silent login only (no browser from a background app)."""
    cache = msal.SerializableTokenCache()
    if os.path.exists(todo.CACHE_FILE):
        cache.deserialize(open(todo.CACHE_FILE).read())
    app = msal.PublicClientApplication(todo.CLIENT_ID, authority=f"https://login.microsoftonline.com/{todo.TENANT}",
                                       token_cache=cache)
    accounts = app.get_accounts()
    result = app.acquire_token_silent(todo.SCOPES, account=accounts[0]) if accounts else None
    if not result or "access_token" not in result:
        return None
    if cache.has_state_changed:
        open(todo.CACHE_FILE, "w").write(cache.serialize())
    return result["access_token"]


def refresh():
    """Read every list -> S['hero'], S['today'], S['late'] + menu bar title."""
    tok = token()
    if not tok:
        if S["error"] != "login":
            osa('display notification "Login expired: run todo.py once to sign in again." with title "To Do"')
        S["error"] = "login"
        set_title()
        return
    today = now().date()
    ignore = [x.strip().lower() for x in IGNORE_TITLES]
    if os.path.exists(IGNORE_FILE):
        ignore += [x.strip().lower() for x in open(IGNORE_FILE) if x.strip()]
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
        set_title()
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
    set_title()


def counts():
    h = S["hero"]
    return len(S["today"]) + (h is not None and h["days"] == 0), len(S["late"]) + (h is not None and h["days"] > 0)


def bg(fn, *args):
    """pywebview window calls wait for the main thread -> never call them FROM the main thread (deadlock)."""
    threading.Thread(target=fn, args=args, daemon=True).start()


# ---------- menu bar ----------
def set_title():
    n_today, n_late = counts()
    if S["error"] == "login":
        t = "☑ sign in"
    elif not n_today and not n_late:
        t = "☑"
    else:
        t = f"☑ {n_today}" + (f" · {n_late} late" if n_late else "")
    AppHelper.callAfter(lambda: status_item.button().setTitle_(t))


class Target(NSObject):
    def clicked_(self, sender):
        if NSApplication.sharedApplication().currentEvent().type() == NSEventTypeRightMouseUp:
            status_item.popUpStatusItemMenu_(menu)  # Refresh / Quit
        elif S["visible"]:
            bg(hide_panel)
        elif time.time() - S["hidden_at"] > 0.4:  # the click that just closed it shouldn't reopen it
            bg(show_panel, False)

    def refresh_(self, sender):
        threading.Thread(target=refresh_and_push, daemon=True).start()

    def quit_(self, sender):
        os._exit(0)  # launchd only restarts it after a crash


def panel_xy():
    """Panel right under the menu bar icon, kept on screen."""
    f = status_item.button().window().frame()
    screen_w = NSScreen.mainScreen().frame().size.width
    x = int(f.origin.x + f.size.width / 2 - PANEL_W / 2)
    return max(8, min(x, int(screen_w - PANEL_W - 8))), 34


def show_panel(auto):
    S["auto"], S["visible"] = auto, True
    x, y = panel_xy()
    window.move(x, y)
    window.evaluate_js(f"setData({json.dumps(data())})")
    window.show()
    if auto and PLAY_SOUND:
        subprocess.Popen(["afplay", "-v", "0.3", "/System/Library/Sounds/Tink.aiff"])


def hide_panel():
    if S["visible"]:
        S["visible"], S["hidden_at"] = False, time.time()
        window.hide()


def refresh_and_push():
    refresh()
    if S["visible"]:
        window.evaluate_js(f"setData({json.dumps(data())})")


def data():
    h = now().hour
    return {"greeting": "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening",
            "date": now().strftime("%a %d %b"), "hero": S["hero"], "today": S["today"], "late": S["late"],
            "auto": S["auto"], "auto_close_min": AUTO_CLOSE_MIN}


# ---------- panel buttons (called from panel.html) ----------
def snooze_for(minutes):
    at = now() + timedelta(minutes=minutes)
    open(SNOOZE_FILE, "w").write(at.isoformat())
    log(f"Snoozed {minutes} min -> {at:%H:%M}")
    return at


class Api:
    def data(self):
        return data()

    def _patch(self, list_id, task_id, body):
        try:
            todo.graph("PATCH", f"/me/todo/lists/{list_id}/tasks/{task_id}", token(), body)
        except (SystemExit, Exception) as e:  # todo.graph sys.exit()s on HTTP errors
            log(f"Update failed: {e}")
            return False
        threading.Thread(target=refresh, daemon=True).start()  # menu bar count follows
        return True

    def complete(self, list_id, task_id):
        return self._patch(list_id, task_id, {"status": "completed"})

    def push_tomorrow(self, list_id, task_id):
        tomorrow = now().date() + timedelta(days=1)
        return self._patch(list_id, task_id, {"dueDateTime": {"dateTime": f"{tomorrow}T00:00:00",
                                                              "timeZone": todo.LOCAL_TZ}})

    def snooze(self, minutes):
        at = snooze_for(int(minutes))
        osa(f'display notification "Back at {at:%H:%M}" with title "To Do"')
        hide_panel()

    def ignored(self):
        snooze_for(IGNORED_SNOOZE_MIN)  # you didn't look at it -> pop again later
        hide_panel()

    def hide(self):
        hide_panel()

    def open_todo(self):
        if subprocess.run(["open", "-a", "Microsoft To Do"], capture_output=True).returncode != 0:
            subprocess.run(["open", "https://to-do.live.com"])  # app not installed -> web version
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
        if time.time() - last_refresh > REFRESH_MIN * 60:
            refresh()
            last_refresh = time.time()
        idle = subprocess.run("ioreg -c IOHIDSystem | awk '/HIDIdleTime/ {print int($NF/1000000000); exit}'",
                              shell=True, capture_output=True, text=True).stdout.strip()
        here = not idle or int(idle) <= ACTIVE_SECONDS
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
        time.sleep(60 if not first else 1)


def start():
    def setup():
        NSApplication.sharedApplication().setActivationPolicy_(1)  # accessory: no Dock icon
        global status_item, menu, target
        target = Target.alloc().init()
        status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        status_item.button().setTitle_("☑ …")
        status_item.button().setTarget_(target)
        status_item.button().setAction_("clicked:")
        status_item.button().sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)
        menu = NSMenu.alloc().init()
        for title, sel in (("Refresh", "refresh:"), ("Quit TODO Manager", "quit:")):
            it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, sel, "")
            it.setTarget_(target)
            menu.addItem_(it)
        # Click in another app while you opened the panel yourself -> close it (auto-pops stay put)
        global monitor
        monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            NSEventMaskLeftMouseDown | NSEventMaskRightMouseDown,
            lambda e: bg(hide_panel) if S["visible"] and not S["auto"] else None)
        threading.Thread(target=loop, daemon=True).start()
    AppHelper.callAfter(setup)


window = webview.create_window(
    "TODO Manager", url=os.path.join(HERE, "panel.html"), js_api=Api(), width=PANEL_W, height=PANEL_H,
    frameless=True, easy_drag=False, transparent=True, on_top=True, focus=False, resizable=False, hidden=True,
)
webview.start(start)
