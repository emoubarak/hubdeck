/* Overview: everything you run, read in the order of the questions you open it for.
   1. Does anything need me?   → the sky (one sentence) and "Needs you" (what, why, and a button that says what it opens)
   2. What is running now?     → "Working now": per machine, a moving wire to the place each Claude session works on;
                                 running browser-agent missions and routines; idle sessions folded in one line
   3. Is everything healthy?   → "Places": one tile per place, the ring means health and nothing else
   4. What is coming?          → "This week"
   5. Do the resources hold?    → "Machines" (how busy), "AI usage" and "Money"
   Folded at the bottom: backups, tickets waiting for your decision, archived projects. Every mark has its meaning written
   next to it; a click on a place, a session or a routine opens its detail. Live data: state.json (state.py), polled
   every 10 s while the page is visible. A section whose source is off stays hidden. */

import {verdict} from "./verdict.js";

const POLL = 10000;
const link = (k) => S.ui.links[k] || "#";
const has = (k) => S.ui.sources.includes(k);
const todayKey = () => new Date().toLocaleDateString("en-CA");
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const put = (el, html) => { if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; } };   // no reload of the icons on every poll
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const ago = (s) => s < 90 ? `${s}s` : s < 5400 ? `${Math.round(s / 60)} min` : s < 172800 ? `${Math.round(s / 3600)} h` : `${Math.round(s / 86400)} days`;
const since = (t) => t ? ago(Math.max(0, Math.round(Date.now() / 1000 - t))) + " ago" : "never";
const at = (t) => t ? new Date(t * 1000).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
const month = (ym, f = "short") => new Date(ym + "-15").toLocaleDateString("en-GB", { month: f });
const shortDate = (iso) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
let currency = "$";
const eur = (n) => Math.round(n).toLocaleString("en-GB") + " " + esc(currency);
const gb = (b) => (b / 2 ** 30).toFixed(b > 10 * 2 ** 30 ? 0 : 1);
const pct = (a, b) => Math.round(a / b * 100);
const tone = (p) => p > 90 ? "bad" : p > 75 ? "warn" : "";
const cpuOf = (m) => m.cpu ?? (m.load != null && m.cores ? Math.min(100, pct(m.load, m.cores)) : null);   // busy % of the cores (the load average can pass 100 %)
let S = null, open = null;   // open: what the detail dialog shows, re-rendered on each poll

/* ---------- icons (24×24 strokes, as in Local inference) ---------- */
const I = {
  laptop: '<rect x="5" y="5" width="14" height="10" rx="1.5"/><path d="M3 19h18"/>', server: '<rect x="4" y="4" width="16" height="7" rx="1.5"/><rect x="4" y="13" width="16" height="7" rx="1.5"/><path d="M8 7.5h.1M8 16.5h.1"/>',
  phone: '<rect x="7" y="3" width="10" height="18" rx="2.5"/><path d="M11 18h2"/>', bot: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4M9 13h.1M15 13h.1M9.5 16.5h5"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>', globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z"/>',
  check: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>', warn: '<path d="M12 4l9 16H3zM12 10v4M12 17v.2"/>',
  ask: '<circle cx="12" cy="12" r="8.5"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5M12 16.5v.2"/>', pause: '<circle cx="12" cy="12" r="8.5"/><path d="M10 9v6M14 9v6"/>',
  fire: '<path d="M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2-4.5.3 1.6 1 2.5 2 3 0-3 0-5.5 1-8.5z"/>', shield: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  moon: '<path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/>', arrow: '<path d="M9 6l6 6-6 6"/>', out: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
};
const svg = (k, c = "") => `<svg class="${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[k]}</svg>`;
const machineIcon = (id) => S.ui.machine_icons[id] || (id === S.ui.main_machine ? "server" : "laptop");
const machineName = (id) => S.machines.find((m) => m.id === id)?.name || id;
const place = (id) => S.places.find((p) => p.id === id);
const placeName = (id) => place(id)?.name || id;
const routineName = (r) => r.title || r.name;   // r.when: the Routines app's words ("every Monday at 06:00"), or a raw systemd calendar, never shown
const placeIcon = (p) => p && !p.icon ? `<img class="ti" src="../icons/${esc(p.id)}.png" alt="">` : `<span class="emo ti" aria-hidden="true">${esc(p?.icon || "🏠")}</span>`;
const tile = (inner, st, size = "") => `<span class="tile ${st} ${size}">${inner}<i class="tile-ring"></i></span>`;
const cells = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");

