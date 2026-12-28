/* Pure formatters of the Overview page: kept free of DOM so tests can import them. */

export const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const ago = (s) => s < 90 ? `${s}s` : s < 5400 ? `${Math.round(s / 60)} min` : s < 172800 ? `${Math.round(s / 3600)} h` : `${Math.round(s / 86400)} days`;
export const since = (t) => t ? ago(Math.max(0, Math.round(Date.now() / 1000 - t))) + " ago" : "never";
export const at = (t) => t ? new Date(t * 1000).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
export const month = (ym, f = "short") => new Date(ym + "-15").toLocaleDateString("en-GB", { month: f });
export const shortDate = (iso) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
export const eur = (n, currency = "$") => Math.round(n).toLocaleString("en-GB") + " " + currency;
export const gb = (b) => (b / 2 ** 30).toFixed(b > 10 * 2 ** 30 ? 0 : 1);
export const pct = (a, b) => Math.round(a / b * 100);
export const tone = (p) => p > 90 ? "bad" : p > 75 ? "warn" : "";
