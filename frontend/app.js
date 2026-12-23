const $ = s => document.querySelector(s);
const esc = v => String(v ?? "—").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const gb = b => (b / 1073741824).toFixed(1) + " GB";
const time = t => new Date(t * 1000).toLocaleTimeString();
let procs = [], pid = null, busy = false, tab = "overview";

async function api(url, method = "GET", body) {
  const r = await fetch("/api/" + url, { method, headers: body && { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}
const table = (head, rows) => rows.length ? `<table><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</table>` : "<p>Nothing here yet.</p>";

function chart(canvas, data, keys) {
  const w = canvas.width = canvas.clientWidth, h = canvas.height = canvas.clientHeight, g = canvas.getContext("2d");
  if (!w || !data.length) return;
  g.fillStyle = g.strokeStyle = "#1d173055"; g.lineWidth = 1;
  for (let v = 0; v <= 100; v += 25) { const y = h - 8 - v / 100 * (h - 20); g.fillText(v + "%", 2, y); g.beginPath(); g.moveTo(32, y); g.lineTo(w, y); g.stroke(); }
  const start = data[0].ts, span = data.at(-1).ts - start || 1;
  keys.forEach((k, i) => {
    g.strokeStyle = ["#3a7bfd", "#d92f72", "#b56a00"][i]; g.lineWidth = 3; g.beginPath();
    data.forEach(d => d[k] != null && g.lineTo(32 + (d.ts - start) / span * (w - 36), h - 8 - d[k] / 100 * (h - 20)));
    g.stroke();
  });
}

function drawTable() {
  const q = $("#search").value.toLowerCase(), k = $("#sort").value;
  const rows = procs.filter(p => p.name.toLowerCase().includes(q)).sort((a, b) => b[k] - a[k]).slice(0, 150);
  $("#table").innerHTML = table(["PID", "Name", "CPU %", "Memory %", "Owner", "Status", "Action"],
    rows.map(p => [p.pid, esc(p.name), p.cpu, p.memory, esc(p.owner), esc(p.status), `<button data-pid="${p.pid}">Priority</button>`]));
}

async function refresh() {
  if (busy) return;
  busy = true;
  try {
    const [m, p, hist, alerts] = await Promise.all([api("metrics/current"), api("processes"), api("history?minutes=5"), api("alerts")]);
    procs = p.items;
    const card = (title, value, pct, note, color) => `<article class="win ${color}"><h2>${title}</h2><div><span class="big">${value}</span><div class="bar"><i style="width:${pct}%"></i></div><small>${note}</small></div></article>`;
    const b = m.battery, d = m.disk;
    $("#cards").innerHTML = card("CPU", m.cpu_percent + "%", m.cpu_percent, m.cores.length + " logical cores", "")
      + card("Memory", m.memory.percent + "%", m.memory.percent, `${gb(m.memory.used)} used / ${gb(m.memory.total)} · ${gb(m.memory.available)} free`, "lilac")
      + card("Disk", d ? d.percent + "%" : "N/A", d?.percent ?? 0, d ? `${gb(d.used)} of ${gb(d.total)}` : "Unavailable", "yellow")
      + card("Battery", b ? b.percent + "%" : "N/A", b?.percent ?? 0, b ? (b.plugged ? "⚡ Plugged in" : "On battery") : "Unavailable on this device", "orange");
    chart($("#live"), hist, ["cpu", "memory"]);
    const box = $("#cores");
    if (box.children.length !== m.cores.length) box.innerHTML = m.cores.map(() => '<div class="cube"></div>').join("");
    m.cores.forEach((c, i) => { box.children[i].style.height = 8 + c + "px"; box.children[i].title = `Core ${i}: ${c}%`; });
    $("#top").innerHTML = ["cpu", "memory"].map(k => table([k === "cpu" ? "Top CPU" : "Top memory", "%"], [...procs].sort((a, c) => c[k] - a[k]).slice(0, 4).map(x => [esc(x.name), x[k]]))).join("");
    $("#alerts").innerHTML = alerts.slice(0, 4).map(a => `<div class="alert"><b>⚠ ${esc(a.evidence)}</b><br>${esc(a.advice)}<br><small>${time(a.ts)}</small> <button data-dismiss="${a.id}">OK, dismiss</button></div>`).join("") || "<p>✨ All good. No alerts.</p>";
    if (!$("#processes").hidden) drawTable();
    $("#status").textContent = `Last sample ${time(m.timestamp)} · ${m.os} · Collector running`;
    $("#error").hidden = true;
  } catch { $("#error").hidden = false; $("#status").textContent = "Collector disconnected"; }
  busy = false;
}

async function reports() {
  const min = $("#range").value;
  $("#export").href = "/api/reports/export.csv?minutes=" + min;
  chart($("#past"), await api("history?minutes=" + min), ["cpu", "memory", "disk"]);
  $("#audit").innerHTML = table(["Time", "PID", "Result", "Details"], (await api("actions")).map(a => [time(a.ts), a.pid, a.result, esc(a.details)]));
}

document.addEventListener("click", async e => {
  const b = e.target.closest("button,.btn");
  if (!b) return;
  if (e.clientX) {
    const r = b.getBoundingClientRect(), dot = document.createElement("span");
    dot.className = "ripple"; dot.style.left = e.clientX - r.left + "px"; dot.style.top = e.clientY - r.top + "px";
    b.append(dot); setTimeout(() => dot.remove(), 500);
    for (let i = 0; i < 8; i++) {
      const s = document.createElement("span"), a = i * Math.PI / 4;
      s.className = "spark"; s.textContent = "✦";
      s.style.cssText = `left:${e.clientX}px;top:${e.clientY}px;--x:${Math.cos(a) * 45}px;--y:${Math.sin(a) * 45}px`;
      (b.closest("dialog") || document.body).append(s); setTimeout(() => s.remove(), 600);
    }
  }
  if (b.dataset.tab) {
    document.querySelectorAll("nav button").forEach(x => x.classList.toggle("on", x === b));
    document.querySelectorAll("section").forEach(s => s.hidden = s.id !== b.dataset.tab);
    tab = b.dataset.tab; loaders[tab]();
  }
  if (b.dataset.pid) {
    pid = +b.dataset.pid;
    const p = procs.find(x => x.pid === pid);
    $("#what").textContent = `${p?.name} (PID ${pid}) · CPU ${p?.cpu}% · Memory ${p?.memory}%`;
    $("#dialog").showModal();
  }
  if (b.id === "no") $("#dialog").close();
  if (b.id === "yes") {
    $("#dialog").close();
    const r = await api("actions/priority", "POST", { pid, level: $("#level").value, confirmed: true });
    alert((r.ok ? "✅ " : "❌ ") + r.details);
  }
  if (b.dataset.dismiss) { await api(`alerts/${b.dataset.dismiss}/dismiss`, "POST", {}); refresh(); }
  if (b.id === "clear" && confirm("Delete all stored history, alerts and audit records?")) { await api("history", "DELETE"); reports(); }
});
$("#search").oninput = $("#sort").onchange = drawTable;
$("#range").onchange = reports;
$("#rules").onsubmit = async e => {
  e.preventDefault();
  try { await api("settings", "PUT", Object.fromEntries(new FormData(e.target))); alert("Rules saved (until the server restarts)."); }
  catch { alert("Enter valid numbers in every field."); }
};
$("#trail").innerHTML = Array.from({ length: 22 }, (_, i) => `<i style="left:${i * 3.8}%;top:${20 + Math.sin(i / 3) * 18}px;animation-delay:${-i / 7}s"></i>`).join("");
api("settings").then(s => Object.entries(s).forEach(([k, v]) => $("#rules")[k].value = v));
$("#export").href = "/api/reports/export.csv?minutes=60";
const kv = rows => `<table>${rows.map(([k, v]) => `<tr><th>${k}</th><td>${esc(v ?? "Unavailable")}</td></tr>`).join("")}</table>`;
const donut = (pct, label) => `<div class="donut" style="--p:${pct * 3.6}deg"><b>${label}</b></div>`;
async function loadSystem() {
  const [s, st] = await Promise.all([api("system"), api("storage")]);
  const used = st.drives.reduce((a, d) => a + d.used, 0), tot = st.drives.reduce((a, d) => a + d.total, 0);
  const speed = s.base_mhz ? ` · ${(s.base_mhz / 1000).toFixed(2)} GHz` : "";
  const spec = (t, v, n, c) => `<article class="win ${c}"><h2>${t}</h2><div><b class="mid">${esc(v)}</b><small>${esc(n)}</small></div></article>`;
  $("#sysCards").innerHTML = spec("Processor", s.processor, `${s.cores_physical} cores · ${s.cores_logical} threads${speed}`, "")
    + spec("Installed RAM", gb(s.ram_total), "Physical memory", "lilac") + spec("Graphics card", s.graphics, "Detected adapter", "yellow")
    + spec("Storage", `${gb(used)} of ${gb(tot)} used`, `${st.drives.length} drive(s)`, "orange");
  const d = Math.floor(s.uptime / 86400), h = Math.floor(s.uptime % 86400 / 3600);
  $("#device").innerHTML = kv([["Device name", s.device_name], ["Model", s.model], ["Processor", s.processor], ["Installed RAM", gb(s.ram_total)],
    ["Graphics card", s.graphics], ["Storage", `${gb(used)} of ${gb(tot)} used`], ["System type", s.system_type], ["Uptime", `${d}d ${h}h`]]);
  $("#osinfo").innerHTML = kv([["Edition", s.os_name], ["Version", s.os_version], ["Installed on", s.installed_on], ["OS build", s.os_build]]);
}
async function loadStorage() {
  const st = await api("storage");
  $("#drives").innerHTML = st.drives.map(d => `<article class="win ${d.percent >= 90 ? "orange" : "yellow"}"><h2>Drive ${esc(d.mount)}</h2><div class="drive">${donut(d.percent, d.percent + "%")}<div><b>${gb(d.free)} free</b><br>${gb(d.used)} used of ${gb(d.total)}<br><small>${esc(d.fstype)}</small></div></div></article>`).join("") || "<p>No drives found.</p>";
  $("#swap").innerHTML = st.swap.total ? `${gb(st.swap.used)} of ${gb(st.swap.total)} used (${st.swap.percent}%)` : "No swap / page file configured.";
}
const KIND = { app: "🪟 App", background: "⚙ Background", system: "🔒 System" };
async function loadApps() {
  const r = await api("apps"), f = $("#kind").value, n = k => r.items.filter(g => g.kind === k).length;
  $("#appsum").innerHTML = `<b>${n("app")}</b> open apps · <b>${n("background")}</b> background · <b>${n("system")}</b> system`;
  $("#appnote").textContent = r.windows_detected ? "" : " Open-window detection is Windows-only; here everything non-system shows as background.";
  $("#applist").innerHTML = table(["Name", "Type", "Processes", "CPU %", "Memory (MB)"], r.items.filter(g => !f || g.kind === f).slice(0, 200).map(g => [esc(g.name), KIND[g.kind], g.count, g.cpu, g.mb]));
}
async function loadAssistant() {
  const r = await api("assistant");
  $("#score").style.setProperty("--p", r.score * 3.6 + "deg"); $("#score").innerHTML = `<b>${r.score}</b>`;
  $("#basis").innerHTML = `<b>Health score out of 100</b><br>${esc(r.basis)}`;
  $("#tips").innerHTML = r.tips.map(t => `<div class="tip ${t.level}"><h3><span class="tag">${t.level.toUpperCase()}</span>${esc(t.title)}</h3><p>${esc(t.why)}</p><ul>${t.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ul></div>`).join("");
}
const loaders = { overview: refresh, system: loadSystem, storage: loadStorage, apps: loadApps, assistant: loadAssistant, processes: drawTable, reports };
$("#kind").onchange = loadApps;
api("mode").then(r => { if (r.demo) { document.body.classList.add("demo"); $("#demo").hidden = false; } }).catch(() => {});
refresh();
setInterval(() => { refresh(); if (["storage", "apps", "assistant"].includes(tab)) loaders[tab](); }, 2000);
