# Aiba AI VIRTUAL ASSISTANT

> Protected Source Code: view-only educational reference. No copying,
> modification, redistribution, reuploading, sublicensing, selling, or
> commercial use is permitted.

Aiba AI is a desktop/web assistant built with Python + Eel + JavaScript.
It supports conversational responses, Urdu/English language handling, automation commands, app opening, website opening, and productivity helpers.

## Quick Start

1. Create and activate a Python virtual environment.
2. Install dependencies used by `main.py`.
3. Run:

```bash
python3 main.py
```

The app opens at `http://localhost:5200` and API runs on `http://127.0.0.1:5201`.

## SQL / PostgreSQL Storage

Aiba now supports SQL-backed storage for app data (history, users, memory, settings, etc.).

- Default: local SQLite database at `data/aiba.db` (auto-enabled).
- PostgreSQL: set one of these env vars before running:
  - `AIBA_DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME`
  - or `DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME`
- If you use PostgreSQL, install driver:

```bash
pip install psycopg2-binary
```

- To disable SQL mode and use file-only JSON storage:
  - `AIBA_DISABLE_SQL=1`

## License

Aiba AI Virtual Assistant is protected source code owned by Muhammad Hafeez.
Users may only view, inspect, check, and study the code for personal,
non-commercial educational reference. Modification, copying, redistribution,
reuploading, sublicensing, selling, commercial use, removal of credits, or
claiming ownership is not permitted.

Forking is allowed only for personal viewing and educational reference. See
[LICENSE](LICENSE) for the full View Only and Check License.