/* ---------- 1. needs you ---------- */
function needList(d) {
  const rows = [];
  for (const s of d.sessions.filter((s) => s.state === "asks" || s.state === "blocked")) rows.push({ act: "session:" + s.id, verb: "Details", ic: s.state === "asks" ? "ask" : "pause", tone: "call", p: s.place,
    what: s.title_en, why: `${s.state === "asks" ? "Asks you" : "Waits for a permission"} · ${machineName(s.machine)}` });
  for (const p of d.places) for (const x of p.down) rows.push({ act: "place:" + p.id, verb: "Details", ic: "fire", tone: "down", p: p.id, what: x, why: "Down" });
  for (const r of d.routines.filter((r) => r.failed)) rows.push({ act: "routine:" + r.name, verb: "Details", ic: "warn", tone: "down", p: r.place, what: routineName(r), why: `Failed ${since(r.last)}` });
  for (const c of d.ci.filter((c) => ["failure", "timed_out", "startup_failure"].includes(c.conclusion))) rows.push({ href: c.url, verb: "Open", ic: "warn", tone: "down", p: c.place, what: c.repo.split("/")[1], why: "CI failed" });
  for (const t of d.agents?.waiting || []) rows.push({ href: t.url || link("agents"), verb: "Open", ic: "ask", tone: "call", p: "browser-agents", what: t.goal_en || t.goal, why: "Waits for you" });
  for (const t of d.agents?.failed_24h || []) rows.push({ href: link("agents"), verb: "Open", ic: "warn", tone: "down", p: "browser-agents", what: t.goal_en || t.goal, why: "Mission failed" });
  for (const b of (d.backups?.jobs || []).filter((b) => !b.ok)) rows.push({ act: "routine:" + b.name, verb: "Details", ic: "shield", tone: "down", p: "harness", what: b.label, why: "Backup failed" });
  for (const t of d.my_day?.tickets || []) rows.push({ href: t.url, verb: "Open", ic: t.due ? "clock" : "check", tone: t.due && t.due < todayKey() ? "down" : "call", p: t.place, what: t.title_en || t.title,
    why: [t.due && (t.due < todayKey() ? `Overdue since ${shortDate(t.due + "T12:00")}` : "Due today"), t.review && "To review", `${t.repo.split("/")[1]} #${t.n}`].filter(Boolean).join(" · ") });
  for (const x of d.my_day?.prs || []) rows.push({ href: x.url, verb: "Open", ic: "warn", tone: "down", p: x.place, what: x.title_en || x.title, why: `PR with failing CI · ${x.repo.split("/")[1]} #${x.n}` });
  for (const x of d.drafts || []) rows.push({ href: link("routines") + "#to-review", verb: "Open", ic: "check", tone: "call", p: "harness", what: `${plural(x.count, "draft")} to approve`, why: x.name });
  for (const e of d.agenda.filter((e) => e.due)) rows.push({ href: link("calendar"), verb: "Open", ic: "clock", tone: "call", p: "dashboard", what: e.title_en || e.title,
    why: `Due today${e.allDay ? "" : " · " + e.start.slice(11, 16)}` });
  for (const s of (d.backups?.snapshots || []).filter((s) => !s.ok)) rows.push({ href: link("routines"), verb: "Open", ic: "shield", tone: "down", p: "harness", what: s.repo, why: "Backup too old" });
  return rows;
}
function needRow(r) {
  const inner = `${tile(placeIcon(place(r.p)), "plain", "mini")}<span class="nt"><b>${esc(r.what)}</b><span class="ns ${r.tone}">${svg(r.ic)}${esc(r.why)}</span></span><span class="go">${esc(r.verb)}${svg(r.href ? "out" : "arrow")}</span>`;
  return `<li>${r.href ? `<a class="nr" href="${esc(r.href)}" target="_blank" rel="noopener">${inner}</a>` : `<button type="button" class="nr" data-act="${esc(r.act)}">${inner}</button>`}</li>`;
}
function sky(d, needs) {
  const v = verdict({needs: needs.length, down: d.places.filter((p) => p.status === "down").length, unread: d.unread || [], reading: d.reading || [], sources: d.ui.sources.filter((k) => k !== "machines" && k !== "translate").length});
  $("#sky").className = "sky " + v.weather;
  $("#say").textContent = v.say;
  const k = todayKey();
  const t = d.agenda.filter((e) => e.start.slice(0, 10) === k && !e.due).map((e) => e.title_en || e.title);   // the due ones are rows below
  const age = Math.round(Date.now() / 1000 - (d.at || 0));
  $("#sub").textContent = age > 420 ?   // kept warm every 5 min: older means the recompute fails
    `State from ${age < 3600 ? Math.round(age / 60) + " min" : Math.round(age / 3600) + " h"} ago: the hub cannot read it again (see its log)`
    : v.sub || (t.length ? "Today: " + t.join(" · ") : "");
  $("#needs").hidden = !needs.length;
  put($("#needs"), `<h2>Needs you</h2><ul class="nlist">${needs.map(needRow).join("")}</ul>`);
}

