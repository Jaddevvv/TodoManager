"""
TODO Manager for Microsoft To Do: Windows + Linux tray app (macOS: notify.py).
Settings shared by all platforms: CONFIG block at the top of core.py. Tray-only settings below.
- Tray icon shows the number of tasks due today + late (red when something is late). Hover = "☑ 4 · 3 late".
- Windows: left-click the icon -> panel opens above the taskbar. Right-click -> Open / Refresh / Quit.
- Linux: click the icon -> menu -> "Open TODO Manager" (most Linux trays only show menus).
- Click anywhere else -> the panel closes. It pops by itself at NOTIFY_TIMES, like on macOS.
Run it yourself:  Windows  .venv\\Scripts\\python.exe tray.py      Linux  .venv/bin/python tray.py
"""

# ============================ CONFIG ============================
PANEL_CORNER = ""     # "" = Windows bottom-right, Linux top-right. Or "top-right" / "bottom-right" / "top-left" / "bottom-left"
EDGE_MARGIN  = 12     # px between the panel and the screen edge
BAR_SIZE     = 56     # px kept free for the taskbar / top bar on the panel's side
# ================================================================

import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
if sys.stdout is None:  # pythonw.exe (Windows auto-start) has no console -> log to file
    sys.stdout = sys.stderr = open(os.path.join(HERE, "reminder.log"), "a", buffering=1, encoding="utf-8")

# One copy at a time: opening it from the Start Menu / app menu while it already runs does nothing.
# Retries for 5 s, because the installer stops the old copy just before starting the new one.
lock = open(os.path.join(HERE, "tray.lock"), "a")
for attempt in range(11):
    try:
        if sys.platform == "win32":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        break
    except OSError:
        if attempt == 10:
            print("TODO Manager is already running: look for its badge in the tray.")
            sys.exit(0)
        time.sleep(0.5)

import pystray
import webview
from PIL import Image, ImageDraw, ImageFont

import core
from core import PANEL_H, PANEL_W, S

WINDOWS = sys.platform == "win32"
icon = None


# ---------- tray icon ----------
def font(size):
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)  # Pillow 10.1+
    except TypeError:
        return ImageFont.load_default()


def icon_image():
    """64x64 badge: count of today + late tasks; red if anything is late, grey '!' when signed out."""
    n_today, n_late = core.counts()
    if S["error"] == "login":
        color, text = (134, 134, 139), "!"
    elif n_late:
        color, text = (217, 48, 37), str(min(n_today + n_late, 99))
    elif n_today:
        color, text = (37, 99, 235), str(min(n_today, 99))
    else:
        color, text = (30, 142, 62), "✓"
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, 62, 62), radius=14, fill=color)
    if text == "✓":  # drawn, not typed: many fonts have no ✓ glyph
        d.line([(17, 33), (28, 44), (47, 21)], fill="white", width=7, joint="curve")
    else:
        d.text((32, 33), text, font=font(38 if len(text) < 2 else 30), fill="white", anchor="mm")
    return img


def on_change():
    if icon:
        icon.icon = icon_image()
        icon.title = "TODO Manager  " + core.title()
        try:
            icon.update_menu()
        except Exception:
            pass


def notify(msg):
    try:
        icon.notify(msg, "To Do")
    except Exception:
        core.log(f"Notification: {msg}")


def make_icon():
    menu = pystray.Menu(
        pystray.MenuItem(lambda item: core.title(), None, enabled=False),
        pystray.MenuItem("Open TODO Manager", lambda: core.toggle_panel(), default=True),
        pystray.MenuItem("Refresh", lambda: threading.Thread(target=core.refresh_and_push, daemon=True).start()),
        pystray.MenuItem("Quit", lambda: os._exit(0)),
    )
    return pystray.Icon("todo-manager", icon_image(), "TODO Manager", menu)


# ---------- platform bits ----------
def panel_xy():
    corner = PANEL_CORNER or ("bottom-right" if WINDOWS else "top-right")
    s = webview.screens[0]
    x = s.x + s.width - PANEL_W - EDGE_MARGIN if "right" in corner else s.x + EDGE_MARGIN
    y = s.y + s.height - PANEL_H - BAR_SIZE if "bottom" in corner else s.y + BAR_SIZE - 16
    return x, y


def idle_seconds():
    if WINDOWS:
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(lii)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
        return ((ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000
    if shutil.which("xprintidle"):  # X11
        out = subprocess.run(["xprintidle"], capture_output=True, text=True).stdout.strip()
        if out.isdigit():
            return int(out) / 1000
    if shutil.which("gdbus"):  # GNOME, also on Wayland: "(uint64 12345,)"
        out = subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Mutter.IdleMonitor",
                              "--object-path", "/org/gnome/Mutter/IdleMonitor/Core",
                              "--method", "org.gnome.Mutter.IdleMonitor.GetIdletime"],
                             capture_output=True, text=True).stdout
        digits = "".join(c for c in out.split()[-1] if c.isdigit()) if out.strip() else ""
        if digits:
            return int(digits) / 1000
    return None  # unknown -> always counts as "at the computer"


def sound():
    if WINDOWS:
        import winsound
        winsound.MessageBeep(winsound.MB_OK)
    elif shutil.which("canberra-gtk-play"):
        subprocess.Popen(["canberra-gtk-play", "-i", "message"])


def open_todo():
    if WINDOWS:
        try:
            os.startfile("ms-todo:")  # Microsoft To Do app
            return
        except OSError:
            pass
    webbrowser.open("https://to-do.live.com")


core.HOOKS.update(notify=notify, on_change=on_change, place_panel=panel_xy, sound=sound,
                  open_todo=open_todo, idle_seconds=idle_seconds)


# ---------- start ----------
def run_icon_windows():
    """win32 tray: the icon's window must live in the thread that pumps its messages."""
    global icon
    icon = make_icon()
    icon.run()


core.window = webview.create_window(
    "TODO Manager", url=os.path.join(HERE, "panel.html"), js_api=core.Api(), width=PANEL_W, height=PANEL_H,
    frameless=True, easy_drag=False, on_top=True, resizable=False, hidden=True,
)

if WINDOWS:
    threading.Thread(target=run_icon_windows, daemon=True).start()
    webview.start(lambda: threading.Thread(target=core.loop, daemon=True).start())
else:
    icon = make_icon()
    icon.run_detached()  # GTK tray: shares the GTK main loop pywebview runs below
    webview.start(lambda: threading.Thread(target=core.loop, daemon=True).start(), gui="gtk")
