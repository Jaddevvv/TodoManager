"""
Microsoft To Do manager via Microsoft Graph API.
Edit the CONFIG block below, then run:  .venv/bin/python todo.py   (Windows: .venv\\Scripts\\python.exe todo.py)
"""

# ============================ CONFIG ============================
# CLIENT_ID and TENANT live in .env (see README.md, step 1)

# What to do on this run:
#   "lists"    -> show all your To Do lists
#   "tasks"    -> show open tasks in LIST_NAME
#   "all"      -> show open tasks across every list
#   "today"    -> overdue + due today, across every list
#   "add"      -> add TASK_TITLE to LIST_NAME
#   "complete" -> mark TASK_TITLE in LIST_NAME as completed
#   "delete"   -> delete TASK_TITLE from LIST_NAME
ACTION = "today"

LIST_NAME      = "Tasks"       # exact list name as shown in Microsoft To Do
TASK_TITLE     = "My new task"
TASK_DUE       = ""           # "2026-12-10" or "" for no due date
TASK_IMPORTANT = False        # True = starred / high importance
TASK_NOTE      = ""           # body text, "" for none
TASK_REMINDER  = ""           # "2026-12-10 09:00" -> To Do pings you then; "" for none
SHOW_COMPLETED = False        # include completed tasks in "tasks" / "all"
LOCAL_TZ       = ""            # "" = your computer's timezone, or e.g. "Europe/Paris"
# ================================================================

import os
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

import msal
import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
CLIENT_ID = os.getenv("CLIENT_ID", "")
TENANT = os.getenv("TENANT", "consumers")

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Tasks.ReadWrite"]
HTTP_TIMEOUT = 20  # seconds, so a dead connection (Mac waking up) can't hang the app
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token_cache.json")
if not LOCAL_TZ:  # computer's timezone, e.g. "Europe/Paris" (works on macOS, Windows, Linux)
    try:
        from tzlocal import get_localzone_name
        LOCAL_TZ = get_localzone_name() or "UTC"
    except ImportError:  # /etc/localtime -> /var/db/timezone/zoneinfo/Europe/Paris
        LOCAL_TZ = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1] if os.path.exists("/etc/localtime") else "UTC"


def get_token():
    cache = msal.SerializableTokenCache()
    if os.path.exists(CACHE_FILE):
        cache.deserialize(open(CACHE_FILE).read())

    app = msal.PublicClientApplication(
        CLIENT_ID, authority=f"https://login.microsoftonline.com/{TENANT}", token_cache=cache
    )

    result = None
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(SCOPES, account=accounts[0])

    if not result:
        print("Opening browser for Microsoft login...")
        result = app.acquire_token_interactive(SCOPES, prompt="select_account")

    if "access_token" not in result:
        sys.exit(f"Login failed: {result.get('error_description', result)}")

    if cache.has_state_changed:
        with open(CACHE_FILE, "w") as f:
            f.write(cache.serialize())
    return result["access_token"]


def graph(method, path, token, body=None):
    url = path if path.startswith("http") else GRAPH + path
    r = requests.request(method, url, headers={"Authorization": f"Bearer {token}"}, json=body,
                         timeout=HTTP_TIMEOUT)
    if r.status_code >= 400:
        sys.exit(f"Graph {method} {path} -> {r.status_code}: {r.text}")
    return r.json() if r.content else None


def get_all(path, token):
    """Follow @odata.nextLink paging."""
    items, url = [], path
    while url:
        data = graph("GET", url, token)
        items += data.get("value", [])
        url = data.get("@odata.nextLink")
    return items


def find_list(lists, name):
    for l in lists:
        if l["displayName"].lower() == name.lower():
            return l
    sys.exit(f"List '{name}' not found. Available: {', '.join(l['displayName'] for l in lists)}")


def due_date(t):
    """Graph returns due dates in UTC (e.g. Paris midnight = 23:00 the day before) -> local date."""
    if not t.get("dueDateTime"):
        return None
    utc = datetime.fromisoformat(t["dueDateTime"]["dateTime"][:19]).replace(tzinfo=ZoneInfo("UTC"))
    return utc.astimezone(ZoneInfo(LOCAL_TZ)).date()


