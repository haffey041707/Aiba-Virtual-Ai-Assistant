#!/bin/zsh
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
ICON_FILE="$APP_DIR/assets/AibaLauncher.icns"
DESKTOP_SHORTCUT="$HOME/Desktop/Aiba Ai.app"
TARGETS=(
  "$APP_DIR/Aiba-Launcher.command"
  "$APP_DIR/Aiba-Main-Screen.command"
  "$HOME/Desktop/Aiba-Open-Now.command"
)

if [ ! -f "$ICON_FILE" ]; then
  echo "Icon file not found: $ICON_FILE"
  exit 1
fi

APPLIED_WITH_SWIFT=0
if command -v xcrun >/dev/null 2>&1 && xcrun --find swiftc >/dev/null 2>&1; then
  SWIFT_FILE="$(mktemp /tmp/aiba_seticon.XXXXXX.swift)"
  SWIFT_BIN="$(mktemp /tmp/aiba_seticon_bin.XXXXXX)"
  cat > "$SWIFT_FILE" <<'SWIFT'
import Cocoa

let args = CommandLine.arguments
guard args.count == 3 else { exit(1) }
let iconPath = args[1]
let targetPath = args[2]

guard let image = NSImage(contentsOfFile: iconPath) else { exit(1) }
let ok = NSWorkspace.shared.setIcon(image, forFile: targetPath, options: [])
exit(ok ? 0 : 1)
SWIFT

  if xcrun swiftc "$SWIFT_FILE" -o "$SWIFT_BIN" >/dev/null 2>&1; then
    APPLIED_WITH_SWIFT=1
    for target in "${TARGETS[@]}"; do
      if [ ! -f "$target" ]; then
        echo "Skipping missing target: $target"
        continue
      fi
      if "$SWIFT_BIN" "$ICON_FILE" "$target" >/dev/null 2>&1; then
        SetFile -a C "$target" >/dev/null 2>&1 || true
        echo "Applied icon: $target"
      else
        echo "Warning: Could not apply icon: $target"
      fi
    done

    if [ -d "$DESKTOP_SHORTCUT" ]; then
      if "$SWIFT_BIN" "$ICON_FILE" "$DESKTOP_SHORTCUT" >/dev/null 2>&1; then
        SetFile -a C "$DESKTOP_SHORTCUT" >/dev/null 2>&1 || true
        echo "Applied icon: $DESKTOP_SHORTCUT"
      else
        echo "Warning: Could not apply icon to desktop shortcut app."
      fi
    fi
  else
    echo "Warning: Swift compiler failed. Falling back to resource-fork icon apply."
  fi

  rm -f "$SWIFT_FILE" "$SWIFT_BIN"
else
  echo "Warning: swift compiler not available. Falling back to resource-fork icon apply."
fi

if [ "$APPLIED_WITH_SWIFT" != "1" ]; then
  if ! command -v DeRez >/dev/null 2>&1 || ! command -v Rez >/dev/null 2>&1 || ! command -v SetFile >/dev/null 2>&1 || ! command -v sips >/dev/null 2>&1; then
    echo "Required macOS tools are missing (DeRez/Rez/SetFile/sips)."
    exit 1
  fi
  sips -i "$ICON_FILE" >/dev/null 2>&1 || true
  TMP_RSRC="$(mktemp /tmp/aiba_icon.XXXXXX)"
  trap 'rm -f "$TMP_RSRC"' EXIT
  DeRez -only icns "$ICON_FILE" > "$TMP_RSRC"
  for target in "${TARGETS[@]}"; do
    if [ ! -f "$target" ]; then
      echo "Skipping missing target: $target"
      continue
    fi
    Rez -append "$TMP_RSRC" -o "$target" >/dev/null 2>&1
    SetFile -a C "$target"
    echo "Applied icon: $target"
  done
fi

echo "Launcher icon updated."
