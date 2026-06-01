#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$SCRIPT_DIR"
LAUNCHER_PATH="$APP_DIR/Aiba-Launcher.command"
LAUNCH_AGENT_ID="com.aiba.launcher"
LAUNCH_AGENT_PLIST="$HOME/Library/LaunchAgents/$LAUNCH_AGENT_ID.plist"

if [ -f "$LAUNCH_AGENT_PLIST" ]; then
  launchctl disable "gui/$(id -u)/$LAUNCH_AGENT_ID" >/dev/null 2>&1 || true
  launchctl bootout "gui/$(id -u)" "$LAUNCH_AGENT_PLIST" >/dev/null 2>&1 || true
  rm -f "$LAUNCH_AGENT_PLIST"
fi

chmod +x "$LAUNCHER_PATH" >/dev/null 2>&1 || true

osascript <<APPLESCRIPT
tell application "System Events"
  set launcherPath to "$LAUNCHER_PATH"
  set existingItems to every login item whose path is launcherPath
  if (count of existingItems) is 0 then
    make login item at end with properties {name:"Aiba Launcher", path:launcherPath, hidden:false}
  end if
end tell
APPLESCRIPT

echo "Aiba auto-start enabled at login (Login Item)."
echo "Login item path: $LAUNCHER_PATH"
