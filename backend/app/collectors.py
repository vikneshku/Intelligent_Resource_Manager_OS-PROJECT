import os, platform, time
import psutil

CORES = psutil.cpu_count() or 1
psutil.cpu_percent(percpu=True)  # prime the first reading

def system():
    cores = psutil.cpu_percent(percpu=True)
    mem = psutil.virtual_memory()
    try:
        d = psutil.disk_usage(os.path.abspath(os.sep))
        disk = {"total": d.total, "used": d.used, "percent": d.percent}
    except OSError:
        disk = None
    try:
        b = psutil.sensors_battery()
    except Exception:
        b = None
    return {"timestamp": time.time(), "os": f"{platform.system()} {platform.release()}",
            "cpu_percent": round(sum(cores) / len(cores), 1), "cores": cores,
            "memory": {"total": mem.total, "used": mem.total - mem.available, "available": mem.available, "percent": mem.percent},
            "disk": disk,
            "battery": None if b is None else {"percent": round(b.percent, 1), "plugged": b.power_plugged}}

def window_pids():
    """PIDs that own a visible, titled window (what the user sees as 'open apps'). Windows only."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u, dwm, pids = ctypes.windll.user32, ctypes.windll.dwmapi, set()

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(h, _):
            if u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) > 0 and not u.GetWindowLongW(h, -20) & 0x80:
                cloaked = ctypes.c_int(0)  # hidden UWP windows are "cloaked"
                dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)
                if not cloaked.value:
                    pid = wintypes.DWORD()
                    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                    pids.add(pid.value)
            return True
        u.EnumWindows(cb, 0)
        return pids
    except Exception:
        return None

def kind(pid, owner, wins):
    if wins and pid in wins:
        return "app"
    o = (owner or "").upper()
    if not o or o == "ROOT" or any(x in o for x in ("NT AUTHORITY", "WINDOW MANAGER", "FONT DRIVER")):
        return "system"
    return "background"

def processes(wins=None):
    rows = []
    for p in psutil.process_iter(["pid", "name", "username", "memory_percent", "status"]):
        try:
            if p.pid == 0:  # Windows idle process is not a real workload
                continue
            i = p.info
            rows.append({"pid": i["pid"], "name": i["name"] or "Unknown", "owner": i["username"],
                         "status": i["status"], "memory": round(i["memory_percent"] or 0, 1),
                         "cpu": round(p.cpu_percent() / CORES, 1), "kind": kind(i["pid"], i["username"], wins)})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return rows
