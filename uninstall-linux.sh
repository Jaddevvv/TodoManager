#!/bin/bash
# Stops the tray app and removes auto-start and the app menu entry. Your login (token_cache.json) and the folder stay.
DIR="$(cd "$(dirname "$0")" && pwd)"
pkill -f "$DIR/tray.py" 2>/dev/null
rm -f "$HOME/.config/autostart/todo-manager.desktop" "$HOME/.local/share/applications/todo-manager.desktop"
echo "Uninstalled. Delete this folder too if you want everything gone."