/* ---------- 2. working now ---------- */
function now(d) {
  const groups = [];
  for (const m of d.machines) {
    const ss = d.sessions.filter((s) => s.machine === m.id && s.state === "working");
    if (ss.length) groups.push({ ic: machineIcon(m.id), name: m.name, kind: "Agent sessions", rows: ss.map((s) => ({ act: "session:" + s.id, t: tile(placeIcon(place(s.place)), "working"), what: s.title_en, where: "on " + placeName(s.place) })) });
  }
  const missions = d.agents?.running || [];
  if (missions.length) groups.push({ ic: "bot", name: "Browser agents", kind: "missions", rows: missions.map((t) => ({ href: t.url || link("agents"), t: tile(svg("globe", "ti"), "working"), what: t.goal_en || t.goal, where: [t.profile, ...(t.sites || [])].join(" · ") })) });
  const runs = d.routines.filter((r) => r.running);
  if (runs.length) groups.push({ ic: "clock", name: "Routines", kind: "scheduled jobs", rows: runs.map((r) => ({ act: "routine:" + r.name, t: tile(placeIcon(place(r.place)), "working"), what: routineName(r), where: "for " + placeName(r.place) })) });
  const row = (r) => {
    const inner = `<span class="wire"></span>${r.t}<span class="lab"><b>${esc(r.what)}</b></span>`;
    return r.href ? `<a class="fl" title="${esc(r.where)}" href="${esc(r.href)}" target="_blank" rel="noopener">${inner}</a>` : `<button type="button" class="fl" title="${esc(r.where)}" data-act="${esc(r.act)}">${inner}</button>`;
  };
  const idle = d.sessions.filter((s) => s.state === "idle");
  const fold = document.querySelector("#now .idle"), was = fold?.open;
  put($("#now"), `<h2>Working now</h2>${groups.length ? `<div class="groups">${groups.map((g) => `<div class="grp"><span class="src"><span class="bub">${svg(g.ic)}</span><b title="${esc(g.kind)}">${esc(g.name)}</b></span><div class="rows">${g.rows.map(row).join("")}</div></div>`).join("")}</div>`
    : `<p class="free">${svg("moon")}Nothing is running right now</p>`}
    ${idle.length ? `<details class="idle"><summary>${idle.length} idle</summary><ul>${idle.map((s) => `<li><button type="button" class="lnk" data-act="session:${esc(s.id)}">${esc(s.title_en)}</button><span class="k">${esc(placeName(s.place))} · ${esc(machineName(s.machine))} · ${ago(s.idle_s)} ago</span></li>`).join("")}</ul></details>` : ""}`);
  const f2 = document.querySelector("#now .idle");
  if (f2 && was) f2.open = true;
}

