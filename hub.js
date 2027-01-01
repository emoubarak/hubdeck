import {APPS, GROUPS, START} from "./apps.js";
import {layout, flatten, startApp, originOf, readyApp, isExternal, routeApp, routeUrl, touchOpen, loadWorkspace,
  saveWorkspace, closeWorkspace} from "./bar.js";

const $ = (s) => document.querySelector(s);
const list = $("#apps"), stage = $("#stage"), loading = $("#loading"), tip = document.createElement("div");
const drawer = $("#drawer"), moreBtn = $("#more"), tabs = $("#tabs"), tools = $(".tools");
tip.className = "hubtip"; tip.setAttribute("aria-hidden", "true"); document.body.append(tip);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} },
};
// One iframe per app, made on the first click and kept: switching never reloads an app (terminals, sessions survive).
const frames = new Map();
let current = null;
const recent = []; // open apps, most recently shown first (background ones lazy, without an iframe)
// Lets each app use the clipboard (terminal copy and paste), the microphone (dictation), the camera and full screen.
const ALLOW = "clipboard-read; clipboard-write; fullscreen; microphone; camera; autoplay; display-capture; screen-wake-lock";

// Phone: the bar stays hidden behind the arrow strip until tapped, and hides again once an app is chosen; the pin keeps
// it on screen (remembered on this device).
const phone = matchMedia("(max-width:600px)"), root = document.documentElement, grip = $("#grip"), pin = $("#pin");
function showBar(on) {
  root.classList.toggle("baropen", on); grip.setAttribute("aria-expanded", String(on));
}
function pinBar(on) {
  root.classList.toggle("barpin", on); pin.setAttribute("aria-pressed", String(on));
  pin.title = on ? "Hide the bar" : "Keep the bar on screen"; pin.setAttribute("aria-label", pin.title);
}
pinBar(store.get("hub.barpin") === "1");
grip.addEventListener("click", () => showBar(true));
$("#scrim").addEventListener("click", () => showBar(false));
pin.addEventListener("click", () => {
  const on = !root.classList.contains("barpin");
  store.set("hub.barpin", on ? "1" : null); pinBar(on); showBar(false);
});

let plan = layout(APPS, GROUPS);
const byId = (id) => APPS.find((x) => x.id === id);
const entryOf = (id) => plan.bar.find((e) => e.apps.some((a) => a.id === id));
// a tabbed entry opens on the tab seen last, framed ones first: an external tab opens apart, from its own tab
const preferred = (e) => e.apps.find((a) => a.id === store.get(`hub.${e.id}`) && !isExternal(a)) || e.apps.find((a) => !isExternal(a)) || e.apps[0];
const tabEntry = (id) => plan.bar.find((e) => e.tabbed && e.id === id);

// Monochrome Lucide-style line icons (1.6px stroke) for rail entries; keeps the chrome calm and uniform.
const APP_ICONS = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/>',
  dashboard: '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
  "issue-triage": '<circle cx="12" cy="12" r="9"/><path d="M12 8v4l2.5 2.5"/>',
  inference: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4"/>',
  content: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16"/>',
  browsie: '<circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  routines: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/><path d="M12 7v5l3 2"/>',
  phone: '<rect x="6" y="2" width="12" height="20" rx="2"/><line x1="12" y1="18" x2="12.01" y2="18"/>',
  services: '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><circle cx="7" cy="7" r=".8"/><circle cx="7" cy="17" r=".8"/>',
  camera: '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
  "guitar-tuner": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  mashup: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  emm: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/>',
  inventory: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
  social: '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>',
  "llm-bot": '<rect x="3" y="8" width="18" height="12" rx="3"/><path d="M12 8V4M8 4h8"/><circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/>',
  "private-browser-agents": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  t3: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  harness: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
  "liens-recherche": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  default: '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="12" cy="12" r="2"/>',
};

function iconSvg(id, fallbackIcon) {
  const key = APP_ICONS[id] ? id : (APP_ICONS[fallbackIcon] ? fallbackIcon : "default");
  return `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${APP_ICONS[key]}</svg>`;
}

