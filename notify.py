"""
TODO Manager for Microsoft To Do: macOS menu bar app. launchd starts it at login and keeps it running.
(Windows + Linux: see tray.py. Settings for all three: CONFIG block at the top of core.py.)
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

import os
import subprocess
import threading

import webview
from AppKit import (NSApplication, NSEvent, NSEventMaskLeftMouseDown, NSEventMaskLeftMouseUp,
                    NSEventMaskRightMouseDown, NSEventMaskRightMouseUp, NSEventTypeRightMouseUp,
                    NSMenu, NSMenuItem, NSScreen, NSStatusBar, NSVariableStatusItemLength)
from Foundation import NSObject
from PyObjCTools import AppHelper

import core
from core import PANEL_H, PANEL_W, S, bg


def osa(script):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True)


class Target(NSObject):
    def clicked_(self, sender):
        if NSApplication.sharedApplication().currentEvent().type() == NSEventTypeRightMouseUp:
            status_item.popUpStatusItemMenu_(menu)  # Refresh / Quit
        else:
            core.toggle_panel()

    def refresh_(self, sender):
        threading.Thread(target=core.refresh_and_push, daemon=True).start()

    def quit_(self, sender):
        os._exit(0)  # launchd only restarts it after a crash


def panel_xy():
    """Panel right under the menu bar icon, kept on screen."""
    f = status_item.button().window().frame()
    screen_w = NSScreen.mainScreen().frame().size.width
    x = int(f.origin.x + f.size.width / 2 - PANEL_W / 2)
    return max(8, min(x, int(screen_w - PANEL_W - 8))), 34


def idle_seconds():
    out = subprocess.run("ioreg -c IOHIDSystem | awk '/HIDIdleTime/ {print int($NF/1000000000); exit}'",
                         shell=True, capture_output=True, text=True).stdout.strip()
    return int(out) if out else None


def open_todo():
    if subprocess.run(["open", "-a", "Microsoft To Do"], capture_output=True).returncode != 0:
        subprocess.run(["open", "https://to-do.live.com"])  # app not installed -> web version


core.HOOKS.update(
    notify=lambda msg: osa(f'display notification "{msg}" with title "To Do"'),
    on_change=lambda: AppHelper.callAfter(lambda: status_item.button().setTitle_(core.title())),
    place_panel=panel_xy,
    sound=lambda: subprocess.Popen(["afplay", "-v", "0.3", "/System/Library/Sounds/Tink.aiff"]),
    open_todo=open_todo,
    idle_seconds=idle_seconds,
)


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
            lambda e: bg(core.hide_panel) if S["visible"] and not S["auto"] else None)
        threading.Thread(target=core.loop, daemon=True).start()
    AppHelper.callAfter(setup)


core.window = webview.create_window(
    "TODO Manager", url=os.path.join(core.HERE, "panel.html"), js_api=core.Api(), width=PANEL_W, height=PANEL_H,
    frameless=True, easy_drag=False, transparent=True, on_top=True, focus=False, resizable=False, hidden=True,
)
webview.start(start)