/* ---------- 3. places: the ring is health ---------- */
function health(p) {
  if (p.status === "down") return ["down", "Down"];
  const missions = p.id === "browser-agents" ? (S.agents?.failed_24h || []).length : 0;   // the place agrees with Needs you
  const bad = [p.routines_failed.length ? plural(p.routines_failed.length, "routine") + " failed" : "", p.ci_failed.length ? "CI failed" : "",
    missions ? plural(missions, "mission") + " failed" : ""].filter(Boolean);
  if (bad.length) return ["warn", "Failed", bad.join(", ")];
  return p.status === "unknown" ? ["unwatched", ""] : ["on", ""];
}
function places(d) {
  const up = d.places.filter((p) => health(p)[0] === "on").length, watched = d.places.filter((p) => health(p)[0] !== "unwatched").length;
  $("#places").hidden = !d.places.length;
  const extra = [...new Set(d.places.map((p) => p.district).filter((x) => !d.ui.districts.includes(x)))];
  const rows = [...d.ui.districts, ...extra].map((name) => {
    const ps = d.places.filter((p) => p.district === name);
    return ps.length ? `<div class="dist"><span class="dn">${esc(name)}</span><div class="apps">${ps.map((p) => {
      const [st, word, more] = health(p);
      return `<button type="button" class="app ${st}" data-act="place:${p.id}" title="${esc(p.name + (more ? ": " + more : ""))}">${tile(placeIcon(p), st)}<span class="lbl">${esc(p.name)}</span>${word ? `<span class="pw">${esc(word)}</span>` : ""}</button>`;
    }).join("")}</div></div>` : "";
  }).join("");
  const bad = d.places.filter((p) => ["down", "warn"].includes(health(p)[0]));
  fold($("#places"), `<summary>${svg(bad.length ? "warn" : "globe", bad.length ? "bad" : "ok")}Places · ${up}/${watched} up${bad.length ? `<span class="bad-names">${bad.map((p) => esc(p.name) + " " + health(p)[1].toLowerCase()).join(", ")}</span>` : ""}</summary>
    <p class="legend"><span><i class="lg on"></i>up</span><span><i class="lg warn"></i>failed</span><span><i class="lg down"></i>down</span><span><i class="lg unwatched"></i>unwatched</span></p>${rows}`);
}

/* ---------- 4. the week ---------- */
function week(d) {
  $("#week").hidden = !has("agenda");
  const days = Array.from({ length: 7 }, (_, i) => new Date(Date.now() + i * 86400000).toLocaleDateString("en-CA"));
  const by = {};
  for (const e of d.agenda) (by[e.start.slice(0, 10)] ||= []).push(e);
  const n = days.reduce((s, k) => s + (by[k]?.length || 0), 0);
  fold($("#week"), `<summary>${svg("clock", "mut")}Next 7 days · ${plural(n, "event")}</summary><div class="week">${days.map((k, i) => {
    const dt = new Date(k + "T12:00"), es = by[k] || [];
    return `<div class="wd ${i === 0 ? "today" : ""} ${es.length ? "" : "empty"}"><span class="wn">${i === 0 ? "Today" : dt.toLocaleDateString("en-GB", { weekday: "short" })} <b>${dt.getDate()}</b></span>
      ${es.map((e) => `<span class="chip" title="${esc(e.title_en || e.title)}"><span class="ct">${e.allDay || e.start.length <= 10 ? "" : `<em>${esc(e.start.slice(11, 16))}</em> `}${esc(e.title_en || e.title)}</span></span>`).join("")}</div>`;
  }).join("")}</div>`);
}

