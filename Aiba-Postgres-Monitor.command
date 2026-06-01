#!/bin/zsh
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$SCRIPT_DIR"
ENV_FILE="$APP_DIR/.env"
LOG_FILE="$APP_DIR/data/logs/aiba-launcher.log"

cd "$APP_DIR" || exit 1
mkdir -p "$APP_DIR/data/logs"
touch "$LOG_FILE"

if [ -f "$ENV_FILE" ]; then
  set -a
  . "$ENV_FILE"
  set +a
fi

# Local PostgreSQL DSN fallback for monitor mode (override in .env).
if [[ -z "${AIBA_DATABASE_URL:-}" ]]; then
  AIBA_DATABASE_URL="postgresql://aiba_user:${AIBA_POSTGRES_PASSWORD:-change_me}@localhost:5432/aiba_db"
fi

if [[ -z "$AIBA_DATABASE_URL" ]]; then
  echo "AIBA_DATABASE_URL is not set in $ENV_FILE"
  echo "Press Ctrl+C to close."
  while true; do sleep 3600; done
fi

if [[ "$AIBA_DATABASE_URL" != postgres://* && "$AIBA_DATABASE_URL" != postgresql://* ]]; then
  echo "AIBA_DATABASE_URL is not PostgreSQL."
  echo "Current value is not displayed."
  echo
  echo "Press Ctrl+C to close."
  while true; do sleep 3600; done
fi

PSQL_BIN="$(command -v psql)"
if [ -z "$PSQL_BIN" ]; then
  if [ -x "$APP_DIR/data/Postgres.app/Contents/Versions/latest/bin/psql" ]; then
    PSQL_BIN="$APP_DIR/data/Postgres.app/Contents/Versions/latest/bin/psql"
  elif [ -x "/Library/PostgreSQL/18/bin/psql" ]; then
    PSQL_BIN="/Library/PostgreSQL/18/bin/psql"
  elif [ -x "/Applications/Postgres.app/Contents/Versions/latest/bin/psql" ]; then
    PSQL_BIN="/Applications/Postgres.app/Contents/Versions/latest/bin/psql"
  fi
fi

if [ -z "$PSQL_BIN" ]; then
  echo "psql command was not found."
  echo "Install PostgreSQL client tools and try again."
  echo "Press Ctrl+C to close."
  while true; do sleep 3600; done
fi

echo "Starting Aiba PostgreSQL live monitor..."
echo "Using psql: $PSQL_BIN"
echo
sleep 1
export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-2}"
printf '\033]0;Aiba PostgreSQL Monitor\007'

postgres_ready() {
  "$PSQL_BIN" "$AIBA_DATABASE_URL" -v ON_ERROR_STOP=1 -Atqc "SELECT 1;" >/dev/null 2>&1
}

format_live_qa_lines() {
  awk '
    /\[Storage:[^]]+\][[:space:]]+USER[[:space:]]+\|/ {
      sub(/^.*\][[:space:]]+USER[[:space:]]+\|[[:space:]]*/, "", $0)
      print "User asked:      " $0
      next
    }
    /\[Storage:[^]]+\][[:space:]]+ASSISTANT[[:space:]]+\|/ {
      sub(/^.*\][[:space:]]+ASSISTANT[[:space:]]+\|[[:space:]]*/, "", $0)
      print "Aiba responded: " $0
      next
    }
  '
}

print_live_qa_from_logs() {
  local engine_filter="$1"
  local pattern='\[Storage:[^]]+\][[:space:]]+(USER|ASSISTANT)[[:space:]]+\|'
  local lines=""
  if [ -n "$engine_filter" ]; then
    pattern="\\[Storage:${engine_filter}\\][[:space:]]+(USER|ASSISTANT)[[:space:]]+\\|"
  fi
  if command -v rg >/dev/null 2>&1; then
    lines="$(tail -n 180 "$LOG_FILE" | rg -n "$pattern" | tail -n 18 || true)"
  else
    lines="$(tail -n 180 "$LOG_FILE" | grep -En "$pattern" | tail -n 18 || true)"
  fi

  if [ -n "$lines" ]; then
    printf '%s\n' "$lines" | format_live_qa_lines
  else
    echo "No question/response logged yet. Ask Aiba something in the main screen."
  fi
}

