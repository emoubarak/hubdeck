// The hub's bar, without the DOM: which app goes in the bar, under one entry with tabs, or in the "More" drawer
// (the `group` of an app, described by the instance's groups), the order saved after a drag, the app to open first,
// and which iframe asked for the theme.

// groups: [{id, title, kind: "tabs" | "drawer", icon?}]; an app whose group is not listed stays in the bar.
// bar: [{id, name, icon, apps, tabbed}] (a tabs group is one entry, where its first app is); more: [{group, title, apps}]
export function layout(apps, groups = []) {
  const bar = [], more = groups.filter((g) => g.kind === "drawer").map((g) => ({group: g.id, title: g.title, apps: []}));
  for (const a of apps) {
    const g = groups.find((x) => x.id === a.group);
    const drawer = g?.kind === "drawer" && more.find((x) => x.group === g.id);
    if (drawer) { drawer.apps.push(a); continue; }
    if (g?.kind === "tabs") {
      let e = bar.find((x) => x.id === g.id);
      if (!e) bar.push(e = {id: g.id, name: g.title, icon: g.icon || g.id, apps: [], tabbed: true});
      e.apps.push(a); continue;
    }
    bar.push({id: a.id, name: a.name, icon: a.icon || a.id, apps: [a], tabbed: false});
  }
  return {bar, more: more.filter((x) => x.apps.length)};
}

// every app id in the order to save: the bar (an entry carries its apps), then the drawer, group by group
export function flatten(barIds, moreIds, {bar, more}) {
  const inBar = barIds.flatMap((id) => bar.find((e) => e.id === id).apps.map((a) => a.id));
  return [...inBar, ...more.flatMap((g) => moreIds[g.group] || g.apps.map((a) => a.id))];
}

// an app that forbids framing ("external": true in apps.json) opens in its own window, never in a frame
export const isExternal = (a) => a?.external === true;

// the address wins (#id, #group), else the start app, else the first one;
// an external app is never the start: opening a window on page load is blocked, so the first framable app shows
export function startApp(hash, apps, groups = [], start = "overview") {
  if (groups.some((g) => g.id === hash && g.kind === "tabs") && apps.some((a) => a.group === hash && !isExternal(a))) return hash;
  const framable = apps.filter((a) => !isExternal(a));
  const pick = framable.find((a) => a.id === hash) || framable.find((a) => a.id === start) || framable[0] || apps[0];
  return pick.id;
}

// the app to restore on load: an explicit valid #hash wins, else the saved last app if still framed, else startApp
export function restoredApp(hash, saved, apps, groups = [], start = "overview") {
  if (hash) return startApp(hash, apps, groups, start);
  const framable = apps.filter((a) => !isExternal(a));
  const isSaved = framable.some((a) => a.id === saved)
    || groups.some((g) => g.id === saved && g.kind === "tabs" && apps.some((a) => a.group === g.id && !isExternal(a)));
  return isSaved ? saved : startApp("", apps, groups, start);
}

// the saved open-app list, newest first: unknown, removed and external ids are dropped
export function parseOpen(raw, apps) {
  let ids = [];
  try { const v = JSON.parse(raw); if (Array.isArray(v)) ids = v; } catch {}
  const known = new Set(apps.filter((a) => !isExternal(a)).map((a) => a.id));
  return [...new Set(ids.filter((id) => typeof id === "string" && known.has(id)))];
}

// Per-device workspace state in localStorage, through a store ({get, set}): the last active app and the
// open apps (newest first), restored on load and normalized so removed, external or unknown ids do not stick.
export function loadWorkspace(store, apps, groups = [], start = "overview", hash = "") {
  const open = parseOpen(store.get("hub.open"), apps);
  const rawOpen = open.length ? JSON.stringify(open) : null;
  if (store.get("hub.open") !== rawOpen) store.set("hub.open", rawOpen);
  const current = restoredApp(hash, store.get("hub.current"), apps, groups, start);
  if (store.get("hub.current") !== current) store.set("hub.current", current);
  return {current, open};
}

// Switching to an app saves it as last active and moves it first in the open list.
export function touchOpen(store, id, open) {
  const next = [id, ...open.filter((x) => x !== id)];
  store.set("hub.current", id);
  store.set("hub.open", JSON.stringify(next));
  return next;
}

// Closing apps drops them from the open list and forgets their saved routes at once;
// the next open app (if any) becomes current.
export function closeWorkspace(store, gone, open) {
  for (const id of gone) store.set(`hub.route.${id}`, null);
  const next = open.filter((x) => !gone.includes(x));
  store.set("hub.open", next.length ? JSON.stringify(next) : null);
  store.set("hub.current", next.length ? next[0] : null);
  return next;
}

// Save the route an embedded app reported ({hub:"route"}); only a known frame from the app's own origin counts.
export function recordRoute(store, event, frames, apps) {
  const hit = routeApp(event, frames, apps);
  if (hit) store.set(`hub.route.${hit.id}`, hit.route);
  return hit;
}

// an embedded app's route ("/path?q#hash" or "#hash") resolved under its own address, same origin only
export function routeUrl(url, route) {
  if (typeof route !== "string" || !(route.startsWith("/") || route.startsWith("#"))) return url;
  try {
    const base = new URL(url, globalThis.location?.href || "http://localhost/");
    const next = new URL(route, base);
    return next.origin === base.origin ? next.href : url;
  } catch { return url; }
}

// the route an embedded app reports via inhub.js: {hub:"route", route} or {hub:"route", path, hash}
export function routeFrom(data) {
  if (data?.hub !== "route") return null;
  const route = typeof data.route === "string" ? data.route
    : typeof data.path === "string" ? `${data.path}${typeof data.hash === "string" ? data.hash : ""}`
    : typeof data.hash === "string" ? data.hash : null;
  return route && (route.startsWith("/") || route.startsWith("#")) ? route : null;
}

// an app's address may be relative to the hub ("/overview/")
export const originOf = (url) => new URL(url, globalThis.location?.href || "http://localhost/").origin;

// the app whose iframe sent the message: a known frame, from the origin of its own address
function sourceApp(event, frames, apps) {
  for (const [id, f] of frames) {
    if (f.contentWindow !== event.source) continue;
    const a = apps.find((x) => x.id === id);
    return a && originOf(a.url) === event.origin ? a : null;
  }
  return null;
}

// the app whose iframe sent {hub:"ready"}
export function readyApp(event, frames, apps) {
  return event.data?.hub === "ready" ? sourceApp(event, frames, apps) : null;
}

// the app whose iframe reported its current route {hub:"route"}
export function routeApp(event, frames, apps) {
  const route = routeFrom(event.data);
  if (!route) return null;
  const a = sourceApp(event, frames, apps);
  return a ? {id: a.id, route} : null;
}