/* ---------- 5. machines, AI, money ---------- */
function ring(p, big, label, sub, t) {
  const r = 30, c = 2 * Math.PI * r, f = Math.max(0, Math.min(1, (p || 0) / 100)) * c;
  return `<div class="ring ${t ?? tone(p)}"><svg viewBox="0 0 76 76" aria-hidden="true"><circle class="rt" cx="38" cy="38" r="${r}"/>${f > 0 ? `<circle class="rf" cx="38" cy="38" r="${r}" stroke-dasharray="${f.toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 38 38)"/>` : ""}</svg>
    <b>${big}</b><span>${label}</span>${sub ? `<small>${sub}</small>` : ""}</div>`;
}
const fan = (x, y) => `<g transform="translate(${x} ${y})"><circle class="a-hole" r="25"/><g class="a-fan">${cells(7, (i) => `<path transform="rotate(${i * 360 / 7})" d="M0-5C8-9 9-17 3-22C-3-21-5-12 0-5z"/>`)}</g><circle class="a-hub" r="5"/></g>`;
const lit = (i, on, t) => `cell${i < on ? " on" + (t ? " " + t : "") : ""}`;
function bigMachine(m) {   // the machine that serves the hub: drawn part by part, each part with its words
  const cpu = cpuOf(m), ram = pct(m.ram_used, m.ram_total), g = m.gpu;
  const part = (art, title, big, sub, t) => `<div class="part">${art}<span class="art-t"><b>${title}</b><span class="hw-pct ${t}">${big}</span></span><span class="k">${sub}</span></div>`;
  const chip = `<svg class="art sq" viewBox="0 0 112 112" aria-hidden="true">${cells(7, (i) => `<path class="a-gold" d="M${24 + i * 10} 2h4v108h-4zM2 ${24 + i * 10}h108v4H2z"/>`)}<rect class="a-body" x="12" y="12" width="88" height="88" rx="12"/>${cells(16, (i) => `<rect class="${lit(i, Math.round((cpu || 0) / 100 * 16), tone(cpu))}" x="${23 + (i % 4) * 17.5}" y="${23 + (i >> 2) * 17.5}" width="13.5" height="13.5" rx="3.5"/>`)}</svg>`;
  const stick = `<svg class="art" viewBox="0 0 220 84" aria-hidden="true"><path class="a-body" d="M10 6h200a6 6 0 0 1 6 6v14a5 5 0 0 0 0 10v32H4V36a5 5 0 0 0 0-10V12a6 6 0 0 1 6-6z"/><path class="a-gold" d="M12 70h88v8H12zM108 70h100v8H108z"/>${cells(32, (i) => `<rect class="${lit(i, Math.round(ram / 100 * 32), tone(ram))}" x="${16 + (i >> 1) * 11.9}" y="${14 + (i % 2) * 26}" width="9.3" height="21" rx="2.5"/>`)}</svg>`;
  const card = g ? `<svg class="art ${g.util > 5 ? "spin" : ""}" viewBox="0 0 220 112" aria-hidden="true"><path class="a-metal" d="M4 10h10v92H4z"/><rect class="a-body" x="12" y="6" width="204" height="84" rx="12"/><path class="a-gold" d="M52 92h74v8H52z"/>${fan(62, 42)}${fan(166, 42)}<path class="a-line" d="M96 22h36M96 32h36M96 42h36M96 52h36M96 62h36"/>${cells(20, (i) => `<rect class="${lit(i, Math.round(g.vram_used / g.vram_total * 20), "blue")}" x="${22 + i * 9.3}" y="76" width="7.3" height="8" rx="2"/>`)}</svg>` : "";
  return `<div class="mc big"><h3>${svg("server")}${esc(m.name)}</h3><div class="parts">
    ${part(chip, "CPU", cpu + "%", m.cpu_temp ? `${m.cpu_temp} °C` : "", tone(cpu))}
    ${part(stick, "RAM", ram + "%", `${gb(m.ram_used)} / ${gb(m.ram_total)} GB`, tone(ram))}
    ${g ? part(card, "GPU", g.util + "%", `${(g.vram_used / 1024).toFixed(1)} / ${(g.vram_total / 1024).toFixed(0)} GB · ${g.temp} °C`, "") : ""}</div>
    ${m.disk != null ? `<p class="k disk"><em class="${m.disk > 90 ? "bad" : m.disk > 80 ? "warn" : ""}">Disk ${m.disk}%</em></p>` : ""}</div>`;
}
function machines(d) {
  $("#machines").hidden = !d.machines.length;
  const mini = d.machines.find((m) => m.id === d.ui.main_machine);
  const small = d.machines.filter((m) => m.id !== d.ui.main_machine).map((m) =>   // the others: only whether they are on
    `<div class="dev ${m.online ? "on" : "off"}">${svg(machineIcon(m.id))}<b>${esc(m.name)}</b><span><i></i>${m.online ? "on" : "off"}</span></div>`).join("");
  put($("#machines"), `<h2>Machines</h2><div class="mgrid">${mini ? bigMachine(mini) : ""}<div class="smalls">${small}</div></div>`);
}
function ai(d) {
  const q = d.quota, or = d.openrouter;
  $("#ai").hidden = !(has("quota") || has("openrouter"));
  const bar = (k) => { const p = k.limit ? Math.min(100, k.month / k.limit * 100) : 0; return `<div class="fr"><span>${esc(k.name)}</span><svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><rect class="rt" width="100" height="8" rx="4"/><rect class="rf ${tone(p)}" width="${Math.max(2, p).toFixed(1)}" height="8" rx="4"/></svg><b>$${k.month.toFixed(2)}${k.limit ? ` <small>/ ${k.limit}</small>` : ""}</b></div>`; };
  put($("#ai"), `<h2>AI usage</h2><div class="aiw">${q ? ring(q.week, q.week + "%", "Claude, week", "resets " + new Date(q.resets).toLocaleDateString("en-GB", { weekday: "short" })) : ""}
    ${or ? `<div class="orb"><p class="k">OpenRouter, month: <b>$${or.month.toFixed(2)}</b></p><div class="frs">${or.keys.map(bar).join("")}</div></div>` : ""}</div>`);
}
function money(d) {
  const m = d.money;
  $("#money").hidden = !has("money");
  if (!has("money")) return;
  if (!m) return put($("#money"), `<h2>Money</h2><p class="free">${S.loading.includes("money") ? "Reading…" : svg("warn") + "Could not read the money source"}</p>`);
  currency = m.currency || "$";
  const cash = m.cash_in?.months || [], top = Math.max(1, ...cash.map((c) => c.eur));
  const asOf = m.cash_in?.as_of || "", W = 72, base = 100;
  const partial = (c) => asOf.slice(0, 7) === c.month;   // the statement stops mid-month: that bar is "so far"
  const chart = cash.length ? `<div class="mbars"><p class="mk">Money in <span>per month${m.source ? " · " + esc(m.source) : ""}, ${esc(shortDate(asOf))}</span></p>
    <svg viewBox="0 0 ${cash.length * W} 128" role="img" aria-label="Money in per month">${cash.map((c, i) => {
    const h = Math.max(3, c.eur / top * 72), x = i * W, now = i === cash.length - 1;
    return `<rect class="mb ${now ? "now" : ""}" x="${x + 12}" y="${base - h}" width="${W - 24}" height="${h}" rx="7"><title>${month(c.month)}: ${eur(c.eur)}${partial(c) ? " so far" : ""}</title></rect>` +
      `<text class="v" x="${x + W / 2}" y="${base - h - 8}">${eur(c.eur)}</text>` +
      `<text x="${x + W / 2}" y="${base + 18}">${month(c.month)}</text>`;
  }).join("")}</svg></div>` : "";
  const last = cash[cash.length - 1], prev = cash[cash.length - 2];
  const stat = (k, big, small) => `<div class="mstat"><span class="k">${k}</span><b>${big}</b>${small ? `<span class="s">${small}</span>` : ""}</div>`;
  const stats = [
    last ? stat(partial(last) ? "This month, so far" : month(last.month), eur(last.eur), prev ? `${month(prev.month)}: ${eur(prev.eur)}` : "") : "",
    m.invoices ? stat(`Invoiced in ${m.invoices.year}`, eur(m.invoices.net_eur), `${m.invoices.issued} invoice${m.invoices.issued === 1 ? "" : "s"}`) : "",
  ].join("");
  put($("#money"), `<h2>Money</h2><div class="mw">${chart}<div class="mstats">${stats}</div></div>`);
}