def print_tasks(tasks):
    if not tasks:
        print("   (nothing)")
    for t in tasks:
        done = "x" if t["status"] == "completed" else " "
        star = " *" if t.get("importance") == "high" else ""
        due = f"  (due {due_date(t)})" if t.get("dueDateTime") else ""
        print(f"   [{done}] {t['title']}{star}{due}")


def tasks_of(list_id, token):
    path = f"/me/todo/lists/{list_id}/tasks"
    if not SHOW_COMPLETED:
        path += "?$filter=status ne 'completed'"
    return get_all(path, token)


def main():
    if not CLIENT_ID or CLIENT_ID.startswith("PASTE"):
        sys.exit("Set CLIENT_ID in .env first (see README.md step 1).")

    token = get_token()
    lists = get_all("/me/todo/lists", token)

    if ACTION == "lists":
        for l in lists:
            print(f"- {l['displayName']}")

    elif ACTION == "tasks":
        l = find_list(lists, LIST_NAME)
        print(f"{l['displayName']}:")
        print_tasks(tasks_of(l["id"], token))

    elif ACTION == "all":
        for l in lists:
            print(f"\n{l['displayName']}:")
            print_tasks(tasks_of(l["id"], token))

    elif ACTION == "today":
        today = datetime.now(ZoneInfo(LOCAL_TZ)).date()
        late, now = [], []
        for l in lists:
            for t in get_all(f"/me/todo/lists/{l['id']}/tasks?$filter=status ne 'completed'", token):
                d = due_date(t)
                if d and d < today:
                    late.append((d, l["displayName"], t))
                elif d == today:
                    now.append((d, l["displayName"], t))
        late.sort(key=lambda x: x[0])
        print(f"LATE ({len(late)})")
        for d, ln, t in late:
            star = " *" if t.get("importance") == "high" else ""
            print(f"   {(today - d).days:>3}d late  [{ln}] {t['title']}{star}")
        print(f"\nTODAY {today} ({len(now)})")
        for d, ln, t in now:
            star = " *" if t.get("importance") == "high" else ""
            print(f"   [{ln}] {t['title']}{star}")
        if not now:
            print("   (nothing)")

    elif ACTION == "add":
        l = find_list(lists, LIST_NAME)
        body = {"title": TASK_TITLE, "importance": "high" if TASK_IMPORTANT else "normal"}
        if TASK_DUE:
            body["dueDateTime"] = {"dateTime": f"{TASK_DUE}T00:00:00", "timeZone": LOCAL_TZ}
        if TASK_NOTE:
            body["body"] = {"content": TASK_NOTE, "contentType": "text"}
        if TASK_REMINDER:
            body["isReminderOn"] = True
            body["reminderDateTime"] = {"dateTime": TASK_REMINDER.replace(" ", "T") + ":00", "timeZone": LOCAL_TZ}
        t = graph("POST", f"/me/todo/lists/{l['id']}/tasks", token, body)
        extra = f"  (due {TASK_DUE})" if TASK_DUE else ""
        extra += f"  (reminder {TASK_REMINDER})" if TASK_REMINDER else ""
        print(f"Added to {l['displayName']}: {t['title']}{extra}")

    elif ACTION in ("complete", "delete"):
        l = find_list(lists, LIST_NAME)
        matches = [t for t in get_all(f"/me/todo/lists/{l['id']}/tasks", token)
                   if t["title"].lower() == TASK_TITLE.lower()]
        if not matches:
            sys.exit(f"No task '{TASK_TITLE}' in {l['displayName']}.")
        t = matches[0]
        path = f"/me/todo/lists/{l['id']}/tasks/{t['id']}"
        if ACTION == "complete":
            graph("PATCH", path, token, {"status": "completed"})
            print(f"Completed: {t['title']}")
        else:
            graph("DELETE", path, token)
            print(f"Deleted: {t['title']}")

    else:
        sys.exit(f"Unknown ACTION '{ACTION}'.")


if __name__ == "__main__":
    main()
