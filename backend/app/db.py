import sqlite3, time
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "history.db"

def run(sql, args=()):
    con = sqlite3.connect(PATH, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        with con:
            return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()

def init():
    run("CREATE TABLE IF NOT EXISTS samples(ts REAL, cpu REAL, memory REAL, memory_used INTEGER, disk REAL, battery REAL)")
    run("CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, ts REAL, rule TEXT, evidence TEXT, advice TEXT, acknowledged INTEGER DEFAULT 0)")
    run("CREATE TABLE IF NOT EXISTS audit(ts REAL, pid INTEGER, level TEXT, confirmed INTEGER, result TEXT, details TEXT)")

def save(m):
    b = m["battery"]
    run("INSERT INTO samples VALUES(?,?,?,?,?,?)", (time.time(), m["cpu_percent"], m["memory"]["percent"],
        m["memory"]["used"], m["disk"] and m["disk"]["percent"], b and b["percent"]))
    run("DELETE FROM samples WHERE ts < ?", (time.time() - 86400,))