function link(id, name, icon, external = false) {
  const el = document.createElement("a");
  el.className = "app"; el.href = `#${id}`; el.dataset.id = id;
  el.setAttribute("aria-label", external ? `${name} (opens in a new window)` : name);
  el.innerHTML = `${iconSvg(id, icon)}<span class="lbl"></span><span class="open" hidden title="Open in the hub"></span>`;
  el.querySelector(".lbl").textContent = name;
  if (external) {
    const ext = document.createElement("span");
    ext.className = "ext"; ext.setAttribute("aria-hidden", "true");
    ext.innerHTML = '<svg viewBox="0 0 24 24"><path d="M7 17 17 7M9 7h8v8"/></svg>';
    el.append(ext);
  }
  return el;
}
// a click on the entry already showing closes it (frees its RAM); a click on another switches.
// Phone: a tap never closes, a long press does (a finger lands on the wrong icon too easily).
function wire(el, apps, pick) {
  el.addEventListener("click", (e) => {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey || e.shiftKey) { popout(pick()); return; }
    if (isExternal(pick())) { if (drawer.open) drawer.close(); popout(pick()); return; }
    const open = apps.some((a) => a.id === current && frames.has(a.id));
    if (drawer.open) drawer.close();
    if (!open) show(pick().id); else if (!phone.matches) close(apps.map((a) => a.id));
    showBar(false);
  });
  el.addEventListener("contextmenu", (e) => {
    if (!phone.matches) return;
    e.preventDefault();
    const shut = () => {
      const gone = apps.filter((a) => recent.includes(a.id));
      if (!gone.length) return;
      close(gone.map((a) => a.id)); say(`${el.getAttribute("aria-label")} closed`);
    };
    if (dragged) pressed = shut; else shut();   // the same press may become a drag: decided when it ends
  });
  el.addEventListener("auxclick", (e) => { if (e.button === 1) { e.preventDefault(); popout(pick()); } });
  el.addEventListener("mouseenter", () => { if (!dragged) showTip(el); });
  el.addEventListener("mouseleave", hideTip);
  el.addEventListener("focus", () => showTip(el));
  el.addEventListener("blur", hideTip);
}
for (const e of plan.bar) {
  const li = document.createElement("li"), el = link(e.id, e.name, e.icon, e.apps.length === 1 && isExternal(e.apps[0]));
  li.dataset.entry = e.id; wire(el, e.apps, () => preferred(e));
  li.append(el); list.append(li);
}
for (const g of plan.more) {
  const h = document.createElement("h2"), ul = document.createElement("ul");
  h.textContent = g.title; ul.className = "apps"; ul.dataset.group = g.group; ul.setAttribute("aria-label", g.title);
  for (const a of g.apps) {
    const li = document.createElement("li"), el = link(a.id, a.name, a.id, isExternal(a));
    li.dataset.entry = a.id; wire(el, [a], () => a);
    li.append(el); ul.append(li);
  }
  $("#groups").append(h, ul);
}
if (plan.more.length) moreBtn.classList.add("has");
for (const e of plan.bar.filter((x) => x.tabbed)) {
  for (const a of e.apps) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "tab"; b.dataset.tab = a.id; b.dataset.group = e.id; b.textContent = a.name;
    b.addEventListener("click", () => show(a.id));
    tabs.append(b);
  }
}

// Alt+N follows the bar, "More" included.
const barItems = () => [...list.querySelectorAll(".app"), ...(plan.more.length ? [moreBtn] : [])];
function setTips() {
  for (const [i, el] of barItems().entries()) el.dataset.tip = `${el.getAttribute("aria-label")}${i < 9 ? `  ·  Alt+${i + 1}` : ""}`;
}
setTips();
function openMore() { hideTip(); if (!drawer.open) drawer.showModal(); }
moreBtn.addEventListener("click", openMore);
moreBtn.addEventListener("mouseenter", () => showTip(moreBtn));
moreBtn.addEventListener("mouseleave", hideTip);
drawer.addEventListener("click", (e) => { if (e.target === drawer) drawer.close(); });   // the backdrop
drawer.addEventListener("close", () => showBar(false));

// Phone: Reload, Own window and Theme do not fit beside the apps: they go in "More" (when there is one).
function placeTools() {
  (phone.matches && plan.more.length ? $("#drawerTools") : $(".rail")).append(tools);
}
phone.addEventListener("change", placeTools);
placeTools();
tools.addEventListener("click", () => { if (drawer.open) drawer.close(); });

