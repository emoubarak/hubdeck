// Shown in the hub (iframe): class « in-hub » and the hub's theme (null = follow the system), never saved here.
if (window.top !== window) {
  const root = document.documentElement;
  root.classList.add("in-hub");
  addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.hub !== "theme") return;
    if (e.data.theme === "light" || e.data.theme === "dark") root.dataset.theme = e.data.theme; else delete root.dataset.theme;
  });
  parent.postMessage({hub: "ready"}, location.origin);
}