/* ---------- folded: backups, tickets, archived ---------- */
function fold(el, html) { const was = el.open; put(el, html); el.open = was; }
function backups(d) {
  const b = d.backups, now = Date.now() / 1000;
  $("#backups").hidden = !b;
  if (!b) return;
  const items = [...b.snapshots.map((s) => ({ label: "Snapshot " + s.repo.replace("restic-", ""), h: (now - new Date(s.at.replace(" ", "T")).getTime() / 1000) / 3600, ok: s.ok })),
    ...b.jobs.map((j) => ({ label: j.label, h: j.last ? (now - j.last) / 3600 : 99, ok: j.ok }))];
  const bad = items.filter((x) => !x.ok || x.h > b.max_hours).length;
  const row = (x) => { const w = Math.min(1, x.h / b.max_hours), t = !x.ok || x.h > b.max_hours ? "bad" : w > 0.8 ? "warn" : "";
    return `<div class="fr"><span>${esc(x.label)}</span><svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><rect class="rt" width="100" height="8" rx="4"/><rect class="rf ${t}" width="${Math.max(3, w * 100).toFixed(1)}" height="8" rx="4"/></svg><b>${x.ok ? Math.round(x.h) + " h ago" : "failed"}</b></div>`; };
  fold($("#backups"), `<summary>${svg(bad ? "warn" : "shield", bad ? "bad" : "ok")}Backups ${bad ? "· " + plural(bad, "problem") : "OK"}</summary>
    <p class="k">Age; full bar = ${b.max_hours} h</p><div class="frs">${items.map(row).join("")}</div>`);
}
function tickets(d) {
  const LABEL = d.ui.labels;
  $("#tickets").hidden = !has("tickets");
  const by = {};
  for (const t of d.tickets.for_you) (by[LABEL[t.label] || t.label] ||= []).push(t);
  fold($("#tickets"), `<summary>${svg("check", "mut")}Tickets to decide · ${d.tickets.for_you.length}</summary>
    ${Object.entries(by).map(([k, xs]) => `<h3>${esc(k)} (${xs.length})</h3><ul class="tl">${xs.map((x) => `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title_en || x.title)}</a><small>${esc(x.repo.split("/")[1])} #${x.n}</small></li>`).join("")}</ul>`).join("")}`);
}
function archived(d) {
  const el = $("#archived");
  el.hidden = !d.archived.length;
  fold(el, `<summary>${svg("moon", "mut")}Archived · ${d.archived.length}</summary><ul class="tl">${d.archived.map((a) => `<li><span>${esc(a.name)}</span><small>${esc(a.summary || "")}</small></li>`).join("")}</ul>`);
}