// Drag an app to reorder the bar, or a group of "More"; the server rewrites the instance's apps.json.
let dragged = null, before = "", pressed = null;   // pressed: what a long press does if nothing was moved
const ids = (ul) => [...ul.children].map((li) => li.dataset.entry);
const order = () => flatten(ids(list), Object.fromEntries([...document.querySelectorAll("#groups ul")].map((ul) => [ul.dataset.group, ids(ul)])), plan);
function sortable(ul) {
  ul.addEventListener("dragstart", (e) => {
    const li = e.target.closest("li"); if (!li) return;
    dragged = li; before = order().join(); hideTip();
    e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", li.dataset.entry);
    requestAnimationFrame(() => li.classList.add("dragging"));
  });
  ul.addEventListener("dragover", (e) => {
    if (!dragged || dragged.parentNode !== ul) return;   // an app stays in its group
    e.preventDefault(); e.dataTransfer.dropEffect = "move";
    const li = e.target.closest("li"); if (!li || li === dragged) return;
    const r = li.getBoundingClientRect(), row = getComputedStyle(ul).flexDirection === "row";
    const after = row ? e.clientX > r.left + r.width / 2 : e.clientY > r.top + r.height / 2;
    li[after ? "after" : "before"](dragged);
  });
  ul.addEventListener("drop", (e) => { if (dragged) e.preventDefault(); });
  ul.addEventListener("dragend", () => {
    if (!dragged) return;
    dragged.classList.remove("dragging"); dragged = null;
    const press = pressed; pressed = null;
    const next = order(); if (next.join() === before) { press?.(); return; }
    APPS.sort((a, b) => next.indexOf(a.id) - next.indexOf(b.id)); plan = layout(APPS, GROUPS); setTips();
    saveOrder(next);
  });
}
document.querySelectorAll("ul.apps").forEach(sortable);

const toast = document.createElement("div");
toast.className = "hubtoast"; toast.setAttribute("role", "status"); document.body.append(toast);
function say(text, bad) {
  toast.textContent = text; toast.classList.toggle("bad", !!bad); toast.classList.add("on");
  clearTimeout(say.t); say.t = setTimeout(() => toast.classList.remove("on"), bad ? 6000 : 2500);
}
async function saveOrder(ids) {
  say("Saving order…");
  try {
    const r = await fetch("apps/order", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({order: ids})});
    const t = r.ok ? (await r.json()).status : `error ${r.status}: ${await r.text()}`;
    const fine = ["saved", "committed", "pushed", "unchanged"].includes(t);
    say(t === "pushed" ? "Order saved and pushed" : fine ? "Order saved" : `Order saved, ${t}`, !fine);
  } catch { say("Order not saved: hub unreachable", true); }
}

function showTip(el) {
  if (document.documentElement.classList.contains("wide") || phone.matches || drawer.open) return;
  const r = el.getBoundingClientRect();
  tip.textContent = el.dataset.tip;
  tip.style.top = `${r.top + r.height / 2 - 14}px`;
  tip.classList.add("on");
}
function hideTip() { tip.classList.remove("on"); }

// open dots and the highlighted entry, in the bar and in "More"
function mark() {
  root.classList.toggle("noapp", !current);   // nothing to show behind: the bar stays
  const inMore = (id) => plan.more.some((g) => g.apps.some((a) => a.id === id));
  for (const el of document.querySelectorAll(".app[data-id]")) {
    const mine = tabEntry(el.dataset.id)?.apps.map((a) => a.id) || [el.dataset.id];
    el.querySelector(".open").hidden = !mine.some((id) => recent.includes(id));
    if (mine.includes(current)) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
  }
  moreBtn.querySelector(".open").hidden = !recent.some(inMore);
  if (current && inMore(current)) moreBtn.setAttribute("aria-current", "page"); else moreBtn.removeAttribute("aria-current");
  const entry = current ? entryOf(current) : null, tabbed = !!entry?.tabbed;
  tabs.hidden = !tabbed; stage.classList.toggle("tabbed", tabbed);
  if (tabbed) tabs.setAttribute("aria-label", entry.name);
  for (const b of tabs.children) { b.hidden = b.dataset.group !== entry?.id; b.setAttribute("aria-current", b.dataset.tab === current ? "page" : "false"); }
}

// The hub's theme, followed by every app that listens (null = follow the system).
function sendTheme(f, a) { f.contentWindow?.postMessage({hub: "theme", theme: store.get("hub.theme")}, originOf(a.url)); }
addEventListener("message", (e) => {
  const a = readyApp(e, frames, APPS);
  if (a) { sendTheme(frames.get(a.id), a); return; }
  const routed = routeApp(e, frames, APPS);
  if (routed) store.set(`hub.route.${routed.id}`, e.data.route);
});