while true; do
  clear
  echo "Aiba PostgreSQL Monitor"
  date
  echo
  if ! postgres_ready; then
    echo "PostgreSQL status: OFFLINE / NOT REACHABLE"
    echo "Database: local Aiba PostgreSQL on localhost:5432"
    echo "Action: Start PostgreSQL on localhost:5432, then this terminal will auto-refresh."
    echo
    echo "Live user questions and Aiba responses (from launcher log):"
    print_live_qa_from_logs ""
    echo
    echo "Refreshing every 2 seconds. Press Ctrl+C to stop."
    sleep 2
    continue
  fi

  echo "PostgreSQL status: ONLINE"
  echo
  echo "Storage summary:"
  "$PSQL_BIN" "$AIBA_DATABASE_URL" -v ON_ERROR_STOP=1 -c \
    "SELECT COUNT(*) AS total_keys, MAX(updated_at) AS latest_update FROM aiba_storage;"
  echo
  echo "Recently updated storage keys:"
  "$PSQL_BIN" "$AIBA_DATABASE_URL" -v ON_ERROR_STOP=1 -c \
    "SELECT storage_key, updated_at FROM aiba_storage ORDER BY updated_at DESC LIMIT 12;"
  echo
  echo "Latest chat turns (raw history.json roles):"
  "$PSQL_BIN" "$AIBA_DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
WITH history_doc AS (
  SELECT storage_value::jsonb AS doc
  FROM aiba_storage
  WHERE storage_key = 'history.json'
),
entries AS (
  SELECT value AS item, ordinality AS ord
  FROM history_doc, jsonb_array_elements(doc) WITH ORDINALITY
)
SELECT
  COALESCE(item->>'timestamp', '') AS ts,
  COALESCE(item->>'role', '') AS role,
  LEFT(REGEXP_REPLACE(COALESCE(item->>'text', ''), E'[\n\r\t]+', ' ', 'g'), 180) AS text
FROM entries
ORDER BY ord DESC
LIMIT 14;
SQL
  echo
  echo "Latest user asked -> Aiba responded pairs (from PostgreSQL history.json):"
  "$PSQL_BIN" "$AIBA_DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
WITH history_doc AS (
  SELECT storage_value::jsonb AS doc
  FROM aiba_storage
  WHERE storage_key = 'history.json'
),
entries AS (
  SELECT value AS item, ordinality AS ord
  FROM history_doc, jsonb_array_elements(doc) WITH ORDINALITY
),
norm AS (
  SELECT
    ord,
    LOWER(COALESCE(item->>'role', '')) AS role,
    COALESCE(item->>'timestamp', '') AS ts,
    LEFT(REGEXP_REPLACE(COALESCE(item->>'text', ''), E'[\n\r\t]+', ' ', 'g'), 180) AS text
  FROM entries
),
pairs AS (
  SELECT
    ((ord - 1) / 2)::int AS pair_id,
    MAX(ts) FILTER (WHERE role = 'user') AS user_ts,
    MAX(text) FILTER (WHERE role = 'user') AS user_text,
    MAX(ts) FILTER (WHERE role = 'assistant') AS ai_ts,
    MAX(text) FILTER (WHERE role = 'assistant') AS ai_text,
    MAX(ord) AS max_ord
  FROM norm
  GROUP BY ((ord - 1) / 2)::int
)
SELECT
  max_ord AS row_no,
  COALESCE(user_ts, '') AS user_time,
  COALESCE(user_text, '') AS user_text,
  COALESCE(ai_ts, '') AS aiba_time,
  COALESCE(ai_text, '') AS aiba_text
FROM pairs
ORDER BY max_ord DESC
LIMIT 8;
SQL
  echo
  echo "Live user questions and Aiba responses (from launcher log):"
  print_live_qa_from_logs "POSTGRES"
  echo
  echo "Refreshing every 2 seconds. Press Ctrl+C to stop."
  sleep 2
done