/* ---------- detail ---------- */
const dlg = $("#detail");
function show(act) {
  open = act;
  const [kind, id] = act.split(/:(.*)/), d = S;
  let html = "";
  if (kind === "place") {
    const p = place(id);
    if (!p) return;
    const sess = d.sessions.filter((s) => s.place === id), sites = d.sites.filter((s) => s.place === id), ci = d.ci.filter((c) => c.place === id);
    const mine = d.routines.filter((r) => r.place === id).sort((a, c) => c.failed - a.failed || c.running - a.running);
    const [st, word, more] = health(p);
    const say = { down: "Down: " + p.down.join(", "), warn: "Up, but " + (more || word), unwatched: "Nothing watches this place yet (no Kuma check)", on: "Healthy" }[st];
    html = `<div class="dh">${tile(placeIcon(p), st)}<div><h2>${esc(p.name)}</h2><p class="k">${esc(say)}</p></div></div>${p.summary ? `<p>${esc(p.summary)}</p>` : ""}
      <div class="links">${p.url ? `<a class="btn" href="${esc(p.url)}" target="_blank" rel="noopener">Open</a>` : ""}${(p.links || []).filter((l) => l.url !== p.url).map((l) => `<a class="btn" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label || l.url)}</a>`).join("")}</div>
      ${sites.length ? `<h3>Watched by Kuma (${sites.length})</h3><ul>${sites.map((s) => `<li><i class="dot ${s.up ? "" : "down"}"></i><span>${esc(s.name)}</span><small>${s.up ? (s.ping != null ? s.ping + " ms" : "up") : esc(s.msg || "down")}</small></li>`).join("")}</ul>` : ""}
      <h3>Agent sessions (${sess.length})</h3>${sess.length ? `<ul>${sess.map((s) => `<li><i class="dot ${s.state === "idle" ? "idle" : s.state === "working" ? "" : "warn"}"></i><span>${esc(s.title_en)}</span><small>${{ asks: "asks you", blocked: "blocked", working: "working", idle: "idle" }[s.state]} · ${esc(machineName(s.machine))} · ${ago(s.idle_s)}</small></li>`).join("")}</ul>` : `<p class="k">None</p>`}
      <h3>Routines (${mine.length})</h3>${mine.length ? `<ul>${mine.map((r) => `<li><i class="dot ${r.failed ? "down" : r.running ? "run" : ""}"></i><span>${esc(routineName(r))}</span><small>${r.running ? "running" : r.failed ? "failed " + since(r.last) : r.when && !/[*]|\.\./.test(r.when) ? esc(r.when) : r.next ? "next " + at(r.next) : since(r.last)}</small>${r.about ? `<span class="about">${esc(r.about)}</span>` : ""}</li>`).join("")}</ul>` : `<p class="k">None</p>`}
      <h3>GitHub</h3><p>${plural(p.tickets, "open ticket")}${ci.length ? " · CI: " + ci.map((c) => `<a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.repo.split("/")[1])} ${c.conclusion === "success" ? "passed" : esc(c.conclusion || c.status)}</a>`).join(", ") : ""}</p>`;
  } else if (kind === "session") {
    const s = d.sessions.find((x) => x.id === id);
    if (!s) return;
    const what = { asks: "It asked you a question and waits for the answer: open that terminal on " + machineName(s.machine) + ".", blocked: "A tool call has had no result for more than 10 min: probably a permission prompt in that terminal on " + machineName(s.machine) + ".", working: "Working.", idle: "Idle: it finished its turn, nothing waits for you." }[s.state];
    html = `<div class="dh">${tile(placeIcon(place(s.place)), s.state === "idle" ? "off" : s.state === "working" ? "working" : "warn")}<div><h2>${esc(s.title_en)}</h2></div></div><p>${esc(what)}</p>
      <p><span class="k">Place</span> ${esc(placeName(s.place))}</p><p><span class="k">Machine</span> ${esc(machineName(s.machine))}</p>
      <p><span class="k">Folder</span> ${esc(s.cwd)}</p><p><span class="k">Last activity</span> ${ago(s.idle_s)} ago</p><p><span class="k">Session</span> <code>${esc(s.id)}</code></p>`;
  } else if (kind === "routine") {
    const r = d.routines.find((x) => x.name === id);
    if (!r) return;
    html = `<h2>${esc(routineName(r))}</h2>${r.title ? `<p class="k"><code>${esc(r.name)}</code></p>` : ""}${r.about ? `<p>${esc(r.about)}</p>` : ""}
      <p>${r.failed ? "Last run failed" : r.running ? "Running now" : r.paused ? "Paused" : "Last run OK"}${r.error ? `: ${esc(r.error)}` : ""}</p>
      <p><span class="k">Place</span> ${esc(placeName(r.place))}</p>
      ${r.last ? `<p><span class="k">Last run ended</span> ${at(r.last)}</p>` : ""}${r.next ? `<p><span class="k">Next run</span> ${at(r.next)}</p>` : ""}
      ${S.ui.links.routines ? `<div class="links"><a class="btn" href="${esc(link("routines"))}" target="_blank" rel="noopener">Open Routines</a></div>` : ""}
      ${r.name.startsWith("hermes:") ? "" : `<p class="k">Logs: <code>journalctl --user -u ${esc(r.name)}</code></p>`}`;
  } else return;
  const top = dlg.open ? dlg.scrollTop : 0;   // re-rendered on each poll: keep the scroll position
  dlg.innerHTML = `<button class="btn close" type="button" aria-label="Close">✕</button>` + html;
  dlg.scrollTop = top;
  dlg.querySelector(".close").onclick = () => dlg.close();
  if (!dlg.open) dlg.showModal();
}
dlg.addEventListener("close", () => { open = null; });
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });   // a click on the backdrop
document.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-act]");
  if (b && !dlg.contains(b)) show(b.dataset.act);
});

/* ---------- data ---------- */
async function refresh() {
  let d;
  try { d = await (await fetch("state.json", { cache: "no-store" })).json(); }
  catch {
    $("#sky").className = "sky cloudy";
    $("#say").textContent = "Cannot read the state";
    $("#sub").textContent = "The hub did not answer; retrying every 10 s";
    return;
  }
  S = d;
  const rows = needList(d);
  sky(d, rows); now(d); places(d); week(d); machines(d); ai(d); money(d); backups(d); tickets(d); archived(d);
  if (open && dlg.open) show(open);
  document.body.dataset.ready = "1";
}
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, POLL);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); syncMotion(); });

/* Pause infinite CSS animations when hidden, unfocused, or idle (60 s) so 120 Hz displays stay cool. */
let idleT = null;
function syncMotion() {
  const still = document.hidden || !document.hasFocus();
  document.body.classList.toggle("still", still);
  clearTimeout(idleT);
  if (!still) idleT = setTimeout(() => document.body.classList.add("still"), 60000);
}
for (const ev of ["pointermove", "pointerdown", "keydown", "wheel", "focus"]) {
  window.addEventListener(ev, syncMotion, { passive: true });
}
window.addEventListener("blur", syncMotion);
syncMotion();
