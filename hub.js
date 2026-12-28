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

let plan = layout(APPS, GROUPS);
const byId = (id) => APPS.find((x) => x.id === id);
const entryOf = (id) => plan.bar.find((e) => e.apps.some((a) => a.id === id));
// a tabbed entry opens on the tab seen last, framed ones first: an external tab opens apart, from its own tab
const preferred = (e) => e.apps.find((a) => a.id === store.get(`hub.${e.id}`) && !isExternal(a)) || e.apps.find((a) => !isExternal(a)) || e.apps[0];
const tabEntry = (id) => plan.bar.find((e) => e.tabbed && e.id === id);

function link(id, name, icon, external = false) {
  const el = document.createElement("a");
  el.className = "app"; el.href = `#${id}`; el.dataset.id = id;
  el.setAttribute("aria-label", external ? `${name} (opens in a new window)` : name);
  el.innerHTML = `<img src="icons/${icon}.png" alt="" width="36" height="36"><span class="lbl"></span><span class="open" hidden title="Open in the hub"></span>`;
  el.querySelector(".lbl").textContent = name;
  if (external) {
    const ext = document.createElement("span");
    ext.className = "ext"; ext.setAttribute("aria-hidden", "true"); ext.textContent = "↗";
    el.append(ext);
  }
  return el;
}
// a click on the entry already showing closes it (frees its RAM); a click on another switches
function wire(el, apps, pick) {
  el.addEventListener("click", (e) => {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey || e.shiftKey) { popout(pick()); return; }
    if (isExternal(pick())) { if (drawer.open) drawer.close(); popout(pick()); return; }
    const open = apps.some((a) => a.id === current && frames.has(a.id));
    if (drawer.open) drawer.close();
    if (open) close(apps.map((a) => a.id)); else show(pick().id);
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

// Phone: Reload, Own window and Theme do not fit beside the apps: they go in "More" (when there is one).
const phone = matchMedia("(max-width:600px)");
function placeTools() {
  (phone.matches && plan.more.length ? $("#drawerTools") : $(".rail")).append(tools);
}
phone.addEventListener("change", placeTools);
placeTools();
tools.addEventListener("click", () => { if (drawer.open) drawer.close(); });

// Drag an app to reorder the bar, or a group of "More"; the server rewrites the instance's apps.json.
let dragged = null, before = "";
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
    const next = order(); if (next.join() === before) return;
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

// Names are shown unless hidden (hub.wide = "0").
function applyWide(on) {
  document.documentElement.classList.toggle("wide", on);
  const b = $("#wide"); b.setAttribute("aria-pressed", String(on));
  b.title = on ? "Hide names" : "Show names"; b.setAttribute("aria-label", b.title);
  b.querySelector("span").textContent = b.title;
}
applyWide(store.get("hub.wide") !== "0");
$("#wide").addEventListener("click", () => {
  const on = !document.documentElement.classList.contains("wide");
  store.set("hub.wide", on ? null : "0"); applyWide(on); hideTip();
});

// Alt+1..9: the entries of the bar, "More" included (while the hub itself has the focus, not inside an app).
addEventListener("keydown", (e) => {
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
