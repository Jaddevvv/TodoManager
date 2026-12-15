#!/bin/bash
# Stops the menu bar app, removes auto-start and the launcher in Applications. Your login (token_cache.json) and the folder stay.
[ "$(uname)" = "Linux" ] && exec "$(dirname "$0")/uninstall-linux.sh"
PLIST="$HOME/Library/LaunchAgents/com.todo-manager.menubar.plist"
launchctl unload "$PLIST" 2>/dev/null
rm -f "$PLIST"
for APP in "/Applications/TODO Manager.app" "$HOME/Applications/TODO Manager.app"; do
  # only delete it if it's our launcher
  osadecompile "$APP/Contents/Resources/Scripts/main.scpt" 2>/dev/null | grep -q "com.todo-manager.menubar" && rm -rf "$APP"
done
echo "Uninstalled. Delete this folder too if you want everything gone."
