#!/bin/zsh
set +x
set +v

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_FILE="$APP_DIR/.env"
LOG_DIR="$APP_DIR/data/logs"
LOG_FILE="$LOG_DIR/aiba-launcher.log"
API_HEALTH="http://127.0.0.1:5201/api/health"
UI_BASE="http://localhost:5200"
UI_HEALTH="$UI_BASE"
API_BASE="http://localhost:5201"
LOCK_DIR="$APP_DIR/data/.launcher-lock"
FORCE_MIC_PROMPT_ON_OPEN="${AIBA_FORCE_MIC_PROMPT_ON_OPEN:-0}"
CHROME_UI_PROFILE_DIR="$APP_DIR/data/chrome-main-ui-profile"
CHROME_UI_PREFS="$CHROME_UI_PROFILE_DIR/Default/Preferences"
MIC_PROMPT_RESET_DONE=0
LOCAL_PG_APP="$APP_DIR/data/Postgres.app"
LOCAL_PG_BIN="$LOCAL_PG_APP/Contents/Versions/latest/bin"
LOCAL_PG_DATA="$APP_DIR/data/pgdata"
LOCAL_PG_LOG="$APP_DIR/data/postgres-server.log"
LOCAL_PG_USER="aiba_user"
LOCAL_PG_DB="aiba_db"
POSTGRES_MONITOR_SCRIPT="$APP_DIR/Aiba-Postgres-Monitor.command"
OPEN_POSTGRES_MONITOR="${AIBA_OPEN_POSTGRES_MONITOR:-1}"

mkdir -p "$LOG_DIR"
cd "$APP_DIR" || exit 1

if [ -f "$ENV_FILE" ]; then
  set -a
  . "$ENV_FILE"
  set +a
fi

