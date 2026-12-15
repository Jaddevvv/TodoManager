#!/bin/bash
# Installs the To Do menu bar app on macOS (on Linux it runs install-linux.sh; Windows: install-windows.ps1): Python env, Microsoft login, auto-start at login.
# Run from the repo folder:  ./install.sh      (safe to run again after an update)
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.todo-manager.menubar"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

[ "$(uname)" = "Linux" ] && exec "$DIR/install-linux.sh"
[ "$(uname)" = "Darwin" ] || { echo "macOS or Linux only. Windows: install-windows.ps1"; exit 1; }

# 1. Python 3.10+
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
[ -n "$PY" ] || { echo "Python 3.10+ needed. Install it with:  brew install python"; exit 1; }
echo "1/4 Python: $PY"

# 2. Virtual env + packages
[ -d "$DIR/.venv" ] || "$PY" -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip
"$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"
echo "2/4 Packages installed"

# 3. Microsoft login (browser opens the first time only)
[ -f "$DIR/.env" ] || cp "$DIR/.env.example" "$DIR/.env"
echo "3/4 Signing in to Microsoft To Do (a browser may open)..."
(cd "$DIR" && .venv/bin/python todo.py)

# 4. Start at login + now
launchctl unload "$PLIST" 2>/dev/null || true
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>              <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$DIR/.venv/bin/python</string>
        <string>$DIR/notify.py</string>
    </array>
    <key>WorkingDirectory</key>   <string>$DIR</string>
    <key>RunAtLoad</key>          <true/>
    <key>KeepAlive</key>          <dict><key>SuccessfulExit</key><false/></dict>
    <key>ProcessType</key>        <string>Interactive</string>
    <key>StandardOutPath</key>    <string>$DIR/reminder.log</string>
    <key>StandardErrorPath</key>  <string>$DIR/reminder.log</string>
</dict>
</plist>
EOF
launchctl load "$PLIST"

# Launcher in Applications, to reopen the app after a Quit (an existing one is kept, with its icon)
APPS="/Applications"; [ -w "$APPS" ] || APPS="$HOME/Applications"
APP="$APPS/TODO Manager.app"
if [ ! -e "$APP" ]; then
  mkdir -p "$APPS"
  osacompile -o "$APP" -e "do shell script \"launchctl kickstart gui/\$(id -u)/$LABEL 2>/dev/null || launchctl bootstrap gui/\$(id -u) ~/Library/LaunchAgents/$LABEL.plist\""
  cp "$DIR/assets/icon.icns" "$APP/Contents/Resources/applet.icns"
  /usr/libexec/PlistBuddy -c 'Delete :CFBundleIconName' "$APP/Contents/Info.plist" 2>/dev/null || true
  /usr/libexec/PlistBuddy -c 'Add :LSUIElement bool true' "$APP/Contents/Info.plist"
  codesign --force -s - "$APP" 2>/dev/null
fi
echo "4/4 Running. Look for ☑ in your menu bar. Quit it? Reopen TODO Manager from $APPS."
