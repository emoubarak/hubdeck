/* Overview: everything you run, read in the order of the questions you open it for.
   1. Does anything need me?   -> status line and Needs you (what, why, and the row opens its details or source)
   2. What is running now?     -> Working now, per machine, Browsie missions and running routines; idle sessions folded
   3. Is everything healthy?   -> Places, collapsed tiles by district (status border or label, not color alone)
   4. What is coming?          -> Next 7 days
   5. Do the resources hold?   -> Machines, AI usage, EMM
   Folded at the bottom: backups, tickets to decide, archived projects.
   Live data: state.json, polled every 10 s while the page is visible. A source that is off stays hidden. */

import {verdict} from "./verdict.js";
import {esc, plural, ago, since, at, month, shortDate, eur, gb, pct, tone} from "./format.js";

const POLL = 10000;
const link = (k) => S.ui.links[k] || "";
const has = (k) => (S.ui.sources || []).includes(k);
const todayKey = () => new Date().toLocaleDateString("en-CA");
const $ = (s) => document.querySelector(s);
const put = (el, html) => { if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; } };
const cells = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");
let S = null, open = null, retrying = false;
let currency = "$";
const cashText = (n) => eur(n, currency);

/* ---------- icons: one inline Lucide-style set (24 grid, 1.6 stroke, currentColor) ---------- */
const I = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
  storm: '<path d="M6 16.3A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.97"/><path d="m13 12-3 5h4l-3 5"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5M12 16.5v.1"/>',
  pause: '<circle cx="12" cy="12" r="9"/><path d="M10 9v6M14 9v6"/>',
  warn: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17v.1"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16v.1"/>',
  shield: '<path d="M12 3l8 3.5V12c0 4.5-3.4 8-8 9.5C7.4 20 4 16.5 4 12V6.5Z"/><path d="m9 12 2 2 4-4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.5 5.4 3.5 9s-1 6.4-3.5 9c-2.5-2.6-3.5-5.4-3.5-9S9.5 5.6 12 3Z"/>',
  bot: '<rect x="4" y="9" width="16" height="11" rx="3"/><path d="M12 4v5M9 14v.1M15 14v.1M9.5 17h5"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  chevdown: '<path d="m6 9 6 6 6-6"/>',
  ext: '<path d="M14 4h6v6M20 4l-8.5 8.5M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  refresh: '<path d="M20 12a8 8 0 0 1-14 5.3L4 15M4 12a8 8 0 0 1 14-5.3L20 9"/><path d="M4 20v-5h5M20 4v5h-5"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5v.1M7 16.5v.1"/>',
  laptop: '<path d="M20 15V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9"/><path d="M2 15h20l-1.5 3.5a1 1 0 0 1-.9.5H4.4a1 1 0 0 1-.9-.5Z"/>',
  phone: '<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/>',
  monitor: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  house: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5M10 21v-6h4v6"/>',
  store: '<path d="M4 9V4h16v5l-1 2v9H5v-9L4 9Z"/><path d="M4 9a3 3 0 0 0 4 0 3 3 0 0 0 4 0 3 3 0 0 0 4 0 3 3 0 0 0 4 0M9 20v-5h6v5"/>',
  pen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  building: '<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M9 7h1M14 7h1M9 11h1M14 11h1M9 15h1M14 15h1M10 21v-3h4v3"/>',
  folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9l-.8-1.2A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  box: '<path d="M21 8a2 2 0 0 0-1-1.7l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.7l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="M3.3 7 12 12l8.7-5M12 22V12"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  coin: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5H10a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8.5M12 6v12"/>',
  cart: '<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2.5 3h2.2l2.4 11.2a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 2-1.6L21 7H6"/>',
  wrench: '<path d="M14.7 6.3a4 4 0 0 0 5 5L21 10V4h-6l-1.3 2.3ZM14.5 11.5 4 22l-2-2 10.5-10.5"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5Z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>',
  music: '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
  film: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
  camera: '<path d="M4 8h3l1.5-2.5h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1Z"/><circle cx="12" cy="13.5" r="3.5"/>',
  code: '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0 0-7.8Z"/>',
  star: '<path d="m12 2 3.1 6.3 7 1-5 4.9 1.2 6.9-6.3-3.3-6.3 3.3L6.9 14.2l-5-4.9 7-1Z"/>',
  map: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.8 4H7.2a2 2 0 0 0-1.7 1.1Z"/>',
  terminal: '<path d="m4 17 6-5-6-5M12 19h8"/>',
  circle: '<circle cx="12" cy="12" r="9"/>',
  power: '<path d="M12 2v10"/><path d="M18.36 6.64a9 9 0 1 1-12.73 0"/>',
};
const svg = (name, c = "") => `<svg class="ic${c ? " " + c : ""}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[name] || I.circle}</svg>`;