LOCAL_PG_PASS="${AIBA_POSTGRES_PASSWORD:-}"
if [ -z "$LOCAL_PG_PASS" ] && [[ "${AIBA_DATABASE_URL:-}" == postgres*://*:*@* ]]; then
  _dsn_without_scheme="${AIBA_DATABASE_URL#postgresql://}"
  _dsn_without_scheme="${_dsn_without_scheme#postgres://}"
  _dsn_creds="${_dsn_without_scheme%%@*}"
  if [[ "$_dsn_creds" == *:* && "$_dsn_without_scheme" != "$_dsn_creds" ]]; then
    LOCAL_PG_PASS="${_dsn_creds#*:}"
  fi
fi
LOCAL_PG_PASS="${LOCAL_PG_PASS:-change_me}"

# Local PostgreSQL DSN fallback (override in .env for real local credentials).
DEFAULT_AIBA_DATABASE_URL="postgresql://${LOCAL_PG_USER}:${LOCAL_PG_PASS}@localhost:5432/${LOCAL_PG_DB}"
if [ -z "${AIBA_DATABASE_URL:-}" ]; then
  export AIBA_DATABASE_URL="$DEFAULT_AIBA_DATABASE_URL"
fi
if [ -z "${DATABASE_URL:-}" ]; then
  export DATABASE_URL="$AIBA_DATABASE_URL"
fi
export AIBA_FORCE_MIC_PROMPT_ON_OPEN="$FORCE_MIC_PROMPT_ON_OPEN"

cleanup_lock() {
  rmdir "$LOCK_DIR" >/dev/null 2>&1 || true
}
trap cleanup_lock EXIT INT TERM

pause_before_exit() {
  if [ -t 0 ]; then
    read -k 1 "?Press any key to close..."
    echo
  fi
}

is_postgres_url() {
  [[ "$AIBA_DATABASE_URL" == postgres://* || "$AIBA_DATABASE_URL" == postgresql://* ]]
}

is_local_postgres_target() {
  [[ "$AIBA_DATABASE_URL" == *"@localhost:5432/"* || "$AIBA_DATABASE_URL" == *"@127.0.0.1:5432/"* ]]
}

bootstrap_local_postgres() {
  if ! is_postgres_url || ! is_local_postgres_target; then
    return 0
  fi
  if [ ! -x "$LOCAL_PG_BIN/postgres" ]; then
    return 0
  fi

  local pg_isready_bin="$LOCAL_PG_BIN/pg_isready"
  local pg_ctl_bin="$LOCAL_PG_BIN/pg_ctl"
  local initdb_bin="$LOCAL_PG_BIN/initdb"
  local psql_bin="$LOCAL_PG_BIN/psql"
  local pg_pw_file="$APP_DIR/data/.pgpw"

  if "$pg_isready_bin" -h localhost -p 5432 >/dev/null 2>&1; then
    return 0
  fi

  local port_pids
  port_pids="$(lsof -tiTCP:5432 -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$port_pids" ]; then
    echo "Port 5432 is busy. Releasing it for local PostgreSQL..."
    echo "$port_pids" | xargs kill >/dev/null 2>&1 || true
    sleep 1
  fi

  if [ ! -f "$LOCAL_PG_DATA/PG_VERSION" ]; then
    echo "Initializing local PostgreSQL data directory..."
    rm -rf "$LOCAL_PG_DATA" >/dev/null 2>&1 || true
    mkdir -p "$LOCAL_PG_DATA"
    printf '%s\n' "$LOCAL_PG_PASS" > "$pg_pw_file"
    "$initdb_bin" -D "$LOCAL_PG_DATA" -U "$LOCAL_PG_USER" --pwfile="$pg_pw_file" --auth-host=scram-sha-256 --auth-local=trust >/dev/null
    rm -f "$pg_pw_file"
  fi

  if ! "$pg_ctl_bin" -D "$LOCAL_PG_DATA" status >/dev/null 2>&1; then
    echo "Starting local PostgreSQL server..."
    "$pg_ctl_bin" -D "$LOCAL_PG_DATA" -l "$LOCAL_PG_LOG" -o "-p 5432 -h localhost" start >/dev/null
    sleep 2
  fi

  export PGPASSWORD="$LOCAL_PG_PASS"
  local db_exists
  db_exists="$("$psql_bin" -h localhost -p 5432 -U "$LOCAL_PG_USER" -d postgres -Atqc "SELECT 1 FROM pg_database WHERE datname='$LOCAL_PG_DB';" 2>/dev/null || true)"
  if [ "$db_exists" != "1" ]; then
    "$psql_bin" -h localhost -p 5432 -U "$LOCAL_PG_USER" -d postgres -c "CREATE DATABASE $LOCAL_PG_DB;" >/dev/null
  fi
  unset PGPASSWORD
}

open_screen() {
  local target_url="$1"
  local app_arg="--app=$target_url"
  local profile_arg="--user-data-dir=$CHROME_UI_PROFILE_DIR"
  local mic_auto_accept_flag="--auto-accept-camera-and-microphone-capture"
  local quiet_start_flag_1="--no-first-run"
  local quiet_start_flag_2="--no-default-browser-check"

  force_front_visible_window() {
    local app_name="$1"
    local url="$2"
    [ -n "$app_name" ] || return 0
    # The app-window launch itself handles focus. Activating the generic browser
    # can bring forward an unrelated normal Chrome/Edge window instead of Aiba.
    return 0
  }

  reset_chrome_mic_permission_prompt() {
    if [ "$MIC_PROMPT_RESET_DONE" = "1" ]; then
      return 0
    fi
    MIC_PROMPT_RESET_DONE=1

    mkdir -p "$CHROME_UI_PROFILE_DIR/Default"

    # Apply reset only when user asks for forced prompt or when old localhost
    # entries are blocked and need recovery.
    if [ ! -f "$CHROME_UI_PREFS" ]; then
      return 0
    fi

    # Ensure profile settings are editable.
    pkill -f -- "--user-data-dir=$CHROME_UI_PROFILE_DIR" >/dev/null 2>&1 || true
    sleep 0.2

    "$PY_BIN" - "$CHROME_UI_PREFS" <<'PY'
import json
import os
import sys
from pathlib import Path

prefs_path = Path(sys.argv[1])
force_value = str(os.getenv("AIBA_FORCE_MIC_PROMPT_ON_OPEN", "0")).strip().lower()
force_full_reset = force_value in {"1", "true", "yes", "on"}
try:
    raw = prefs_path.read_text(encoding="utf-8")
    data = json.loads(raw)
except Exception:
    raise SystemExit(0)

changed = False
profile = data.get("profile")
if not isinstance(profile, dict):
    profile = {}
    data["profile"] = profile
    changed = True
content_settings = profile.get("content_settings")
if not isinstance(content_settings, dict):
    content_settings = {}
    profile["content_settings"] = content_settings
    changed = True
exceptions = content_settings.get("exceptions")
if not isinstance(exceptions, dict):
    exceptions = {}
    content_settings["exceptions"] = exceptions
    changed = True

if isinstance(exceptions, dict):
    for bucket in ("media_stream_mic", "media_stream_camera", "media_engagement"):
        entries = exceptions.get(bucket)
        if not isinstance(entries, dict):
            continue
        for key in list(entries.keys()):
            if "127.0.0.1" not in key and "localhost" not in key:
                continue
            payload = entries.get(key)
            setting = payload.get("setting") if isinstance(payload, dict) else None
            is_block = str(setting).strip() == "2"
            if force_full_reset or is_block:
                entries.pop(key, None)
                changed = True

if isinstance(exceptions, dict):
    mic_entries = exceptions.get("media_stream_mic")
    if not isinstance(mic_entries, dict):
        mic_entries = {}
        exceptions["media_stream_mic"] = mic_entries
        changed = True
    allow_targets = [
        "http://localhost:5200,*",
        "http://127.0.0.1:5200,*",
        "http://localhost,*",
        "http://127.0.0.1,*",
    ]
    for target in allow_targets:
        existing = mic_entries.get(target)
        if not isinstance(existing, dict) or str(existing.get("setting")).strip() != "1":
            mic_entries[target] = {"setting": 1}
            changed = True

    embargo_entries = exceptions.get("permission_autoblocking_data")
    if isinstance(embargo_entries, dict):
        for key in list(embargo_entries.keys()):
            if "127.0.0.1" in key or "localhost" in key:
                embargo_entries.pop(key, None)
                changed = True

permission_actions = content_settings.get("permission_actions")
if force_full_reset and isinstance(permission_actions, dict):
    for bucket in ("mic_stream", "camera_stream"):
        actions = permission_actions.get(bucket)
        if isinstance(actions, list) and actions:
            permission_actions[bucket] = []
            changed = True

session_cfg = data.get("session")
if not isinstance(session_cfg, dict):
    session_cfg = {}
    data["session"] = session_cfg
    changed = True
if session_cfg.get("restore_on_startup") != 5:
    session_cfg["restore_on_startup"] = 5
    changed = True
if session_cfg.get("startup_urls") != []:
    session_cfg["startup_urls"] = []
    changed = True
if profile.get("exit_type") != "Normal":
    profile["exit_type"] = "Normal"
    changed = True
if data.get("exited_cleanly") is not True:
    data["exited_cleanly"] = True
    changed = True

if changed:
    try:
        prefs_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    except Exception:
        pass
PY
  }

  clear_chrome_restored_windows() {
    emulate -L zsh
    setopt null_glob
    local default_dir="$CHROME_UI_PROFILE_DIR/Default"
    rm -f "$default_dir/Current Session" "$default_dir/Current Tabs" "$default_dir/Last Session" "$default_dir/Last Tabs" >/dev/null 2>&1 || true
    if [ -d "$default_dir/Sessions" ]; then
      local session_files=("$default_dir"/Sessions/Session_* "$default_dir"/Sessions/Tabs_*)
      if [ "${#session_files[@]}" -gt 0 ]; then
        rm -f -- "${session_files[@]}" >/dev/null 2>&1 || true
      fi
    fi
  }

  bring_running_browser_to_front() {
    local app_name="$1"
    [ -n "$app_name" ] || return 0
    if pgrep -x "$app_name" >/dev/null 2>&1; then
      /usr/bin/open -a "$app_name" >/dev/null 2>&1 || true
    fi
  }

  bring_any_running_browser_to_front() {
    bring_running_browser_to_front "Google Chrome"
    bring_running_browser_to_front "Safari"
    bring_running_browser_to_front "Chromium"
    bring_running_browser_to_front "Microsoft Edge"
  }

  get_browser_window_count() {
    local app_name="$1"
    local count_value=""
    if [ -z "$app_name" ]; then
      echo ""
      return 0
    fi
    count_value="$(osascript -e "tell application \"$app_name\" to count windows" 2>/dev/null | tr -d '[:space:]')"
    echo "$count_value"
  }

  ensure_backend_window_visible() {
    local app_name="$1"
    [ -n "$app_name" ] || return 0

    # Keep this to activation only. AppleScript window checks can be blocked by
    # macOS privacy settings, and treating that as "no window" opened duplicates.
    sleep 0.3
    force_front_visible_window "$app_name" "$target_url"
    return 0
  }

  reset_chrome_mic_permission_prompt
  clear_chrome_restored_windows

  if [ "$(uname)" = "Darwin" ]; then
    # Open dedicated backend main-screen app window (no address bar).
    if open -na "Google Chrome" --args "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1; then
      ensure_backend_window_visible "Google Chrome"
      return 0
    fi
    if open -na "Chromium" --args "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1; then
      ensure_backend_window_visible "Chromium"
      return 0
    fi
    if open -na "Microsoft Edge" --args "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1; then
      ensure_backend_window_visible "Microsoft Edge"
      return 0
    fi
    # Do not fallback to normal browser tab mode here.
    return 1
  fi
  if command -v google-chrome >/dev/null 2>&1; then
    nohup google-chrome "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1 &
    return 0
  fi
  if command -v google-chrome-stable >/dev/null 2>&1; then
    nohup google-chrome-stable "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1 &
    return 0
  fi
  if command -v chromium-browser >/dev/null 2>&1; then
    nohup chromium-browser "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1 &
    return 0
  fi
  if command -v chromium >/dev/null 2>&1; then
    nohup chromium "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1 &
    return 0
  fi
  if command -v microsoft-edge >/dev/null 2>&1; then
    nohup microsoft-edge "$profile_arg" "$mic_auto_accept_flag" "$quiet_start_flag_1" "$quiet_start_flag_2" "$app_arg" >/dev/null 2>&1 &
    return 0
  fi
  if command -v xdg-open >/dev/null 2>&1; then
    nohup xdg-open "$target_url" >/dev/null 2>&1 &
    return 0
  fi
  return 1
}

open_screen_once() {
  local target_url="$1"
  open_screen "$target_url"
}

open_postgres_monitor_once() {
  local flag
  flag="$(printf '%s' "$OPEN_POSTGRES_MONITOR" | tr '[:upper:]' '[:lower:]')"
  if [[ "$flag" == "0" || "$flag" == "false" || "$flag" == "no" || "$flag" == "off" ]]; then
    return 0
  fi
  if [ ! -f "$POSTGRES_MONITOR_SCRIPT" ]; then
    return 0
  fi

  chmod +x "$POSTGRES_MONITOR_SCRIPT" >/dev/null 2>&1 || true

  if pgrep -f "Aiba-Postgres-Monitor.command" >/dev/null 2>&1; then
    return 0
  fi

  if [ "$(uname)" = "Darwin" ]; then
    /usr/bin/open "$POSTGRES_MONITOR_SCRIPT" >/dev/null 2>&1 || true
    return 0
  fi

  nohup "$POSTGRES_MONITOR_SCRIPT" >/dev/null 2>&1 &
}

if [ -x "$APP_DIR/venv/bin/python3" ]; then
  PY_BIN="$APP_DIR/venv/bin/python3"
else
  PY_BIN="$(command -v python3)"
fi
SYS_PY_BIN="$(command -v python3 || true)"

if is_postgres_url && [ -n "$SYS_PY_BIN" ] && [ "$SYS_PY_BIN" != "$PY_BIN" ]; then
  if ! "$SYS_PY_BIN" -c "import importlib.util,sys;raise SystemExit(0 if importlib.util.find_spec('psycopg2') else 1)" >/dev/null 2>&1; then
    SYS_PY_BIN=""
  fi
fi

if [ -z "$PY_BIN" ]; then
  echo "Error: Python 3 not found."
  pause_before_exit
  exit 1
fi

if [ ! -f "$APP_DIR/main.py" ]; then
  echo "Error: main.py not found: $APP_DIR/main.py"
  pause_before_exit
  exit 1
fi

bootstrap_local_postgres

OPEN_URL="$UI_BASE/?_ts=$(date +%s)&api=$API_BASE"

# Single-launch guard:
# - if stale lock: recover it
# - if active lock: do not restart/kill anything; wait and open existing screen reliably
if ! mkdir "$LOCK_DIR" >/dev/null 2>&1; then
  LOCK_AGE=0
  if stat -f '%m' "$LOCK_DIR" >/dev/null 2>&1; then
    NOW_TS="$(date +%s)"
    LOCK_TS="$(stat -f '%m' "$LOCK_DIR" 2>/dev/null || echo 0)"
    LOCK_AGE=$((NOW_TS - LOCK_TS))
  fi
  if [ "$LOCK_AGE" -ge 60 ]; then
    rmdir "$LOCK_DIR" >/dev/null 2>&1 || true
    mkdir "$LOCK_DIR" >/dev/null 2>&1 || exit 0
  else
    LOCK_READY=0
    for _ in {1..30}; do
      if curl -fsS --connect-timeout 1 --max-time 1 "$API_HEALTH" >/dev/null 2>&1 && \
         curl -fsS --connect-timeout 1 --max-time 1 "$UI_BASE" >/dev/null 2>&1; then
        LOCK_READY=1
        open_postgres_monitor_once
        if open_screen_once "$OPEN_URL"; then
          echo "Aiba backend is already running. Opened backend screen."
          echo "API: $API_BASE"
          echo "UI:  $UI_BASE"
          exit 0
        fi
        echo "Aiba backend is already running."
        echo "Could not auto-open backend screen."
        echo "API: $API_BASE"
        echo "UI:  $UI_BASE"
        exit 0
      fi
      sleep 0.5
    done
    if [ "$LOCK_READY" = "1" ]; then
      echo "Aiba may already be starting in another launcher process."
      echo "Could not open backend main screen yet. Log: $LOG_FILE"
      exit 1
    fi
    echo "Recovering stale launcher lock (backend was not healthy)."
    rmdir "$LOCK_DIR" >/dev/null 2>&1 || true
    mkdir "$LOCK_DIR" >/dev/null 2>&1 || exit 1
  fi
fi

wait_until_ready() {
  local max_tries="${1:-60}"
  local ok=0
  for _ in $(seq 1 "$max_tries"); do
    if curl -fsS --connect-timeout 1 --max-time 1 "$API_HEALTH" >/dev/null 2>&1 && \
       curl -fsS --connect-timeout 1 --max-time 1 "$UI_HEALTH" >/dev/null 2>&1; then
      ok=1
      break
    fi
    sleep 0.5
  done
  [ "$ok" = "1" ]
}

# If backend already healthy, just open screen immediately (no second click needed).
if curl -fsS --connect-timeout 1 --max-time 1 "$API_HEALTH" >/dev/null 2>&1 && \
   curl -fsS --connect-timeout 1 --max-time 1 "$UI_HEALTH" >/dev/null 2>&1; then
  open_postgres_monitor_once
  if open_screen_once "$OPEN_URL"; then
    echo "Aiba backend is already running. Opened backend screen."
    echo "API: $API_BASE"
    echo "UI:  $UI_BASE"
    exit 0
  fi
  echo "Aiba backend is already running."
  echo "Could not auto-open backend screen."
  echo "API: $API_BASE"
  echo "UI:  $UI_BASE"
  exit 0
fi

# Clean stale backend process from this project before restart.
OLD_PIDS="$(pgrep -f "$APP_DIR/main.py" 2>/dev/null || true)"
if [ -n "$OLD_PIDS" ]; then
  echo "Stopping stale Aiba process..."
  echo "$OLD_PIDS" | xargs kill >/dev/null 2>&1 || true
  sleep 1
fi

# Also clear stale listeners on Aiba ports (covers IDE-run main.py without full path).
PORT_PIDS="$(
  {
    lsof -tiTCP:5200 -sTCP:LISTEN 2>/dev/null || true
    lsof -tiTCP:5201 -sTCP:LISTEN 2>/dev/null || true
  } | sort -u
)"
if [ -n "$PORT_PIDS" ]; then
  echo "Releasing stale Aiba ports..."
  echo "$PORT_PIDS" | xargs kill >/dev/null 2>&1 || true
  sleep 1
fi

echo "Starting Aiba backend..."
export AIBA_ENABLE_LAUNCHER_HANDOFF=0
export AIBA_LAUNCHED_VIA_SCRIPT=1
export AIBA_NO_AUTO_UI=1
export AIBA_NO_WEB_TAB=1
export AIBA_STRICT_APP_WINDOW=1
export AIBA_BACKEND_ONLY=0
export AIBA_SKIP_GEMINI_BOOT=1

nohup "$PY_BIN" -u "$APP_DIR/main.py" >> "$LOG_FILE" 2>&1 &
AIBA_PID=$!
echo "Aiba PID: $AIBA_PID"

# Runtime safety: if selected Python exits immediately, retry once with system Python.
sleep 1
if ! kill -0 "$AIBA_PID" >/dev/null 2>&1; then
  if [ -n "$SYS_PY_BIN" ] && [ "$SYS_PY_BIN" != "$PY_BIN" ]; then
    echo "Primary Python runtime exited early. Retrying with system Python..."
    PY_BIN="$SYS_PY_BIN"
    nohup "$PY_BIN" -u "$APP_DIR/main.py" >> "$LOG_FILE" 2>&1 &
    AIBA_PID=$!
    echo "Aiba PID (system python): $AIBA_PID"
  fi
fi

open_postgres_monitor_once
echo "Waiting for Aiba backend before opening the screen..."

READY=0
if wait_until_ready 60; then
  READY=1
fi

# If backend never became healthy, retry once with system Python runtime.
if [ "$READY" != "1" ] && [ -n "$SYS_PY_BIN" ] && [ "$SYS_PY_BIN" != "$PY_BIN" ]; then
  echo "Backend not healthy yet. Retrying with system Python runtime..."
  if [ -n "$AIBA_PID" ] && kill -0 "$AIBA_PID" >/dev/null 2>&1; then
    kill "$AIBA_PID" >/dev/null 2>&1 || true
    sleep 1
  fi
  PY_BIN="$SYS_PY_BIN"
  nohup "$PY_BIN" -u "$APP_DIR/main.py" >> "$LOG_FILE" 2>&1 &
  AIBA_PID=$!
  echo "Aiba PID (system python retry): $AIBA_PID"
  if wait_until_ready 60; then
    READY=1
  fi
fi

if [ "$READY" = "1" ]; then
  OPEN_URL="$UI_BASE/?_ts=$(date +%s)&api=$API_BASE"
  if open_screen_once "$OPEN_URL"; then
    echo "Opened backend screen."
  else
    echo "Could not auto-open backend screen."
  fi
  echo "Aiba backend started."
  echo "API: $API_BASE"
  echo "UI:  $UI_BASE"
  exit 0
fi

echo "Aiba backend is still starting in the background."
echo "API: $API_BASE"
echo "UI:  $UI_BASE"
echo "Log: $LOG_FILE"
pause_before_exit
exit 0
