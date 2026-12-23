# Intelligent System Resource and Power Management Tool

- Alert rules reset when the server restarts. Process history is not stored.
- AI Assist is a local rule-based advisor (no cloud, no LLM). Open-app detection works on Windows; Linux lists non-system programs as background.
- Power features are read-only battery status and advice; power profiles are not changed.
- Data stays on your computer. Do not run as administrator/root.
- Fonts load from Google Fonts; offline, system fonts are used.


A retro-OS styled dashboard that monitors your computer's CPU, memory, disk, battery and running programs in real time, explains what it finds in plain language, and offers safe, user-approved suggestions.

🔗 **Live demo:** YOUR-LIVE-LINK
> The demo is read-only and shows the *hosting server's* data, not yours. Run it locally to see your own system. The free server may take about 50 seconds to wake up.

---

## ✨ Features

| Page | What it shows |
|---|---|
| **Overview** | Live CPU, RAM, disk and battery cards, CPU/RAM trend chart, 3D per-core CPU bars, top processes, alerts |
| **System** | Device name, model, processor, installed RAM, graphics card, OS edition, version and build, uptime |
| **Storage** | Every drive with used/free space donut charts, plus swap / page file usage |
| **Apps** | Open apps vs background programs vs system processes, grouped by program |
| **AI Assist** | A health score and tips based on your specs and live readings |
| **Processes** | Searchable, sortable process list and user-approved priority lowering |
| **History & Reports** | Historical charts, CSV export, alert rules, action audit log |

All values are read from the machine running the backend. Unsupported metrics (for example battery on a desktop) show as *Unavailable*, never as fake numbers.

## 🧱 Architecture

```
Browser dashboard (HTML / CSS / JS, canvas charts)
        │  HTTP / JSON
FastAPI backend ── analysis rules ── safe action service
        │
psutil + OS interfaces (registry, /proc)
        │
SQLite (24 hours of history, alerts, action audit)
```

## 🛠️ Tech stack

Python 3.11+, FastAPI, Uvicorn, psutil, SQLite, vanilla HTML/CSS/JavaScript, pytest.

## 📁 Project structure

```
├── backend/
│   ├── app/
│   │   ├── main.py         # API routes and background sampler
│   │   ├── collectors.py   # CPU, RAM, disk, battery, processes, open windows
│   │   ├── services.py     # alert rules and safe priority change
│   │   ├── info.py         # system info, storage, app grouping, AI Assist
│   │   └── db.py           # SQLite storage
│   ├── tests/test_api.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── run.py
└── README.md
```

## 🚀 Run locally

**Windows (PowerShell)**

```
py -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements.txt
.venv\Scripts\python run.py
```

**Ubuntu / macOS**

```
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python run.py
```

Open **http://127.0.0.1:8000**. Interactive API docs are at `/docs`. Stop with `Ctrl+C`.

## 🧪 Tests

```
cd backend
python -m pytest
```

## 🔌 API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend health check |
| GET | `/api/mode` | Whether read-only demo mode is on |
| GET | `/api/metrics/current` | Current CPU, memory, disk, battery |
| GET | `/api/processes` | Current process list |
| GET | `/api/apps` | Programs grouped by name and type |
| GET | `/api/system` | Device and OS information |
| GET | `/api/storage` | Drives and swap usage |
| GET | `/api/assistant` | Health score and tips |
| GET | `/api/history?minutes=60` | Historical metrics |
| DELETE | `/api/history` | Delete stored history |
| GET | `/api/alerts` | Active alerts |
| POST | `/api/alerts/{id}/dismiss` | Dismiss an alert |
| GET | `/api/recommendations` | Current recommendations |
| GET / PUT | `/api/settings` | Read or change alert thresholds |
| POST | `/api/actions/priority` | Request a confirmed priority change |
| GET | `/api/actions` | Action audit log |
| GET | `/api/reports/export.csv` | Export history as CSV |

## 🔒 Safety and privacy

- Monitoring is read-only. Nothing is ever killed or deleted automatically.
- The only action is lowering the priority of **your own** processes, and only after explicit confirmation.
- Every attempt, including rejected ones, is saved in the audit log.
- Command lines and environment variables are never collected.
- Data stays on your computer. The server listens only on `127.0.0.1` unless demo mode is on.
- Do not run the app as administrator or root.

## 🧪 Demo mode (for hosting)

Set the environment variable `IRM_DEMO=1` to make the API read-only: actions, deleting history and changing rules are refused with HTTP 403, and a banner explains that the data belongs to the host server.

## ⚠️ Limitations

- Open-app detection works on Windows only. On Linux, non-system programs are listed as background.
- AI Assist is a local rule-based advisor, not a cloud AI model. Nothing is sent online.
- Alert thresholds reset when the server restarts, and history is kept for 24 hours.
- Power features are battery status and advice only. Power profiles are not changed.
- Per-process memory is resident (RSS) memory and may overlap between related processes.
- The tool does not guarantee faster performance. Suggestions are advice, not fixes.

## 🎓 OS concepts demonstrated

Process management, CPU utilization and scheduling priority (nice values), memory and virtual memory, file-system usage, power information, and permissions with user-approved actions.

---

Built as an Operating Systems academic project.