function show(id) {
  const group = tabEntry(id);
  const a = group ? preferred(group) : byId(id) || byId(startApp("", APPS, GROUPS, START));
  if (isExternal(a)) {   // forbids framing (#1): own window instead of a blank frame; the framed app stays as it was
    popout(a);
    history.replaceState(null, "", current ? `#${current}` : location.pathname + location.search);
    return;
  }
  let f = frames.get(a.id);
  if (!f) {
    f = document.createElement("iframe");
    f.title = a.name; f.allow = ALLOW; f.src = routeUrl(a, store.get(`hub.route.${a.id}`)) || a.url;
    f.dataset.id = a.id;
    f.addEventListener("load", () => {
      f.dataset.loaded = "1";
      if (f.src !== "about:blank") sendTheme(f, a);
      if (current === a.id) { loading.hidden = true; if (a.focus) f.focus(); }
    });
    frames.set(a.id, f); stage.append(f);
  }
  for (const [k, fr] of frames) fr.hidden = k !== a.id;
  if (a.focus) f.focus();   // an app played with the keyboard gets the keys without a click first
  current = a.id;
  if (entryOf(a.id)?.tabbed) store.set(`hub.${a.group}`, a.id);
  recent.splice(0, recent.length, ...touchOpen(recent, a.id));
  saveWorkspace(store, recent, current);
  loading.hidden = f.dataset.loaded === "1";
  $("#loadingText").textContent = `Loading ${a.name}…`;
  mark();
  document.title = `${a.name} · Hub`;
  if (location.hash !== `#${a.id}`) history.replaceState(null, "", `#${a.id}`);
}

// Removes the iframes (the browser frees the pages), then shows the last app still open, else an empty stage.
function close(gone) {
  for (const id of gone) {
    const f = frames.get(id);
    if (f) { f.src = "about:blank"; f.remove(); frames.delete(id); }
  }
  recent.splice(0, recent.length, ...closeWorkspace(store, recent, gone));
  if (recent.length) { show(recent[0]); return; }
  current = null; loading.hidden = true; mark();
  document.title = "Hub";
  history.replaceState(null, "", location.pathname + location.search);
}

function popout(a) { window.open(a.url, "_blank", "noopener"); }

$("#reload").addEventListener("click", () => {
  const f = frames.get(current); if (!f) return;
  const a = byId(current);
  f.dataset.loaded = ""; loading.hidden = false; f.src = "about:blank"; setTimeout(() => { f.src = a.url; }, 0);
});
$("#popout").addEventListener("click", () => { const a = byId(current); if (a) popout(a); });

const THEMES = [null, "light", "dark"];
function applyTheme(t) {
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  $("#themeLabel").textContent = `Theme: ${t || "auto"}`;
  $("#theme").title = `Theme: ${t || "auto"} (click to change)`;
}
applyTheme(store.get("hub.theme"));
$("#theme").addEventListener("click", () => {
  const t = THEMES[(THEMES.indexOf(store.get("hub.theme")) + 1) % THEMES.length];
  store.set("hub.theme", t); applyTheme(t);
  for (const [id, f] of frames) if (f.dataset.loaded === "1") sendTheme(f, byId(id));
});

// Compact icon rail by default (hub.wide = "1" expands names).
function applyWide(on) {
  document.documentElement.classList.toggle("wide", on);
  const b = $("#wide"); b.setAttribute("aria-pressed", String(on));
  b.title = on ? "Hide names" : "Show names"; b.setAttribute("aria-label", b.title);
  b.querySelector("span").textContent = b.title;
}
applyWide(store.get("hub.wide") === "1");
$("#wide").addEventListener("click", () => {
  const on = !document.documentElement.classList.contains("wide");
  store.set("hub.wide", on ? "1" : null); applyWide(on); hideTip();
});

// Alt+1..9: the entries of the bar, "More" included (while the hub itself has the focus, not inside an app).
addEventListener("keydown", (e) => {
  if (e.key === "Escape") showBar(false);
  if (!e.altKey || e.ctrlKey || e.metaKey) return;
  const el = barItems()[Number(e.key) - 1];
  if (!el) return;
  e.preventDefault();
  if (el === moreBtn) { openMore(); return; }
  if (drawer.open) drawer.close();
  show(el.dataset.id);
});
addEventListener("hashchange", () => { if (location.hash.length > 1) show(location.hash.slice(1)); });

const workspace = loadWorkspace(store, APPS, GROUPS, location.hash.slice(1), START);
recent.push(...workspace.open);
show(workspace.current);
