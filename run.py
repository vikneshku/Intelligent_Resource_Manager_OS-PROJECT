"""Start the app: python run.py"""
import sys, threading, webbrowser
from pathlib import Path
import uvicorn

sys.path.insert(0, str(Path(__file__).parent / "backend"))
threading.Timer(2, webbrowser.open, ["http://127.0.0.1:8000"]).start()
uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
