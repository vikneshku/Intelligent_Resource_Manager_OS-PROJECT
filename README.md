# Intelligent System Resource and Power Management Tool

## Run in VS Code (Python 3.11+)
Unzip, open the folder, open a terminal:

Windows (PowerShell):

    py -m venv .venv
    .venv\Scripts\python -m pip install -r backend/requirements.txt
    .venv\Scripts\python run.py

Ubuntu / macOS:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r backend/requirements.txt
    .venv/bin/python run.py

Open http://127.0.0.1:8000 (API docs at /docs).
Tests: `cd backend` then `../.venv/bin/python -m pytest` (Windows: `..\.venv\Scripts\python -m pytest`).

## Architecture
Browser dashboard -> HTTP/JSON -> FastAPI (app/main.py) -> analysis and safe actions (services.py)
-> psutil (collectors.py) -> SQLite (db.py, keeps 24 hours).

## Notes and limits
- Changes from the guide: plain HTML/CSS/JS with canvas charts instead of React + Recharts; sqlite3 instead of SQLAlchemy.
- Alert rules reset when the server restarts. Process history is not stored.
- AI Assist is a local rule-based advisor (no cloud, no LLM). Open-app detection works on Windows; Linux lists non-system programs as background.
- Power features are read-only battery status and advice; power profiles are not changed.
- Data stays on your computer. Do not run as administrator/root.
- Fonts load from Google Fonts; offline, system fonts are used.