const machineIcon = (id) => {
  const key = S.ui.machine_icons[id] || (id === S.ui.main_machine ? "server" : "laptop");
  return I[key] ? key : "laptop";
};
const machineName = (id) => (S.machines || []).find((m) => m.id === id)?.name || id;
const mstate = (online) => `<span class="mstate ${online ? "online" : "offline"}">${svg(online ? "check" : "power")}<span>${online ? "online" : "offline"}</span></span>`;
const place = (id) => (S.places || []).find((p) => p.id === id);
const placeName = (id) => place(id)?.name || id;
const routineName = (r) => r.title || r.name || "Routine";
const placeInitial = (p) => (String((p && (p.name || p.id)) || "?").trim()[0] || "?").toUpperCase();
const letterTile = (p) => {
  const ch = placeInitial(p).replace(/[<>&"']/g, "");
  return "data:image/svg+xml," + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><rect width="96" height="96" rx="22" fill="#6e6e73"/>'
    + `<text x="48" y="64" font-family="system-ui,sans-serif" font-size="46" fill="#fff" text-anchor="middle">${ch}</text></svg>`,
  ).replace(/'/g, "%27");
};
const placeIcon = (p) => {
  if (p && typeof p.icon === "string" && I[p.icon]) return svg(p.icon);
  if (p && p.id) return `<img src="../icons/${esc(p.id)}.png" alt="" onerror="this.onerror=null;this.src='${letterTile(p)}'">`;
  return p && (p.name || p.id) ? `<img src="${letterTile(p)}" alt="">` : svg("house");
};
const tile = (inner, st = "", size = "") => `<span class="tile ${st} ${size}" aria-hidden="true">${inner}</span>`;
const nowTile = (inner) => tile(inner, "mini now-tile");
const browsieTile = () => nowTile(placeIcon(place("browsie") || { id: "browsie", name: "Browsie" }));
const dot = (st = "") => `<span class="dot ${st}" aria-hidden="true"></span>`;

/* ---------- rows ---------- */
function rowEl(r, inner) {
  if (r.href) {
    return `<li><a class="row" href="${esc(r.href)}" target="_blank" rel="noopener">${inner}<span class="rend">${svg("ext")}<span class="sr-only">Opens in a new tab</span></span></a></li>`;
  }
  if (r.act) {
    return `<li><button class="row" type="button" data-act="${esc(r.act)}">${inner}<span class="rend">${svg("chevron")}<span class="sr-only">Details</span></span></button></li>`;
  }
  return `<li><div class="row static">${inner}</div></li>`;
}
function metaHtml(r) {
  const why = (r.why || []).map((w) => `<span class="why ${w.tone || ""}">${svg(w.ic)}<span>${esc(w.text)}</span></span>`).join("");
  const ctx = (r.ctx || []).filter(Boolean).map((c) => `<span class="ctx">${esc(c)}</span>`).join("");
  const live = r.live ? `<span class="run-tag"><span class="live-dot" aria-hidden="true"></span><span>Running</span></span>` : "";
  const all = live + why + ctx;
  return all ? `<span class="rmeta">${all}</span>` : "";
}
function rowWithTile(r) {
  const tileHtml = r.tile || tile(placeIcon(place(r.p)), "mini");
  return rowEl(r, `${tileHtml}<span class="rtx"><span class="rtitle">${esc(r.what)}</span>${metaHtml(r)}</span>`);
}

/* ---------- 1. needs you ---------- */
function needList(d) {
  const rows = [];
  const k = todayKey();
  for (const s of (d.sessions || []).filter((s) => s.state === "asks" || s.state === "blocked"))
    rows.push({ act: "session:" + s.id, p: s.place, what: s.title_en || s.title || "Session",
      why: [{ ic: s.state === "asks" ? "help" : "pause", tone: "call", text: s.state === "asks" ? "Asks you" : "Waits for a permission" }],
      ctx: [machineName(s.machine)] });
  for (const p of d.places || []) for (const x of p.down || [])
    rows.push({ act: "place:" + p.id, p: p.id, what: p.name, why: [{ ic: "warn", tone: "down", text: "Down" }], ctx: [x] });
  for (const r of (d.routines || []).filter((r) => r.failed))
    rows.push({ act: "routine:" + r.name, p: r.place, what: routineName(r),
      why: [{ ic: "warn", tone: "down", text: r.last ? `Failed ${since(r.last)}` : "Failed" }], ctx: [placeName(r.place)] });
  for (const c of (d.ci || []).filter((c) => ["failure", "timed_out", "startup_failure"].includes(c.conclusion)))
    rows.push({ href: c.url, p: c.place, what: String(c.repo || "").split("/")[1] || c.repo,
      why: [{ ic: "warn", tone: "down", text: "CI failed" }], ctx: [c.workflow] });
  for (const t of d.agents?.waiting || [])
    rows.push({ href: t.url || link("agents") || null, p: "browsie", what: t.goal_en || t.goal,
      why: [{ ic: "help", tone: "call", text: "Waits for you" }], ctx: [t.profile] });
  for (const t of d.agents?.failed_24h || [])
    rows.push({ href: link("agents") || null, p: "browsie", what: t.goal_en || t.goal,
      why: [{ ic: "warn", tone: "down", text: "Mission failed" }], ctx: [t.profile] });
  for (const b of (d.backups?.jobs || []).filter((b) => !b.ok))
    rows.push({ act: "routine:" + b.name, p: "harness", what: b.label,
      why: [{ ic: "shield", tone: "down", text: "Backup failed" }], ctx: [b.name] });
  for (const t of d.my_day?.tickets || []) {
    const why = [];
    if (t.due && t.due <= k) why.push(t.due < k
      ? { ic: "clock", tone: "down", text: `Overdue since ${shortDate(t.due + "T12:00")}` }
      : { ic: "clock", tone: "call", text: "Due today" });
    if (t.review) why.push({ ic: "check", tone: "call", text: "To review" });
    rows.push({ href: t.url, p: t.place, what: t.title_en || t.title,
      why, ctx: [`${String(t.repo || "").split("/")[1] || t.repo} #${t.n}`] });
  }
  for (const x of d.my_day?.prs || [])
    rows.push({ href: x.url, p: x.place, what: x.title_en || x.title,
      why: [{ ic: "warn", tone: "down", text: "PR with failing CI" }], ctx: [`${String(x.repo || "").split("/")[1] || x.repo} #${x.n}`] });
  for (const x of (d.drafts || []).filter((x) => x.app === "content"))
    rows.push({ href: link("content") || null, p: "content", what: x.name, why: [{ ic: "check", tone: "call", text: "To decide in Content" }] });
  for (const x of (d.drafts || []).filter((x) => x.app !== "content"))
    rows.push({ href: link("routines") ? link("routines") + "#to-review" : null, p: "harness", what: `${plural(x.count, "draft")} to approve`,
      why: [{ ic: "check", tone: "call", text: x.name }] });
  for (const e of (d.agenda || []).filter((e) => e.due))
    rows.push({ href: link("calendar") || null, p: "dashboard", what: e.title_en || e.title,
      why: [{ ic: "clock", tone: "call", text: `Due today${e.allDay || (e.start || "").length <= 10 ? "" : ", " + e.start.slice(11, 16)}` }], ctx: [e.cal] });
  for (const s of (d.backups?.snapshots || []).filter((s) => !s.ok))
    rows.push({ href: link("routines") || null, p: "harness", what: s.repo,
      why: [{ ic: "shield", tone: "down", text: "Backup too old" }] });
  return rows;
}

const WEATHER = { calm: "sun", cloudy: "cloud", storm: "storm" };
function sky(d, needs) {
  const v = verdict({ needs: needs.length, down: (d.places || []).filter((p) => p.status === "down").length,
    unread: d.unread || [], reading: d.reading || [], sources: (d.ui.sources || []).filter((k) => k !== "machines" && k !== "translate").length });
  const age = Math.max(0, Math.round(Date.now() / 1000 - (d.at || 0)));
  const stale = age > 420;
  const weather = stale ? "cloudy" : v.weather;
  $("#sky").className = "status " + weather;
  put($("#wic"), svg(stale ? "cloud" : WEATHER[weather] || "sun"));
  const k = todayKey();
  const today = (d.agenda || []).filter((e) => (e.start || "").slice(0, 10) === k && !e.due).map((e) => e.title_en || e.title).filter(Boolean);
  $("#say").textContent = stale ? "State is out of date" : v.say;
  $("#sub").textContent = stale
    ? `Last computed ${age < 3600 ? Math.round(age / 60) + " min" : Math.round(age / 3600) + " h"} ago. The hub cannot refresh it (see its log).`
    : v.sub || (today.length ? "Today: " + today.join(", ") : "");
  $("#retry").hidden = true;
  $("#setup").hidden = !(v.say === "No data source configured" && !stale);
  const needsEl = $("#needs");
  needsEl.hidden = !needs.length;
  if (needs.length) put(needsEl, `<h2>Needs you <span class="count">${needs.length}</span></h2><ul class="rows-list">${needs.map(rowWithTile).join("")}</ul>`);
}

/* ---------- 2. working now ---------- */
function now(d) {
  const groups = [];
  const working = (d.sessions || []).filter((s) => s.state === "working");
  const byMachine = new Map();
  for (const s of working) {
    if (!byMachine.has(s.machine)) byMachine.set(s.machine, []);
    byMachine.get(s.machine).push(s);
  }
  for (const [mid, ss] of byMachine) {
    groups.push({ name: machineName(mid), ic: machineIcon(mid), rows: ss.map((s) => ({
      act: "session:" + s.id, p: s.place, live: true, what: s.title_en || s.title || "Session", ctx: [placeName(s.place)],
      tile: nowTile(placeIcon(place(s.place))),
    })) });
  }
  const missions = d.agents?.running || [];
  if (missions.length) groups.push({ name: "Browsie", ic: "bot", rows: missions.map((t) => ({
    href: t.url || link("agents") || null, tile: browsieTile(), live: true,
    what: t.goal_en || t.goal, ctx: [t.profile, ...(t.sites || [])],
  })) });
  const runs = (d.routines || []).filter((r) => r.running);
  if (runs.length) groups.push({ name: "Routines", ic: "clock", rows: runs.map((r) => ({
    act: "routine:" + r.name, p: r.place, live: true, what: routineName(r), ctx: [placeName(r.place)],
    tile: nowTile(placeIcon(place(r.place))),
  })) });
  const idle = (d.sessions || []).filter((s) => s.state === "idle");
  const foldEl = document.querySelector("#now .idle");
  const was = foldEl?.open;
  const groupsHtml = groups.length ? `<div class="groups">${groups.map((g) => `<div class="group"><div class="ghead">${tile(svg(g.ic), "mini gicon")}<span class="gname">${esc(g.name)}</span><span class="gcount">${g.rows.length}</span></div><ul class="rows-list">${g.rows.map(rowWithTile).join("")}</ul></div>`).join("")}</div>` : `<p class="empty">${svg("moon")}<span>Nothing is running right now</span></p>`;
  const idleHtml = idle.length ? `<details class="idle"><summary>${svg("chevdown")}<span>${plural(idle.length, "idle session")}</span></summary><ul>${idle.map((s) => `<li>${tile(placeIcon(place(s.place)), "", "xs")}<button type="button" class="lnk" data-act="session:${esc(s.id)}">${esc(s.title_en || s.title || "Session")}</button><span class="k">${esc(placeName(s.place))}, ${esc(machineName(s.machine))}, ${esc(ago(s.idle_s || 0))} ago</span></li>`).join("")}</ul></details>` : "";
  put($("#now"), `<h2>Working now</h2>${groupsHtml}${idleHtml}`);
  const f2 = document.querySelector("#now .idle");
  if (f2 && was) f2.open = true;
}

/* ---------- 3. places: a state border or label, never color alone ---------- */
function health(p) {
  if (p.status === "down") return ["down", "Down"];
  const missions = p.id === "browsie" ? (S.agents?.failed_24h || []).length : 0;
  const bad = [
    p.routines_failed?.length ? plural(p.routines_failed.length, "routine") + " failed" : "",
    p.ci_failed?.length ? "CI failed" : "",
    missions ? plural(missions, "mission") + " failed" : "",
  ].filter(Boolean);
  if (bad.length) return ["warn", "Failed", bad.join(", ")];
  return p.status === "unknown" ? ["unwatched", "Unwatched"] : ["on", ""];
}
function places(d) {
  const list = d.places || [];
  const el = $("#places");
  el.hidden = !list.length;
  if (!list.length) return;
  const up = list.filter((p) => health(p)[0] === "on").length;
  const watched = list.filter((p) => health(p)[0] !== "unwatched").length;
  const districts = [...(d.ui.districts || [])];
  for (const p of list) if (p.district && !districts.includes(p.district)) districts.push(p.district);
  const rows = districts.map((name) => {
    const ps = list.filter((p) => (p.district || "") === name);
    if (!ps.length) return "";
    return `<div class="dist"><h3 class="dn">${esc(name)}</h3><div class="apps">${ps.map((p) => {
      const [st, word, more] = health(p);
      const tip = `${p.name}${more ? ": " + more : word ? ": " + word : ""}`;
      return `<button type="button" class="place ${st}" data-act="place:${esc(p.id)}" title="${esc(tip)}">${tile(placeIcon(p), st)}<span class="plbl">${esc(p.name)}</span>${word ? `<span class="pw">${esc(word)}</span>` : ""}</button>`;
    }).join("")}</div></div>`;
  }).join("");
  const bad = list.filter((p) => ["down", "warn"].includes(health(p)[0]));
  const badDown = bad.some((p) => health(p)[0] === "down");
  const badNames = bad.map((p) => `${p.name} ${health(p)[1].toLowerCase()}`).join(", ");
  const icon = bad.length ? "warn" : "globe";
  const toneCls = bad.length ? (badDown ? "bad" : "warn") : "ok";
  fold(el, `<summary><span class="fic ${toneCls}">${svg(icon)}</span><span class="ftitle">Places</span><span class="fmeta">${up} of ${watched} up</span>${bad.length ? `<span class="fsub" title="${esc(badNames)}">${esc(badNames)}</span>` : ""}<span class="fchev">${svg("chevdown")}</span></summary>
    <div class="foldbody"><p class="legend"><span><i class="lg on"></i>up</span><span><i class="lg warn"></i>failed</span><span><i class="lg down"></i>down</span><span><i class="lg unwatched"></i>unwatched</span></p>${rows}</div>`);
}

/* ---------- 4. next 7 days ---------- */
function week(d) {
  const show = has("agenda");
  const el = $("#week");
  el.hidden = !show;
  if (!show) return;
  const base = new Date();
  base.setHours(12, 0, 0, 0);
  const days = Array.from({ length: 7 }, (_, i) => { const dt = new Date(base); dt.setDate(base.getDate() + i); return dt.toLocaleDateString("en-CA"); });
  const by = {};
  for (const e of d.agenda || []) {
    const day = (e.start || "").slice(0, 10);
    if (day) (by[day] ||= []).push(e);
  }
  const n = days.reduce((s, k) => s + (by[k]?.length || 0), 0);
  const cols = days.map((k, i) => {
    const dt = new Date(k + "T12:00"), es = by[k] || [];
    const evs = es.map((e) => {
      const time = e.allDay || (e.start || "").length <= 10 ? "" : e.start.slice(11, 16);
      const col = typeof e.color === "string" && /^#[0-9a-f]{3,8}$/i.test(e.color) ? e.color : "";
      return `<span class="ev">${col ? `<svg class="cat" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="3.5" fill="${esc(col)}"/></svg>` : ""}${time ? `<span class="evt">${esc(time)}</span>` : ""}<span class="evtitle">${esc(e.title_en || e.title || "")}</span></span>`;
    }).join("");
    return `<div class="wd ${i === 0 ? "today" : ""} ${es.length ? "" : "empty"}"><span class="wn">${i === 0 ? "Today" : dt.toLocaleDateString("en-GB", { weekday: "short" })}<b>${dt.getDate()}</b></span><div class="evlist">${evs}</div></div>`;
  }).join("");
  fold(el, `<summary><span class="fic">${svg("clock")}</span><span class="ftitle">Next 7 days</span><span class="fmeta">${plural(n, "event")}</span><span class="fchev">${svg("chevdown")}</span></summary><div class="foldbody"><div class="week">${cols}</div></div>`);
}

/* ---------- 5. machines, AI usage, EMM ---------- */
const fan = (x, y) => `<g transform="translate(${x} ${y})"><circle class="a-hole" r="25"/><g class="a-fan">${cells(7, (i) => `<path transform="rotate(${i * 360 / 7})" d="M0-5C8-9 9-17 3-22C-3-21-5-12 0-5z"/>`)}</g><circle class="a-hub" r="5"/></g>`;
const lit = (i, on, t) => `cell${i < on ? " on" + (t ? " " + t : "") : ""}`;
const cpuOf = (m) => m.cpu ?? (m.load != null && m.cores ? Math.min(100, pct(m.load, m.cores)) : null);
function bigMachine(m) {
  const cpu = cpuOf(m), ram = m.ram_total ? pct(m.ram_used, m.ram_total) : null, g = m.gpu;
  const part = (art, title, big, sub, t) => `<div class="part">${art}<span class="art-t"><b>${title}</b><span class="hw-pct ${t || ""}">${big}</span></span>${sub ? `<span class="k">${sub}</span>` : ""}</div>`;
  const chip = `<svg class="art sq" viewBox="0 0 112 110" preserveAspectRatio="xMidYMax meet" aria-hidden="true">${cells(7, (i) => `<path class="a-gold" d="M${24 + i * 10} 2h4v108h-4zM2 ${24 + i * 10}h108v4H2z"/>`)}<rect class="a-body" x="12" y="12" width="88" height="88" rx="12"/>${cells(16, (i) => `<rect class="${lit(i, Math.round((cpu || 0) / 100 * 16), tone(cpu ?? 0))}" x="${23 + (i % 4) * 17.5}" y="${23 + (i >> 2) * 17.5}" width="13.5" height="13.5" rx="3.5"/>`)}</svg>`;
  const stick = `<svg class="art" viewBox="0 0 220 78" preserveAspectRatio="xMidYMax meet" aria-hidden="true"><path class="a-body" d="M10 6h200a6 6 0 0 1 6 6v14a5 5 0 0 0 0 10v32H4V36a5 5 0 0 0 0-10V12a6 6 0 0 1 6-6z"/><path class="a-gold" d="M12 70h88v8H12zM108 70h100v8H108z"/>${cells(32, (i) => `<rect class="${lit(i, Math.round((ram || 0) / 100 * 32), tone(ram ?? 0))}" x="${16 + (i >> 1) * 11.9}" y="${14 + (i % 2) * 26}" width="9.3" height="21" rx="2.5"/>`)}</svg>`;
  const vram = g && g.vram_total ? pct(g.vram_used, g.vram_total) : 0;
  const card = g ? `<svg class="art ${g.util > 5 ? "spin" : ""}" viewBox="0 0 220 102" preserveAspectRatio="xMidYMax meet" aria-hidden="true"><path class="a-metal" d="M4 10h10v92H4z"/><rect class="a-body" x="12" y="6" width="204" height="84" rx="12"/><path class="a-gold" d="M52 92h74v8H52z"/>${fan(62, 42)}${fan(166, 42)}<path class="a-line" d="M96 22h36M96 32h36M96 42h36M96 52h36M96 62h36"/>${cells(20, (i) => `<rect class="${lit(i, Math.round(vram / 100 * 20), tone(vram))}" x="${22 + i * 9.3}" y="76" width="7.3" height="8" rx="2"/>`)}</svg>` : "";
  const parts = [
    part(chip, "CPU", cpu == null ? "n/a" : cpu + "%", m.cpu_temp != null ? `${m.cpu_temp}&nbsp;°C` : "", tone(cpu ?? 0)),
    part(stick, "RAM", ram == null ? "n/a" : ram + "%", m.ram_total ? `${gb(m.ram_used)}&nbsp;/&nbsp;${gb(m.ram_total)}&nbsp;GB` : "", tone(ram ?? 0)),
    g ? part(card, "GPU", g.util == null ? "n/a" : g.util + "%", g.vram_total ? `${(g.vram_used / 1024).toFixed(1)}&nbsp;/&nbsp;${(g.vram_total / 1024).toFixed(0)} GB, ${g.temp}&nbsp;°C` : "", "") : "",
  ].filter(Boolean).join("");
  const disk = m.disk != null ? `<span class="disk"><em class="${m.disk > 90 ? "bad" : m.disk > 80 ? "warn" : ""}">Disk ${m.disk}%</em></span>` : "";
  return `<div class="machine"><div class="mhead">${svg(machineIcon(m.id))}<h3>${esc(m.name)}</h3><span class="mtags">${mstate(m.online)}${disk}</span></div><div class="parts">${parts}</div></div>`;
}
function machines(d) {
  const list = d.machines || [];
  $("#machines").hidden = !list.length;
  if (!list.length) return;
  const main = list.find((m) => m.id === d.ui.main_machine);
  const others = list.filter((m) => !main || m.id !== main.id);
  const small = others.map((m) => `<li class="other ${m.online ? "online" : "offline"}">${svg(machineIcon(m.id))}<b>${esc(m.name)}</b>${mstate(m.online)}</li>`).join("");
  const solo = !main || !others.length ? " solo" : "";
  put($("#machines"), `<h2>Machines</h2><div class="mgrid${solo}">${main ? bigMachine(main) : ""}${others.length ? `<ul class="others">${small}</ul>` : ""}</div>`);
}
/* Key rows reuse the Places project icon; a key with no matching place gets a generic box. */
const KEY_ICON = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 8a2 2 0 0 0-1-1.7l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.7l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="M3.3 7 12 12l8.7-5M12 22V12"/></svg>';
const keyLogo = (name) => {
  const p = (S.places || []).find((x) => x && (x.id === name || x.name === name));
  return p ? placeIcon(p) : KEY_ICON;
};
function ai(d) {
  const or = d.openrouter;
  const show = has("openrouter");
  const el = $("#ai");
  el.hidden = !show;
  if (!show) return;
  if (!or) {
    const loading = (S.loading || []).includes("openrouter");
    put(el, `<h2>AI usage</h2><p class="empty">${loading ? "Reading usage…" : "No usage reported yet"}</p>`);
    return;
  }
  const bar = (k) => {
    const limit = Number(k.limit) || 0;
    const p = limit ? Math.min(100, (Number(k.month) || 0) / limit * 100) : null;
    const t = p == null ? "" : tone(p);
    const meter = `<svg class="meter" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><rect class="track" width="100" height="8" rx="4"/>${p == null ? "" : `<rect class="fill ${t}" width="${Math.max(2, p).toFixed(1)}" height="8" rx="4"/>`}</svg>`;
    return `<div class="fr"><span class="frname" title="${esc(k.name)}"><span class="frlogo" aria-hidden="true">${keyLogo(k.name)}</span>${esc(k.name)}</span>${meter}<b class="frval">$${Number(k.month || 0).toFixed(2)}${limit ? ` <small>/ ${esc(k.limit)}</small>` : ""}</b></div>`;
  };
  const keys = or.keys || [];
  const orHtml = `<div class="orblock"><h3>OpenRouter <b>$${Number(or.month || 0).toFixed(2)}</b> <span>this month</span></h3>${keys.length ? `<div class="frs">${keys.map(bar).join("")}</div>` : ""}</div>`;
  put(el, `<h2>AI usage</h2><div class="aiw">${orHtml}</div>`);
}
function money(d) {
  const el = $("#money");
  const show = has("money");
  el.hidden = !show;
  if (!show) return;
  const m = d.money;
  if (!m) {
    const loading = (S.loading || []).includes("money");
    put(el, `<h2>EMM</h2><p class="empty${loading ? "" : " warn"}">${loading ? "Reading EMM…" : `${svg("warn")}<span>Could not read the EMM source</span>`}</p>`);
    return;
  }
  currency = esc(m.currency || "$");
  const cashIn = m.cash_in?.months || [], cashOut = m.cash_out?.months || [];
  const hasIn = cashIn.length > 0, hasOut = cashOut.length > 0;
  const byMonth = new Map();
  const add = (list, key) => {
    for (const c of list) {
      if (!c?.month) continue;
      const row = byMonth.get(c.month) || { month: c.month, in: 0, out: 0 };
      row[key] = Number(c.eur) || 0;
      byMonth.set(c.month, row);
    }
  };
  add(cashIn, "in");
  add(cashOut, "out");
  const cash = [...byMonth.values()].sort((a, b) => a.month.localeCompare(b.month));
  const top = Math.max(1, ...cash.flatMap((c) => [hasIn ? c.in : 0, hasOut ? c.out : 0]));
  const asOf = m.cash_in?.as_of || m.cash_out?.as_of || "";
  const partial = (c) => asOf.slice(0, 7) === c.month;
  const income = cashIn.filter((c) => c?.month).sort((a, b) => a.month.localeCompare(b.month));
  const last = income[income.length - 1], prev = income[income.length - 2];
  const bar = (kind, value, now, label) => `<span class="mbar ${kind}${now ? " now" : ""}" data-series="${kind}" style="height:${Math.max(4, value / top * 104).toFixed(1)}px" title="${esc(label)}"></span>`;
  const legend = `<div class="mlegend" aria-label="Chart legend">${hasIn ? `<span><i class="mkey in" aria-hidden="true"></i>Income</span>` : ""}${hasOut ? `<span><i class="mkey out" aria-hidden="true"></i>Expenses</span>` : ""}</div>`;
  const chart = cash.length ? `<div class="mcap"><span>${hasOut ? "Income and expenses per month" : "Income per month"}</span><span>${m.source ? esc(m.source) + ", " : ""}${asOf ? "as of " + esc(shortDate(asOf)) : ""}</span></div>${legend}
    <div class="mchartwrap"><div class="mchart" role="list" aria-label="${hasOut ? "EMM income and expenses per month" : "EMM income per month"}">${cash.map((c, i) => {
      const now = i === cash.length - 1, mon = month(c.month), soFar = partial(c) ? " so far" : "";
      const parts = [];
      if (hasIn) parts.push(`<span class="mval"><i class="mkey in" aria-hidden="true"></i>${cashText(c.in)}</span>`);
      if (hasOut) parts.push(`<span class="mval"><i class="mkey out" aria-hidden="true"></i>${cashText(c.out)}</span>`);
      const bars = [
        hasIn ? bar("in", c.in, now, `${mon} income: ${cashText(c.in)}${soFar}`) : "",
        hasOut ? bar("out", c.out, now, `${mon} expenses: ${cashText(c.out)}${soFar}`) : "",
      ].join("");
      const say = [hasIn ? `income ${cashText(c.in)}` : "", hasOut ? `expenses ${cashText(c.out)}` : ""].filter(Boolean).join(", ");
      return `<div class="mcol" role="listitem" data-month="${esc(c.month)}" aria-label="${esc(mon)}: ${esc(say)}${esc(soFar)}"><div class="mvals">${parts.join("")}</div><div class="mbars" aria-hidden="true">${bars}</div><span class="mlbl">${esc(mon)}</span></div>`;
    }).join("")}</div></div>` : "";
  const stat = (k, big, small) => `<div class="mstat"><span class="k">${esc(k)}</span><b>${big}</b>${small ? `<span class="s">${small}</span>` : ""}</div>`;
  const stats = [
    last ? stat(partial(last) ? "This month, so far" : month(last.month, "long"), cashText(Number(last.eur) || 0), prev ? `${esc(month(prev.month))}: ${cashText(Number(prev.eur) || 0)}` : "") : "",
    m.invoices ? stat(`Invoiced in ${m.invoices.year}`, cashText(Number(m.invoices.net_eur) || 0), plural(m.invoices.issued || 0, "invoice")) : "",
  ].filter(Boolean).join("");
  put(el, `<h2>EMM</h2>${chart}${stats ? `<div class="mstats">${stats}</div>` : ""}${!chart && !stats ? `<p class="empty">No EMM summary yet</p>` : ""}`);
}

/* ---------- folded: backups, tickets, archived ---------- */
function fold(el, html) { const was = el.open; put(el, html); el.open = was; }
function backups(d) {
  const b = d.backups, now = Date.now() / 1000;
  const el = $("#backups");
  el.hidden = !b;
  if (!b) return;
  const maxH = Number(b.max_hours) || 26;
  const items = [
    ...(b.snapshots || []).map((s) => {
      const t = new Date(String(s.at || "").replace(" ", "T")).getTime();
      const h = Number.isFinite(t) ? Math.max(0, (now - t / 1000) / 3600) : 99;
      return { label: "Snapshot " + String(s.repo || "").replace("restic-", ""), h, ok: s.ok };
    }),
    ...(b.jobs || []).map((j) => ({ label: j.label || j.name || "", h: j.last ? Math.max(0, (now - j.last) / 3600) : 99, ok: j.ok })),
  ];
  const bad = items.filter((x) => !x.ok || x.h > maxH).length;
  const state = (x) => !x.ok ? "bad" : x.h > maxH ? "warn" : "ok";
  const STATE = { ok: { label: "OK", icon: "check" }, warn: { label: "Stale", icon: "clock" }, bad: { label: "Failed", icon: "warn" } };
  const row = (x) => {
    const st = state(x), m = STATE[st];
    return `<li class="bk ${st}"><span class="bktile ${st}" aria-hidden="true">${svg(m.icon)}</span><span class="bkbody"><span class="bkname" title="${esc(x.label)}">${esc(x.label)}</span><span class="bkmeta"><span class="bkstate ${st}">${m.label}</span><span class="bkage">${Math.round(x.h)} h ago</span></span></span></li>`;
  };
  fold(el, `<summary><span class="fic ${bad ? "bad" : "ok"}">${svg(bad ? "warn" : "shield")}</span><span class="ftitle">Backups</span><span class="fmeta">${bad ? plural(bad, "problem") : "OK"}</span><span class="fchev">${svg("chevdown")}</span></summary>
    <div class="foldbody"><ul class="backuplist">${items.map(row).join("")}</ul></div>`);
}
function tickets(d) {
  const show = has("tickets");
  const el = $("#tickets");
  el.hidden = !show;
  if (!show) return;
  const LABEL = d.ui.labels || {};
  const list = d.tickets?.for_you || [];
  const by = {};
  for (const t of list) { const key = LABEL[t.label] || t.label || "Other"; (by[key] ||= []).push(t); }
  const body = Object.entries(by).map(([k, xs]) => `<div class="tgroup"><h3>${esc(k)} <span class="count">${xs.length}</span></h3><ul class="tl">${xs.map((x) => {
    const title = esc(x.title_en || x.title);
    const linkHtml = x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${title}</a>` : `<span class="aname">${title}</span>`;
    return `<li>${linkHtml}<small>${esc(String(x.repo || "").split("/")[1] || x.repo || "")} #${esc(x.n)}</small></li>`;
  }).join("")}</ul></div>`).join("");
  fold(el, `<summary><span class="fic">${svg("check")}</span><span class="ftitle">Tickets to decide</span><span class="fmeta">${list.length}</span><span class="fchev">${svg("chevdown")}</span></summary><div class="foldbody">${body || `<p class="empty">No ticket waiting for a decision</p>`}</div>`);
}
function archived(d) {
  const list = d.archived || [];
  const el = $("#archived");
  el.hidden = !list.length;
  if (!list.length) return;
  fold(el, `<summary><span class="fic">${svg("moon")}</span><span class="ftitle">Archived</span><span class="fmeta">${list.length}</span><span class="fchev">${svg("chevdown")}</span></summary><div class="foldbody"><ul class="tl">${list.map((a) => `<li><span class="aname">${esc(a.name)}</span>${a.summary ? `<span class="asum">${esc(a.summary)}</span>` : ""}</li>`).join("")}</ul></div>`);
}

/* ---------- detail dialog ---------- */
const dlg = $("#detail");
function show(act) {
  const [kind, id] = act.split(/:(.*)/), d = S;
  let html = "";
  if (kind === "place") {
    const p = place(id);
    if (!p) return;
    const sess = (d.sessions || []).filter((s) => s.place === id);
    const sites = (d.sites || []).filter((s) => s.place === id);
    const ci = (d.ci || []).filter((c) => c.place === id);
    const mine = (d.routines || []).filter((r) => r.place === id).sort((a, c) => Number(!!c.failed) - Number(!!a.failed) || Number(!!c.running) - Number(!!a.running));
    const [st, word, more] = health(p);
    const say = { down: "Down: " + (p.down || []).join(", "), warn: "Up, but " + (more || word), unwatched: "Nothing watches this place yet (no Uptime Kuma check)", on: "Healthy" }[st];
    const links = [p.url ? { label: "Open", url: p.url } : null, ...(p.links || []).filter((l) => l.url && l.url !== p.url)].filter(Boolean);
    const sessHtml = sess.length ? `<ul class="dlist">${sess.map((s) => `<li>${dot(s.state === "idle" ? "idle" : s.state === "working" ? "ok" : "warn")}<span>${esc(s.title_en || s.title)}</span><small>${esc({ asks: "asks you", blocked: "blocked", working: "working", idle: "idle" }[s.state] || s.state || "")}, ${esc(machineName(s.machine))}, ${esc(ago(s.idle_s || 0))} ago</small></li>`).join("")}</ul>` : `<p class="k">None</p>`;
    const mineHtml = mine.length ? `<ul class="dlist">${mine.map((r) => {
      const rst = r.paused ? "idle" : r.failed ? "down" : r.running ? "run" : "";
      const detail = r.running ? "running" : r.failed ? "failed " + since(r.last) : r.paused ? "paused" : r.when && !/[*]|\.\./.test(r.when) ? r.when : r.next ? "next " + at(r.next) : since(r.last);
      return `<li>${dot(rst)}<span>${esc(routineName(r))}</span><small>${esc(detail)}</small>${r.about ? `<span class="about">${esc(r.about)}</span>` : ""}</li>`;
    }).join("")}</ul>` : `<p class="k">None</p>`;
    const ciHtml = ci.length ? `<p class="k">CI: ${ci.map((c) => `<a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(String(c.repo || "").split("/")[1] || c.repo || "")} ${c.conclusion === "success" ? "passed" : esc(c.conclusion || c.status || "")}</a>`).join(", ")}</p>` : "";
    html = `<div class="dh">${tile(placeIcon(p), st, "lg")}<div><h2 id="detailTitle">${esc(p.name)}</h2><p class="k">${esc(say)}</p></div></div>
      ${p.summary ? `<p class="dsum">${esc(p.summary)}</p>` : ""}
      ${links.length ? `<div class="links">${links.map((l) => `<a class="btn" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label || l.url)}${svg("ext")}<span class="sr-only">Opens in a new tab</span></a>`).join("")}</div>` : ""}
      ${sites.length ? `<h3>Watched by Kuma <span class="count">${sites.length}</span></h3><ul class="dlist">${sites.map((s) => `<li>${dot(s.up ? "ok" : "down")}<span>${esc(s.name)}</span><small>${s.up ? (s.ping != null ? esc(s.ping) + " ms" : "up") : esc(s.msg || "down")}</small></li>`).join("")}</ul>` : ""}
      <h3>Agent sessions <span class="count">${sess.length}</span></h3>${sessHtml}
      <h3>Routines <span class="count">${mine.length}</span></h3>${mineHtml}
      <h3>GitHub</h3><p>${esc(plural(p.tickets || 0, "open ticket"))}</p>${ciHtml}`;
  } else if (kind === "session") {
    const s = (d.sessions || []).find((x) => x.id === id);
    if (!s) return;
    const machine = machineName(s.machine);
    const what = {
      asks: `It asked you a question and waits for the answer: open that terminal on ${machine}.`,
      blocked: `A tool call has had no result for more than 10 min: probably a permission prompt in that terminal on ${machine}.`,
      working: "Working.",
      idle: "Idle: it finished its turn, was stopped or hit a usage limit. Nothing waits for you.",
    }[s.state] || "";
    const st = s.state === "idle" ? "idle" : s.state === "working" ? "ok" : "warn";
    html = `<div class="dh">${tile(placeIcon(place(s.place)), st, "lg")}<div><h2 id="detailTitle">${esc(s.title_en || s.title)}</h2></div></div>${what ? `<p>${esc(what)}</p>` : ""}
      <dl class="kv"><dt>Place</dt><dd>${esc(placeName(s.place))}</dd><dt>Machine</dt><dd>${esc(machine)}</dd><dt>Folder</dt><dd><code>${esc(s.cwd || "")}</code></dd><dt>Last activity</dt><dd>${esc(ago(s.idle_s || 0))} ago</dd><dt>Session</dt><dd><code>${esc(s.id)}</code></dd></dl>`;
  } else if (kind === "routine") {
    const r = (d.routines || []).find((x) => x.name === id);
    if (!r) return;
    const stateTxt = `${r.failed ? "Last run failed" : r.running ? "Running now" : r.paused ? "Paused" : "Last run OK"}${r.error ? ": " + r.error : ""}`;
    const links = S.ui.links.routines ? `<div class="links"><a class="btn" href="${esc(S.ui.links.routines)}" target="_blank" rel="noopener">Open Routines${svg("ext")}<span class="sr-only">Opens in a new tab</span></a></div>` : "";
    html = `<h2 id="detailTitle">${esc(routineName(r))}</h2>${r.title ? `<p class="k"><code>${esc(r.name)}</code></p>` : ""}${r.about ? `<p>${esc(r.about)}</p>` : ""}<p>${esc(stateTxt)}</p>
      <dl class="kv"><dt>Place</dt><dd>${esc(placeName(r.place))}</dd>${r.last ? `<dt>Last run ended</dt><dd>${esc(at(r.last))}</dd>` : ""}${r.next ? `<dt>Next run</dt><dd>${esc(at(r.next))}</dd>` : ""}</dl>${links}
      ${r.name.startsWith("hermes:") ? "" : `<p class="k">Logs: <code>journalctl --user -u ${esc(r.name)}</code></p>`}`;
  } else return;
  if (!html) return;
  open = act;
  const full = `<button class="iconbtn close" type="button" aria-label="Close" title="Close">${svg("x")}</button><div class="dscroll">${html}</div>`;
  if (dlg.open && dlg.dataset.html === full) return;
  const sc = dlg.querySelector(".dscroll"), top = sc ? sc.scrollTop : 0, hadFocus = dlg.open && dlg.contains(document.activeElement);
  dlg.innerHTML = full;
  dlg.dataset.html = full;
  const nsc = dlg.querySelector(".dscroll");
  if (nsc) nsc.scrollTop = top;
  dlg.querySelector(".close").addEventListener("click", () => dlg.close());
  if (!dlg.open) dlg.showModal();
  else if (hadFocus) dlg.querySelector(".close").focus();
}
dlg.addEventListener("close", () => { open = null; dlg.dataset.html = ""; });
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
document.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-act]");
  if (b && !dlg.contains(b)) show(b.dataset.act);
});

/* ---------- data ---------- */
function fetchError() {
  const el = $("#loading");
  if (el) el.hidden = true;
  $("#sky").className = "status err";
  put($("#wic"), svg("warn"));
  $("#say").textContent = "Cannot read the state";
  $("#sub").textContent = "The hub did not answer. Retrying every 10 seconds.";
  $("#setup").hidden = true;
  $("#retry").hidden = false;
}
async function refresh() {
  if (retrying) return;
  retrying = true;
  const btn = $("#retry");
  if (btn) btn.disabled = true;
  let d;
  try {
    const r = await fetch("state.json", { cache: "no-store" });
    if (!r.ok) throw new Error(String(r.status));
    d = await r.json();
  } catch {
    retrying = false;
    if (btn) btn.disabled = false;
    fetchError();
    return;
  }
  retrying = false;
  if (btn) btn.disabled = false;
  S = d;
  const rows = needList(d);
  $("#loading").hidden = true;
  sky(d, rows); now(d); places(d); week(d); machines(d); ai(d); money(d); backups(d); tickets(d); archived(d);
  if (open && dlg.open) show(open);
  document.body.dataset.ready = "1";
}
$("#retry").addEventListener("click", () => { refresh(); });
put($("#wic"), svg("cloud"));
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, POLL);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); syncMotion(); });

/* Pause infinite CSS animations when hidden, unfocused, or idle (60 s). */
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
