import os
from fastapi.testclient import TestClient
from app import db
from app.main import app

def test_api(tmp_path):
    db.PATH = tmp_path / "test.db"
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "ok"
        assert "cpu_percent" in c.get("/api/metrics/current").json()
        assert c.get("/api/processes").json()["items"]
        assert "timestamp_utc" in c.get("/api/reports/export.csv").text
        post = lambda **b: c.post("/api/actions/priority", json=b).json()
        assert not post(pid=os.getpid(), level="low", confirmed=False)["ok"]
        assert not post(pid=99999999, level="low", confirmed=True)["ok"]
        assert len(c.get("/api/actions").json()) == 2
        assert c.get("/api/system").json()["cores_logical"]
        assert "drives" in c.get("/api/storage").json()
        assert c.get("/api/apps").json()["items"]
        assert 0 <= c.get("/api/assistant").json()["score"] <= 100
        assert c.get("/").status_code == 200
