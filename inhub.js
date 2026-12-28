// Shown in the hub (iframe): class « in-hub », the hub's theme (null = follow the system), and the current route
// (reported through postMessage so the hub can reopen this exact view after a refresh). Never saved here.
if (window.top !== window) {
  const root = document.documentElement;
  root.classList.add("in-hub");
  addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.hub !== "theme") return;
    if (e.data.theme === "light" || e.data.theme === "dark") root.dataset.theme = e.data.theme; else delete root.dataset.theme;
  });
  // "*" reaches the hub whatever its origin; the hub checks the message source and the app's origin.
  const sendRoute = () => parent.postMessage({hub: "route", route: location.pathname + location.search + location.hash}, "*");
  for (const name of ["pushState", "replaceState"]) {
    const original = history[name];
    if (typeof original !== "function") continue;
    history[name] = function (...args) {
      const result = original.apply(this, args);
      sendRoute();
      return result;
    };
  }
  addEventListener("hashchange", sendRoute);
  addEventListener("popstate", sendRoute);
  parent.postMessage({hub: "ready"}, "*");
  sendRoute();
}
