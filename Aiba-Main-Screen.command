#!/bin/zsh
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$SCRIPT_DIR"
LAUNCHER_SCRIPT="$APP_DIR/Aiba-Launcher.command"
LOG_FILE="$APP_DIR/data/logs/aiba-launcher.log"

cd "$APP_DIR" || exit 1
mkdir -p "$APP_DIR/data/logs"
touch "$LOG_FILE"

echo "Aiba Main Screen Launcher"
echo "Starting the app and opening the main UI window..."
echo

if [ ! -f "$LAUNCHER_SCRIPT" ]; then
  echo "Launcher script not found: $LAUNCHER_SCRIPT"
  if [ -t 0 ]; then
    read -k 1 "?Press any key to close..."
    echo
  fi
  exit 1
fi

chmod +x "$LAUNCHER_SCRIPT" >/dev/null 2>&1 || true
"$LAUNCHER_SCRIPT"
LAUNCH_STATUS=$?

if [ "$LAUNCH_STATUS" -ne 0 ]; then
  echo
  echo "Launcher exited with status $LAUNCH_STATUS."
  echo "Recent logs:"
  tail -n 80 "$LOG_FILE" 2>/dev/null || true
  echo
  if [ -t 0 ]; then
    read -k 1 "?Press any key to close..."
    echo
  fi
fi

exit "$LAUNCH_STATUS"
