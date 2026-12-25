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

// an app's address may be relative to the hub ("/overview/")
export const originOf = (url) => new URL(url, globalThis.location?.href || "http://localhost/").origin;

// the app whose iframe sent {hub:"ready"}: a known frame, from the origin of its own address
export function readyApp(event, frames, apps) {
  if (event.data?.hub !== "ready") return null;
  for (const [id, f] of frames) {
    if (f.contentWindow !== event.source) continue;
    const a = apps.find((x) => x.id === id);
    return a && originOf(a.url) === event.origin ? a : null;
  }
  return null;
}
