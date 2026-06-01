#!/bin/zsh
set -euo pipefail

LAUNCH_AGENT_ID="com.aiba.launcher"
LAUNCH_AGENT_PLIST="$HOME/Library/LaunchAgents/$LAUNCH_AGENT_ID.plist"
LAUNCHER_PATH="/Users/muhammadhafeez/Desktop/frontend/Aiba-Launcher.command"

osascript <<APPLESCRIPT
tell application "System Events"
  set launcherPath to "$LAUNCHER_PATH"
  set existingItems to every login item whose path is launcherPath
  repeat with itemRef in existingItems
    delete itemRef
  end repeat
end tell
APPLESCRIPT

if [ -f "$LAUNCH_AGENT_PLIST" ]; then
  launchctl disable "gui/$(id -u)/$LAUNCH_AGENT_ID" >/dev/null 2>&1 || true
  launchctl bootout "gui/$(id -u)" "$LAUNCH_AGENT_PLIST" >/dev/null 2>&1 || true
  rm -f "$LAUNCH_AGENT_PLIST"
fi

echo "Aiba auto-start disabled."
