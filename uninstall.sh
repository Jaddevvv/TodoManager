#!/bin/bash
# Stops the menu bar app and removes auto-start. Your login (token_cache.json) and the folder stay.
[ "$(uname)" = "Linux" ] && exec "$(dirname "$0")/uninstall-linux.sh"
PLIST="$HOME/Library/LaunchAgents/com.todo-manager.menubar.plist"
launchctl unload "$PLIST" 2>/dev/null
rm -f "$PLIST"
echo "Uninstalled. Delete this folder too if you want everything gone."
