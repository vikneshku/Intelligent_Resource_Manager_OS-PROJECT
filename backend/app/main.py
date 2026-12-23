import csv, io, threading, time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Query, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import os
from . import collectors, db, info, services

latest = {"metrics": None, "processes": []}
stop = threading.Event()

def sample():
    m, p = collectors.system(), collectors.processes(collectors.window_pids())
    latest.update(metrics=m, processes=p)
    db.save(m)
    services.analyze(m, p)

def loop():
    while not stop.wait(2):
        try:
            sample()
        except Exception as e:
            print("Sampling failed:", e)

@asynccontextmanager
async def lifespan(app):
    db.init()
    threading.Thread(target=info.system_info, daemon=True).start()
    stop.clear()
    sample()
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()

app = FastAPI(title="Intelligent Resource Manager", lifespan=lifespan)
DEMO = os.environ.get("IRM_DEMO") == "1"  # public read-only mode for hosting
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"] if DEMO else ["127.0.0.1", "localhost", "testserver"])

@app.middleware("http")
async def read_only(request, call_next):
    if DEMO and request.method not in ("GET", "HEAD"):
        return JSONResponse({"detail": "Demo mode is read-only."}, status_code=403)
    return await call_next(request)

@app.get("/api/mode")
def mode():
    return {"demo": DEMO}

class Priority(BaseModel):
    pid: int = Field(gt=0, lt=2**31)
    level: str
    confirmed: bool = False

class Settings(BaseModel):
    cpu: int = Field(ge=1, le=100)
    memory: int = Field(ge=1, le=100)
    disk: int = Field(ge=1, le=100)
    samples: int = Field(ge=1, le=30)

@app.get("/api/health")
def health():
    age = time.time() - latest["metrics"]["timestamp"]
    return {"status": "ok" if age < 10 else "stale"}

@app.get("/api/metrics/current")
def current():
    return latest["metrics"]

@app.get("/api/processes")
def processes():
    return {"items": latest["processes"]}

@app.get("/api/history")
def history(minutes: int = Query(60, ge=1, le=1440)):
    return db.run("SELECT * FROM samples WHERE ts >= ? ORDER BY ts", (time.time() - minutes * 60,))

@app.get("/api/alerts")
def alerts():
    return db.run("SELECT * FROM alerts WHERE acknowledged=0 ORDER BY ts DESC LIMIT 20")

@app.post("/api/alerts/{alert_id}/dismiss")
def dismiss(alert_id: int, body: dict):
    db.run("UPDATE alerts SET acknowledged=1 WHERE id=?", (alert_id,))
    return {"ok": True}

@app.get("/api/recommendations")
def recommendations():
    return list(services.active.values())

@app.get("/api/settings")
def get_settings():
    return services.settings

@app.put("/api/settings")
def put_settings(s: Settings):
    services.settings.update(s.model_dump())
    return services.settings

@app.post("/api/actions/priority")
def priority(a: Priority):
    return services.set_priority(a.pid, a.level, a.confirmed)

@app.get("/api/actions")
def actions():
    return db.run("SELECT * FROM audit ORDER BY ts DESC LIMIT 20")

@app.delete("/api/history")
def clear():
    for table in ("samples", "alerts", "audit"):
        db.run(f"DELETE FROM {table}")
    return {"ok": True}

@app.get("/api/reports/export.csv")
def export(minutes: int = Query(60, ge=1, le=1440)):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["timestamp_utc", "cpu_percent", "memory_percent", "memory_used_bytes", "disk_percent", "battery_percent"])
    for r in history(minutes):
        ts = datetime.fromtimestamp(r.pop("ts"), timezone.utc).isoformat()
        w.writerow([ts, *r.values()])
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=resource_report.csv"})

@app.get("/api/system")
def system():
    return info.system_info()

@app.get("/api/storage")
def storage():
    return info.storage()

@app.get("/api/apps")
def apps():
    return {"items": info.group(latest["processes"], latest["metrics"]["memory"]["total"]), "windows_detected": os.name == "nt"}

@app.get("/api/assistant")
def assistant():
    return info.assistant(latest["metrics"], latest["processes"], info.storage())

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "frontend", html=True))
