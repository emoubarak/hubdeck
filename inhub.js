// Shown in the hub (iframe): class « in-hub », the hub's theme (null = follow the system), and the current route
// so the hub can reopen this page at the same place after a reload; never saved here.
if (window.top !== window) {
  const root = document.documentElement;
  root.classList.add("in-hub");
  const tell = (data) => parent.postMessage(data, "*");
  const report = () => tell({hub: "route", route: location.pathname + location.search + location.hash});
  addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.hub !== "theme") return;
    if (e.data.theme === "light" || e.data.theme === "dark") root.dataset.theme = e.data.theme; else delete root.dataset.theme;
  });
  addEventListener("hashchange", report);
  addEventListener("popstate", report);
  // SPAs change the path through the history API without firing hashchange/popstate
  const hist = globalThis.history;
  for (const name of ["pushState", "replaceState"]) {
    const orig = hist?.[name];
    if (typeof orig !== "function") continue;
    hist[name] = function (...args) {
      const result = orig.apply(this, args);
      report();
      return result;
    };
  }
  tell({hub: "ready"});
  report();
}
