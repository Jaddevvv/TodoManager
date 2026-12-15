#!/bin/bash
# Installs the To Do tray app on Linux: system packages check, Python env, Microsoft login, auto-start at login.
# Run from the repo folder:  ./install-linux.sh      (safe to run again after an update)
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
AUTOSTART="$HOME/.config/autostart/todo-manager.desktop"
MENU="$HOME/.local/share/applications/todo-manager.desktop"

[ "$(uname)" = "Linux" ] || { echo "Linux only. macOS: ./install.sh   Windows: install-windows.ps1"; exit 1; }

# 1. System Python + GTK, WebKit and tray libraries (they can't come from pip)
PY=/usr/bin/python3
[ -x "$PY" ] && "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
  || { echo "Python 3.10+ needed at /usr/bin/python3."; exit 1; }
if ! "$PY" - <<'PYEOF' 2>/dev/null
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
for v in ("4.1", "4.0"):
    try:
        gi.require_version("WebKit2", v); break
    except ValueError:
        pass
from gi.repository import WebKit2
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
except ValueError:
    gi.require_version("AppIndicator3", "0.1")
PYEOF
then
  if command -v apt >/dev/null; then
    CMD="sudo apt install -y python3-venv python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 gir1.2-ayatanaappindicator3-0.1 xprintidle"
  elif command -v dnf >/dev/null; then
    CMD="sudo dnf install -y python3-gobject gtk3 webkit2gtk4.1 libayatana-appindicator-gtk3 xprintidle"
  elif command -v pacman >/dev/null; then
    CMD="sudo pacman -S --needed python-gobject gtk3 webkit2gtk-4.1 libayatana-appindicator xprintidle"
  else
    echo "Install with your package manager: PyGObject, GTK 3, WebKit2GTK 4.1, Ayatana AppIndicator 3, then run this again."
    exit 1
  fi
  echo "Missing system packages. This command installs them:"
  echo "  $CMD"
  read -r -p "Run it now? [y/N] " ok
  [ "$ok" = "y" ] || [ "$ok" = "Y" ] || exit 1
  $CMD
fi
echo "1/4 System packages OK"

# 2. Virtual env (sees the system GTK bindings) + packages
[ -d "$DIR/.venv" ] || "$PY" -m venv --system-site-packages "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip
"$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"
echo "2/4 Packages installed"

# 3. Microsoft login (browser opens the first time only)
[ -f "$DIR/.env" ] || cp "$DIR/.env.example" "$DIR/.env"
echo "3/4 Signing in to Microsoft To Do (a browser may open)..."
(cd "$DIR" && .venv/bin/python todo.py)

# 4. Start at login + now
mkdir -p "$(dirname "$AUTOSTART")"
cat > "$AUTOSTART" <<DESKTOP
[Desktop Entry]
Type=Application
Name=TODO Manager
Comment=Microsoft To Do in your tray
Exec=sh -c "cd '$DIR' && exec .venv/bin/python '$DIR/tray.py' >> reminder.log 2>&1"
X-GNOME-Autostart-enabled=true
NoDisplay=true
DESKTOP
# Same entry, visible in the app menu: to reopen the app after a Quit
mkdir -p "$(dirname "$MENU")"
{ grep -v -e '^NoDisplay' -e '^X-GNOME' "$AUTOSTART"; echo "Icon=$DIR/assets/icon.png"; echo "Categories=Utility;"; } > "$MENU"
pkill -f "$DIR/tray.py" 2>/dev/null || true
(cd "$DIR" && nohup setsid .venv/bin/python "$DIR/tray.py" >> reminder.log 2>&1 &)
echo "4/4 Running. Look for the ☑ badge in your tray. Quit it? Reopen TODO Manager from your app menu."
case "${XDG_CURRENT_DESKTOP:-}" in
  *GNOME*) echo "No icon on GNOME? Enable the 'AppIndicator and KStatusNotifierItem Support' extension." ;;
esac
