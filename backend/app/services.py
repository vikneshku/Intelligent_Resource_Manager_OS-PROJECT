import os, time
import psutil
from . import db

settings = {"cpu": 85, "memory": 90, "disk": 90, "samples": 3}
streak, active = {}, {}

def check(rule, high, evidence, advice):
    streak[rule] = streak.get(rule, 0) + 1 if high else 0
    if streak[rule] < settings["samples"]:
        active.pop(rule, None)
        return
    if rule not in active:
        db.run("INSERT INTO alerts(ts,rule,evidence,advice) VALUES(?,?,?,?)", (time.time(), rule, evidence, advice))
    active[rule] = {"rule": rule, "evidence": evidence, "advice": advice}

def analyze(m, procs):
    n = settings["samples"]
    for key, value, label, advice in (
        ("cpu", m["cpu_percent"], "CPU", "Check whether the top process is doing expected work. If appropriate, lower its priority."),
        ("memory", m["memory"]["percent"], "Memory", "Review the largest processes and save your work before closing unused apps."),
        ("disk", m["disk"] and m["disk"]["percent"], "Disk", "Review large files yourself. This tool never deletes anything.")):
        check(key, value is not None and value >= settings[key], f"{label} at {value}% (limit {settings[key]}%, {n} samples in a row)", advice)
    b = m["battery"]
    check("battery", bool(b and not b["plugged"] and b["percent"] <= 20), f"Battery at {b['percent'] if b else '?'}% and discharging",
          "Lower screen brightness, enable your OS power saver, or plug in.")
    busy = {f"process:{p['pid']}": p for p in procs if p["cpu"] >= 50}
    for rule in set(busy) | {r for r in streak if r.startswith("process:")}:
        p = busy.get(rule)
        check(rule, bool(p), p and f"{p['name']} (PID {p['pid']}) using {p['cpu']}% CPU", "Inspect this application. Lower its priority only if it can safely run slower.")
        if not p:
            streak.pop(rule, None)

def set_priority(pid, level, confirmed):
    """Lower the priority of a process owned by the current user. Every attempt is audited."""
    def done(result, details):
        db.run("INSERT INTO audit VALUES(?,?,?,?,?,?)", (time.time(), pid, level, int(confirmed), result, details))
        return {"ok": result == "success", "details": details}
    if not confirmed:
        return done("rejected", "Confirmation is required.")
    if level not in ("low", "lowest"):
        return done("rejected", "Level must be 'low' or 'lowest'.")
    try:
        p = psutil.Process(pid)
        if pid <= 4 or pid == os.getpid():
            return done("rejected", "Protected process.")
        if p.username() != psutil.Process().username():
            return done("rejected", "You can only change your own processes.")
        old = p.nice()
        if os.name == "nt":
            new = psutil.BELOW_NORMAL_PRIORITY_CLASS if level == "low" else psutil.IDLE_PRIORITY_CLASS
            if old == psutil.IDLE_PRIORITY_CLASS:
                return done("rejected", "Already at the lowest priority.")
        else:
            new = 10 if level == "low" else 19
            if new <= old:
                return done("rejected", f"Priority is already this low (nice {old}).")
        p.nice(new)
        return done("success", f"{p.name()}: priority {int(old)} -> {int(new)}")
    except (psutil.NoSuchProcess, ValueError):
        return done("failed", "Process does not exist.")
    except (psutil.AccessDenied, PermissionError):
        return done("failed", "Permission denied.")
