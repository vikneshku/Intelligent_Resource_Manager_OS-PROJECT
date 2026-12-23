"""Static system facts, storage, app grouping and the local 'AI Assist' advisor."""
import datetime, os, platform, re, subprocess, time
import psutil

_static = {}

def _reg(path, name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None

def _run(cmd):  # fixed commands only, never built from user input
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=8,
                              creationflags=0x08000000 if os.name == "nt" else 0).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""

def _read(path):
    try:
        return open(path).read().strip()
    except OSError:
        return None

def _load():
    cv = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    freq = psutil.cpu_freq()
    s = {"device_name": platform.node(), "cores_physical": psutil.cpu_count(logical=False), "cores_logical": psutil.cpu_count(),
         "base_mhz": freq and (freq.max or freq.current), "ram_total": psutil.virtual_memory().total,
         "system_type": f"{platform.architecture()[0]} operating system, {platform.machine()} processor"}
    if os.name == "nt":
        bios = r"HARDWARE\DESCRIPTION\System\BIOS"
        s["processor"] = _reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
        s["model"] = " ".join(filter(None, [_reg(bios, "SystemManufacturer"), _reg(bios, "SystemProductName")]))
        build, name = _reg(cv, "CurrentBuild") or "", _reg(cv, "ProductName") or "Windows"
        if build.isdigit() and int(build) >= 22000:
            name = name.replace("Windows 10", "Windows 11")  # registry still says "10" on Windows 11
        s.update(os_name=name, os_version=_reg(cv, "DisplayVersion") or _reg(cv, "ReleaseId"), os_build=f"{build}.{_reg(cv, 'UBR')}")
        inst = _reg(cv, "InstallDate")
        s["installed_on"] = inst and datetime.date.fromtimestamp(inst).strftime("%d %b %Y")
        gpu = _run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"])
        s["graphics"] = ", ".join(gpu.split("\n")) if gpu else None
    else:
        cpu = _read("/proc/cpuinfo") or ""
        m = re.search(r"model name\s*:\s*(.+)", cpu)
        s["processor"] = m and m.group(1)
        s["model"] = " ".join(filter(None, [_read("/sys/class/dmi/id/sys_vendor"), _read("/sys/class/dmi/id/product_name")]))
        try:
            rel = platform.freedesktop_os_release()
        except OSError:
            rel = {}
        s.update(os_name=rel.get("PRETTY_NAME", platform.system()), os_version=platform.release(), os_build=platform.version(), installed_on=None)
        gpus = [l.split(": ", 1)[-1] for l in _run(["lspci"]).split("\n") if re.search(r"VGA|3D|Display", l)]
        s["graphics"] = ", ".join(gpus) or None
    s["processor"] = s["processor"] or platform.processor() or None
    return s

def system_info():
    if not _static:
        _static.update(_load())
    return {**_static, "uptime": time.time() - psutil.boot_time()}

def storage():
    drives = []
    for p in psutil.disk_partitions(all=False):
        if "cdrom" in p.opts or not p.fstype or p.fstype == "squashfs" or p.mountpoint.startswith("/snap"):
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        drives.append({"mount": p.mountpoint, "fstype": p.fstype, "total": u.total, "used": u.used, "free": u.free, "percent": u.percent})
    sw = psutil.swap_memory()
    return {"drives": drives, "swap": {"total": sw.total, "used": sw.used, "percent": sw.percent}}

def group(procs, mem_total):
    g = {}
    for p in procs:
        e = g.setdefault(p["name"].lower().removesuffix(".exe"), {"name": p["name"], "count": 0, "cpu": 0, "memory": 0, "kind": p["kind"]})
        e["count"] += 1; e["cpu"] += p["cpu"]; e["memory"] += p["memory"]
        if p["kind"] == "app":
            e["kind"] = "app"
    for e in g.values():
        e["cpu"], e["memory"] = round(e["cpu"], 1), round(e["memory"], 1)
        e["mb"] = round(e["memory"] * mem_total / 100 / 1048576)
    return sorted(g.values(), key=lambda e: -e["memory"])

def assistant(m, procs, store):
    """Local rule-based advisor: tips are built from THIS computer's specs and live readings. Nothing leaves the PC."""
    s, win, tips = system_info(), os.name == "nt", []
    tip = lambda level, title, why, steps: tips.append({"level": level, "title": title, "why": why, "steps": steps})
    groups = group(procs, m["memory"]["total"])
    users = [g for g in groups if g["kind"] != "system"]
    ram, mem = m["memory"]["total"] / 2**30, m["memory"]["percent"]
    if mem >= 70:
        top = ", ".join(f"{g['name']} ({g['mb']} MB)" for g in users[:3])
        tip("high" if mem >= 85 else "medium", "Free up memory", f"RAM is {mem}% used on your {ram:.0f} GB system. Biggest users: {top}.",
            ["Save your work, then close apps you are not using.", "In your browser, close unused tabs and turn on sleeping/memory-saver tabs.", "Restart the biggest app if it has been open for days."])
    if m["cpu_percent"] >= 70:
        top = sorted(users, key=lambda g: -g["cpu"])[0]
        tip("high", "CPU is busy", f"CPU is at {m['cpu_percent']}%. The top consumer is {top['name']} ({top['cpu']}%).",
            ["Check that this workload is expected (updates, scans, video).", "Use the Processes tab to lower its priority if it can run slower.", "Never end a process with unsaved work."])
    for d in store["drives"]:
        free_pct = 100 - d["percent"]
        if free_pct < 15 or d["free"] < 20 * 2**30:
            steps = (["Settings > System > Storage > Cleanup recommendations / Storage Sense.", "Uninstall programs you no longer use.", "Move large photos and videos to cloud or external storage."] if win
                     else ["Find big folders: du -h --max-depth=1 ~ | sort -h", "Clear package cache: sudo apt clean", "Move large files to external storage."])
            tip("high" if free_pct < 10 else "medium", f"Drive {d['mount']} is running low on space", f"Only {d['free'] / 2**30:.1f} GB free ({free_pct:.0f}%). Low free space slows updates and virtual memory.", steps + ["Review before deleting. This tool never deletes files."])
    if s["uptime"] >= 7 * 86400:
        tip("medium", "Restart your computer", f"It has been on for {int(s['uptime'] // 86400)} days.", ["Restart (not just shut down) to apply updates and clear leaked memory."])
    b = m["battery"]
    if b and not b["plugged"]:
        tip("high" if b["percent"] <= 30 else "low", "Save battery", f"Running on battery at {b['percent']}%.",
            ["Settings > System > Power & battery > Power mode > Best power efficiency." if win else "Enable the power-saver profile in your system settings.", "Lower screen brightness and close heavy apps.", "Plug in when below 20%."])
    bg = [g for g in groups if g["kind"] == "background"]
    if len(bg) >= 40:
        tip("medium", "Too many background apps", f"{len(bg)} different background programs are running.", ["Task Manager > Startup apps: disable what you don't need at sign-in." if win else "Open 'Startup Applications' and disable extras.", "Uninstall tools you no longer use."])
    for g in users:
        if g["count"] >= 15:
            tip("low", f"{g['name']} has {g['count']} processes", f"Together they use about {g['mb']} MB.", ["Close unused windows or tabs and disable unneeded extensions."])
            break
    if s["processor"] and re.search(r"\d{4,5}U\b", s["processor"]):
        tip("low", "Your processor is a low-power 'U' chip", f"{s['processor']} is built for efficiency, so long heavy loads may slow down as it heats up.", ["Keep vents clear and use a hard flat surface.", "Avoid running several heavy apps at once.", "Use Balanced mode for everyday work."])
    if ram <= 8:
        tip("low", "Limited RAM", f"Your computer has {ram:.0f} GB of RAM.", ["Keep fewer apps and tabs open, or consider a RAM upgrade if your model allows it."])
    if store["swap"]["total"] and store["swap"]["percent"] >= 80:
        tip("medium", "Virtual memory is nearly full", f"Swap/page file is {store['swap']['percent']}% used.", ["Close memory-heavy apps and make sure your system drive has free space."])
    if not tips:
        tip("good", "Your system looks healthy", "No problems found in memory, CPU, storage or power.", ["Keep Windows and drivers updated and restart weekly."])
    score = max(0, 100 - sum({"high": 25, "medium": 10, "low": 3}.get(t["level"], 0) for t in tips))
    return {"score": score, "tips": tips, "basis": "Calculated locally from your live readings. Nothing is sent online."}
