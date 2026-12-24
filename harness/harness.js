const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const main = $("#main"), nav = $("#nav"), q = $("#q");
const store = {get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch {} }};
let D = null, L = store.get("harness.lang") === "fr" ? "fr" : "en";
let order = store.get("harness.order") === "az" ? "az" : "used", hookBy = store.get("harness.hooks") === "when" ? "when" : "why";
const tr = (en, fr) => (L === "fr" ? fr : en);
const t2 = (pair) => tr(pair[0], pair[1]);

// kind: [label, what it is, colour class, icon]
const I = {
  skills: "M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.300l6-.7z", hooks: "M13 2L5 13h6l-1 9 9-12h-6z",
  plugins: "M9 3v5M15 3v5M6 8h12v4a6 6 0 0 1-12 0zM12 18v3", mcp: "M9 15l6-6M8 11l-2 2a3.500 3.500 0 0 0 5 5l2-2M16 13l2-2a3.500 3.500 0 0 0-5-5l-2 2",
  connectors: "M7 18a4.500 4.500 0 0 1-.5-9A6 6 0 0 1 18 8.500 4.800 4.800 0 0 1 17.500 18z", agents: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  rules: "M5 4h11l3 3v13H5zM9 10h6M9 14h6", commands: "M5 7l5 5-5 5M13 17h6", claude_md: "M6 3h9l4 4v14H6zM14 3v5h5", memories: "M6 4h12v17l-6-4-6 4z",
  video: "M4 6h11v12H4zM15 10l5-3v10l-5-3z", design: "M12 3a9 9 0 1 0 0 18c2 0 1.500-2 1-3s0-2 1.500-2H18a3 3 0 0 0 3-3c0-5-4-10-9-10zM8 10h.01M12 7.500h.01M16 10h.01",
  web: "M3 5h18v14H3zM3 9h18M6 7h.01", marketing: "M4 10v4h3l8 5V5l-8 5zM18 9a4 4 0 0 1 0 6", research: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l5 5",
  sales: "M4 8h16v11H4zM9 8V5h6v3M4 13h16", docs: "M6 3h9l4 4v14H6zM9 12h7M9 16h7", dev: "M8 8l-4 4 4 4M16 8l4 4-4 4M13 5l-2 14",
  ai: "M12 3v4M7 7h10v10H7zM4 10h3M4 14h3M17 10h3M17 14h3M10 17v4M14 17v4", life: "M5 5h14v15H5zM5 10h14M9 3v4M15 3v4", money: "M12 3v18M16 7c-1-1.500-7-2-7 1.500S16 12 16 15.500 9 18.500 8 16.500",
  extensions: "M9 3v5M15 3v5M6 8h12v4a6 6 0 0 1-12 0zM12 18v3", models: "M12 3v4M7 7h10v10H7zM4 10h3M4 14h3M17 10h3M17 14h3M10 17v4M14 17v4", trusted: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4",
  other: "M6 12h.01M12 12h.01M18 12h.01", guard: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z", remind: "M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 21h4",
  memory: "M20 12a8 8 0 1 1-2.400-5.700M20 4v4.500h-4.500", finish: "M4 12l5 5L20 6", save: "M12 4v12M7 11l5 5 5-5M5 20h14", when: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
};
const ico = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${I[k] || I.other}"/></svg>`;
const KINDS = {
  skills: [["Skills", "Skills"], ["Know-how Claude loads when a task needs it", "Savoir-faire que Claude charge quand la tâche le demande"], "c-blue"],
  hooks: [["Hooks", "Hooks"], ["Scripts that run by themselves at set moments", "Scripts qui se lancent tout seuls à des moments précis"], "c-orange"],
  plugins: [["Plugins", "Plugins"], ["Ready-made packs of skills and hooks", "Packs tout prêts de skills et de hooks"], "c-purple"],
  mcp: [["MCP servers", "Serveurs MCP"], ["Outside services Claude can act on", "Services extérieurs sur lesquels Claude peut agir"], "c-teal"],
  connectors: [["claude.ai connectors", "Connecteurs claude.ai"], ["Accounts linked on claude.ai (current state unknown here)", "Comptes reliés sur claude.ai (état actuel inconnu ici)"], "c-teal"],
  agents: [["Agents", "Agents"], ["Helpers Claude hands a job to", "Assistants à qui Claude confie un travail"], "c-pink"],
  commands: [["Commands", "Commandes"], ["Shortcuts typed with /", "Raccourcis tapés avec /"], "c-indigo"],
  rules: [["Rules", "Règles"], ["Instructions Claude follows", "Consignes que Claude suit"], "c-green"],
  claude_md: [["CLAUDE.md", "CLAUDE.md"], ["Main instructions, read every time", "Consignes principales, lues à chaque fois"], "c-green"],
  memories: [["Memories", "Mémoires"], ["Facts kept from past sessions", "Faits retenus des sessions passées"], "c-gray"],
  extensions: [["Extensions", "Extensions"], ["Scripts pi loads to change how it behaves", "Scripts que pi charge pour changer son comportement"], "c-orange"],
  models: [["Models", "Modèles"], ["The local models pi can talk to", "Les modèles locaux avec lesquels pi peut parler"], "c-teal"],
  trusted: [["Project trust", "Confiance des projets"], ["Folders where pi may load the project's own files", "Dossiers où pi peut charger les fichiers du projet"], "c-green"],
};
const PARTS = ["skills", "hooks", "plugins", "mcp", "agents", "commands", "rules"];
const CATS = {
  web: [["Sites and interfaces", "Sites et interfaces"], "c-blue"], marketing: [["Marketing and content", "Marketing et contenu"], "c-pink"], video: [["Video and sound", "Vidéo et son"], "c-red"],
  design: [["Images and identity", "Images et identité"], "c-purple"], research: [["Research and decisions", "Recherche et décisions"], "c-teal"], sales: [["Freelance and clients", "Freelance et clients"], "c-orange"],
  docs: [["Documents", "Documents"], "c-indigo"], dev: [["Code and issues", "Code et tickets"], "c-green"], ai: [["AI, web and tools", "IA, web et outils"], "c-cyan"],
  life: [["Admin and daily life", "Administratif et quotidien"], "c-yellow"], money: [["Accounting and money", "Compta et argent"], "c-yellow"], other: [["Other", "Autres"], "c-gray"],
};
const WHY = {
  guard: [["Safeguards", "Garde-fous"], "c-red"], remind: [["Reminders and advice", "Rappels et conseils"], "c-yellow"], memory: [["Memory and sync", "Mémoire et synchro"], "c-teal"],
  finish: [["End of work", "Fin de travail"], "c-green"], save: [["Savings", "Économies"], "c-blue"], other: [["Other", "Autres"], "c-gray"],
};
const EVENTS = {
  SessionStart: ["Session starts", "Une session démarre"], UserPromptSubmit: ["You send a message", "Tu envoies un message"], PreToolUse: ["Before an action", "Avant une action"],
  PermissionRequest: ["Claude asks permission", "Claude demande l'accord"], PostToolUse: ["After an action", "Après une action"], PostToolUseFailure: ["An action fails", "Une action échoue"],
  PostToolBatch: ["After a batch of actions", "Après un lot d'actions"], SubagentStop: ["A helper agent ends", "Un sous-agent finit"], PreCompact: ["Before the context is condensed", "Avant de condenser le contexte"],
  Notification: ["Claude notifies you", "Claude te notifie"], Stop: ["Claude finishes", "Claude a fini"], SessionEnd: ["Session ends", "La session se ferme"],
};
const when = (ev) => (EVENTS[ev] ? t2(EVENTS[ev]) : ev);
const pid = (p) => (p.owner ? `${p.owner}/${p.name}` : "repos");
// a hook script wired to several events counts once
const uniq = (hs) => [...new Map(hs.map((h) => [`${h.source || ""}/${h.name}`, h])).values()];
const count = (k, v) => (k === "memories" ? v : k === "hooks" ? uniq(v).length : k === "plugins" ? v.filter((x) => x.on).length : v.length);
const own = (p) => PARTS.reduce((n, k) => n + count(k, p[k]), 0);
const day = (d) => new Date(`${d}T12:00`).toLocaleDateString(L === "fr" ? "fr-FR" : "en-GB", {day: "numeric", month: "short", year: "numeric"});
const plain = (n, en, fr) => `${n} ${tr(en, fr)}${n > 1 ? "s" : ""}`;
const short = (x) => x.summary?.short?.[L] || "";
const long = (x) => x.summary?.[L] || tr("No summary yet.", "Pas encore de résumé.");
const used = (u) => {
  if (!u || !D.uses) return "";
  if (!u.n) return tr("No use counted.", "Aucune utilisation comptée.");
  return tr(`Used in ${plain(u.n, "session", "session")}, ${u.month} in the last 30 days. Last: ${day(u.last)}.`, `Utilisé dans ${plain(u.n, "session", "session")}, dont ${u.month} ces 30 derniers jours. Dernière fois : ${day(u.last)}.`);
};

// one line: name, what it is for, number on the right; a click unfolds the full text
const row = (x, {tag = "", say = [long(x)], off = false, sub = short(x)} = {}) =>
  `<li><button type="button" class="it${off ? " off" : ""}" aria-expanded="false"><span class="nm">${esc(x.name)}</span>${tag}<span class="ds">${esc(sub)}</span></button><div class="more" hidden>${say.filter(Boolean).map((s) => `<p>${esc(s)}</p>`).join("")}</div></li>`;
const card = (icon, color, title, n, rows, note = "") =>
  rows.length ? `<section class="cat ${color}"><header${note ? ` title="${esc(note)}"` : ""}><i>${ico(icon)}</i><h4>${esc(title)}</h4><b>${n}</b></header><ul>${rows.join("")}</ul></section>` : "";
const seg = (attr, cur, opts, label) => `<div class="seg" role="group" aria-label="${label}">${opts.map(([v, l]) => `<button type="button" data-${attr}="${v}" class="${v === cur ? "on" : ""}" aria-pressed="${v === cur}">${l}</button>`).join("")}</div>`;
const part = (k, n, tools, body) => `<section class="part" id="${k}"><div class="hd"><h3>${t2(KINDS[k][0])}<small>${n}</small></h3>${tools}</div><div class="cats">${body}</div></section>`;

const num = (x) => (D.uses && x.uses ? `<span class="nb${x.uses.n ? "" : " z"}" title="${esc(used(x.uses))}">${x.uses.n}</span>` : "");
const skillRow = (x) => row(x, {tag: num(x), say: [long(x), used(x.uses)]});
function skills(list, counted = true) {
  if (!list.length) return "";
  const by = {}, uses = (l) => l.reduce((n, x) => n + (x.uses?.n || 0), 0);
  for (const x of list) (by[CATS[x.summary?.cat] ? x.summary.cat : "other"] ||= []).push(x);
  const ranked = order === "used" && D.uses;
  for (const l of Object.values(by)) l.sort((a, b) => (ranked ? (b.uses?.n || 0) - (a.uses?.n || 0) : 0) || a.name.localeCompare(b.name));
  const keys = Object.keys(by).sort((a, b) => (a === "other") - (b === "other") || (ranked ? uses(by[b]) - uses(by[a]) : 0) || t2(CATS[a][0]).localeCompare(t2(CATS[b][0])));
  const note = D.uses && counted ? `${tr(`Number on the right: sessions that used it, on ${D.uses.machines.join(" and ")} since ${day(D.uses.since)}, automatic runs left out.`, `Nombre à droite : sessions qui l'ont utilisé, sur ${D.uses.machines.join(" et ")} depuis le ${day(D.uses.since)}, passes automatiques exclues.`)}` : "";
  return part("skills", list.length, D.uses ? seg("order", order, [["used", tr("Most used", "Plus utilisés")], ["az", tr("A to Z", "A à Z")]], tr("Order of the skills", "Ordre des skills")) : "",
    keys.map((k) => card(k, CATS[k][1], t2(CATS[k][0]), by[k].length, by[k].map(skillRow))).join("")) .replace("<h3>", `<h3${note ? ` title="${esc(note)}"` : ""}>`);
}
function hooks(hs) {
  if (!hs.length) return "";
  const one = (h, ev) => {
    const mine = hs.filter((x) => x.name === h.name && x.source === h.source), evs = [...new Set(mine.map((x) => x.event))];
    const on = [...new Set(mine.filter((x) => !ev || x.event === ev).flatMap((x) => x.matcher.split("|")))].filter(Boolean);
    return row(h, {tag: h.source ? `<span class="tg">${esc(h.source)}</span>` : "", say: [long(h), `${tr("Runs", "Se lance")}${tr("", " ")}: ${evs.map(when).join(", ")}.`, on.length ? `${tr("Only for", "Seulement pour")}${tr("", " ")}: ${on.join(", ")}.` : ""]});
  };
  let body;
  if (hookBy === "why") {
    const all = uniq(hs), k = (h) => (WHY[h.summary?.cat] ? h.summary.cat : "other");
    body = Object.keys(WHY).map((w) => { const l = all.filter((h) => k(h) === w); return card(w, WHY[w][1], t2(WHY[w][0]), l.length, l.map((h) => one(h))); }).join("");
  } else {
    const evs = [...new Set([...Object.keys(EVENTS), ...hs.map((h) => h.event)])];
    body = evs.map((ev) => { const l = uniq(hs.filter((h) => h.event === ev)); return card("when", "c-orange", when(ev), l.length, l.map((h) => one(h, ev))); }).join("");
  }
  return part("hooks", uniq(hs).length, seg("hooks", hookBy, [["why", tr("By purpose", "Par but")], ["when", tr("By moment", "Par moment")]], tr("Group the hooks", "Grouper les hooks")), body);
}
function plugRow(p) {
  const n = (v, en, fr) => (v ? [plain(v, en, fr)] : []);
  const has = p.skills ? [...n(p.skills.length, "skill", "skill"), ...n(p.hooks, "hook", "hook"), ...n(p.mcp.length, "MCP server", "serveur MCP").map((x) => (L === "fr" ? x.replace(/serveur MCPs/, "serveurs MCP") : x)), ...n(p.agents.length, "agent", "agent"), ...n(p.commands.length, "command", "commande")] : [];
  const say = [long(p), p.skills ? (has.length ? `${tr("Brings", "Apporte")} ${has.join(", ")}.` : tr("Contents not on this disk.", "Contenu absent de ce disque.")) : "",
    p.skills?.length ? `Skills${tr("", " ")}: ${p.skills.map((s) => (D.uses && s.uses ? `${s.name} (${s.uses.n})` : s.name)).join(", ")}.` : "", p.source ? `Source${tr("", " ")}: ${p.source}.` : ""];
  return row(p, {tag: `<span class="tg ${p.on ? "on" : ""}">${p.on ? tr("On", "Actif") : tr("Off", "Éteint")}</span>`, off: !p.on, say});
}
const simple = (k, list, f = (x) => row(x)) => card(k, `${KINDS[k][2]} k-${k}`, t2(KINDS[k][0]), list.length, list.map(f), t2(KINDS[k][1])).replace("<section", `<section id="${k}"`);
function rest(s) {
  const b = [simple("plugins", [...s.plugins].sort((a, c) => c.on - a.on), plugRow),
    simple("mcp", s.mcp, (m) => row(m, {say: [long(m), m.source ? tr(`Comes from: ${m.source}.`, `Vient de : ${m.source}.`) : ""]})),
    simple("connectors", s.connectors || []), simple("agents", s.agents), simple("commands", s.commands), simple("rules", s.rules),
    Array.isArray(s.claude_md) ? simple("claude_md", s.claude_md, (f) => row(f, {sub: plain(f.lines, "line", "ligne"), say: [t2(KINDS.claude_md[1])]})) : ""].join("");
  return b ? `<section class="part"><div class="hd"><h3>${tr("Everything else", "Tout le reste")}</h3></div><div class="cats">${b}</div></section>` : "";
}
const big = (list) => `<div class="kinds">${list.filter(([, n]) => n).map(([k, n, go = k]) => `<${go ? `a href="#" data-go="${go}"` : "div"} class="kind ${KINDS[k][2]}" title="${esc(t2(KINDS[k][1]))}"><i>${ico(k)}</i><b>${n}</b><strong>${t2(KINDS[k][0])}</strong></${go ? "a" : "div"}>`).join("")}</div>`;
const errors = () => (D.errors.length ? `<div class="warn">${tr("Could not read", "Illisible")}${tr("", " ")}: ${D.errors.map(esc).join(", ")}</div>` : "");

function viewGlobal() {
  const g = D.global, label = {"Default permissions": "Permissions par défaut", Model: "Modèle", Advisor: "Conseiller", "Output style": "Style de réponse"};
  return `<h2 title="${tr("What Claude has in every project.", "Ce que Claude a dans tous les projets.")}">Global</h2>${errors()}
  ${big([["skills", g.skills.length], ["hooks", uniq(g.hooks).length], ["plugins", count("plugins", g.plugins)], ["mcp", g.mcp.length], ["connectors", g.connectors.length], ["agents", g.agents.length], ["rules", g.rules.length]])}
  ${skills(g.skills)}${hooks(g.hooks)}${rest({...g, claude_md: [{name: "CLAUDE.md", lines: g.claude_md}]})}
  <div class="set">${g.settings.map(([k, v]) => `<span>${esc(tr(k, label[k] || k))} <b>${esc(v)}</b></span>`).join("")}</div>`;
}
function viewPi() {
  const p = D.pi, label = {Provider: "Fournisseur", Model: "Modèle", Thinking: "Réflexion"};
  const model = (m) => row(m, {tag: `<span class="tg">${esc(m.provider)}</span>`, sub: m.ctx ? `${Math.round(m.ctx / 1000)}k ${tr("tokens of context", "tokens de contexte")}` : "", say: [t2(KINDS.models[1])]});
  const trust = (x) => row(x, {tag: `<span class="tg ${x.on ? "on" : ""}">${x.on ? tr("Trusted", "De confiance") : tr("Not trusted", "Pas de confiance")}</span>`, off: !x.on, sub: "", say: [t2(KINDS.trusted[1])]});
  const rest_ = [simple("extensions", p.extensions), simple("models", p.models, model), simple("trusted", p.trusted, trust),
    p.claude_md ? simple("claude_md", [{name: "CLAUDE.md", lines: p.claude_md}], (f) => row(f, {sub: plain(f.lines, "line", "ligne"), say: [tr("pi's own short rules, not the Claude Code ones", "Les règles courtes de pi, pas celles de Claude Code")]})) : ""].join("");
  return `<h2 title="${tr("The harness of the pi coding agent, which runs on the local model. Lighter than Claude Code on purpose.", "Le harness de l'agent de code pi, qui tourne sur le modèle local. Volontairement plus léger que celui de Claude Code.")}">pi</h2>${errors()}
  ${big([["skills", p.skills.length], ["extensions", p.extensions.length], ["models", p.models.length], ["trusted", p.trusted.filter((x) => x.on).length]])}
  ${skills(p.skills, false)}<section class="part"><div class="hd"><h3>${tr("Everything else", "Tout le reste")}</h3></div><div class="cats">${rest_}</div></section>
  <div class="set">${p.settings.map(([k, v]) => `<span>${esc(tr(k, label[k] || k))} <b>${esc(v)}</b></span>`).join("")}</div>`;
}
const ONE = {skills: ["skill", "skill"], hooks: ["hook", "hook"], plugins: ["plugin", "plugin"], mcp: ["MCP server", "serveur MCP"], agents: ["agent", "agent"], commands: ["command", "commande"], rules: ["rule", "règle"], memories: ["memory", "mémoire"]};
const nth = (n, k) => `${n} ${n > 1 ? t2(KINDS[k][0]).replace(/^[A-Z](?=[a-zé])/, (c) => c.toLowerCase()) : t2(ONE[k])}`;
const badges = (p) => [...PARTS, "memories"].map((k) => { const n = count(k, p[k]); return n ? `<span class="bd ${KINDS[k][2]}"><i>${ico(k)}</i>${nth(n, k)}</span>` : ""; }).join("");
const proj = (p) => `<a class="pj" href="#${esc(pid(p))}"><strong>${esc(p.name)}</strong><span>${esc(short(p) || p.owner)}</span><div class="bds">${badges(p) || `<span class="bd c-green"><i>${ico("claude_md")}</i>CLAUDE.md</span>`}</div></a>`;
function viewProjects() {
  const mine = D.projects.filter((p) => !p.third_party), rich = mine.filter(own).sort((a, b) => own(b) - own(a)), notes = mine.filter((p) => !own(p)).sort((a, b) => b.memories - a.memories);
  return `<h2 title="${tr("What each project adds to the global setup.", "Ce que chaque projet ajoute au global.")}">${tr("All projects", "Tous les projets")}</h2>${errors()}
  <section class="part"><div class="hd"><h3>${tr("Own setup", "Réglages propres")}<small>${rich.length}</small></h3></div><div class="pjs">${rich.map(proj).join("")}</div></section>
  <section class="part"><div class="hd"><h3>${tr("Notes only", "Notes seulement")}<small>${notes.length}</small></h3></div><p class="note">${tr("Only a CLAUDE.md or memories.", "Seulement un CLAUDE.md ou des mémoires.")}${D.bare ? tr(` ${D.bare} more folders have nothing.`, ` ${D.bare} autres dossiers n'ont rien.`) : ""}</p><div class="pjs">${notes.map(proj).join("")}</div></section>`;
}
function viewProject(p) {
  return `<h2>${esc(p.name)}</h2><p class="sub">${esc(p.summary ? long(p) : p.owner)}</p>${errors()}
  ${big([...PARTS, "claude_md", "memories"].map((k) => [k, count(k, p[k]), k === "memories" ? "" : k]))}${skills(p.skills)}${hooks(p.hooks)}${rest(p)}`;
}
function viewSearch(t) {
  const hit = (x) => `${x.name} ${x.when || ""} ${x.summary ? `${x.summary.en} ${x.summary.fr} ${x.summary.short.en} ${x.summary.short.fr}` : ""} ${CATS[x.summary?.cat]?.[0].join(" ") || ""} ${WHY[x.summary?.cat]?.[0].join(" ") || ""}`.toLowerCase().includes(t);
  let out = "";
  const add = (where, hash, s) => {
    // a hook is also found by when it runs ("finishes", "Stop")
    const at = (h) => ({...h, when: s.hooks.filter((x) => x.name === h.name && x.source === h.source).map((x) => `${x.event} ${(EVENTS[x.event] || []).join(" ")}`).join(" ")});
    const cards = [...PARTS, "connectors", "extensions"].map((k) => { const l = ((k === "hooks" ? uniq(s[k]).map(at) : s[k]) || []).filter(hit); return card(k, KINDS[k][2], t2(KINDS[k][0]), l.length, l.map((x) => (k === "skills" ? skillRow(x) : k === "plugins" ? plugRow(x) : row(x)))); }).join("");
    if (cards) out += `<section class="part"><div class="hd"><h3><a href="#${esc(hash)}">${esc(where)}</a></h3></div><div class="cats">${cards}</div></section>`;
  };
  add("Global", "global", D.global);
  if (D.pi?.present) add("pi", "pi", {hooks: [], plugins: [], mcp: [], agents: [], commands: [], rules: [], ...D.pi});
  for (const p of [...D.projects].sort((a, b) => a.third_party - b.third_party)) add(pid(p) === "repos" ? "~/repos" : pid(p), pid(p), p);
  return `<h2>${tr("Search", "Recherche")}</h2>${out || `<div class="empty">${tr("Nothing matches.", "Aucun résultat.")}<button class="btn" type="button" id="clear">${tr("Clear the search", "Effacer la recherche")}</button></div>`}`;
}

function drawNav(cur) {
  const link = (h, l, n) => `<a href="#${esc(h)}" ${h === cur ? 'aria-current="page"' : ""}><span title="${esc(h)}">${esc(l)}</span>${n ? `<b>${n}</b>` : ""}</a>`;
  const mine = D.projects.filter((p) => !p.third_party), rich = mine.filter(own).sort((a, b) => own(b) - own(a)), notes = mine.filter((p) => !own(p)), tp = D.projects.filter((p) => p.third_party);
  const fold = (id, title, list) => (list.length ? `<details ${list.some((p) => pid(p) === cur) || nav.querySelector(`#${id}`)?.open ? "open" : ""} id="${id}"><summary>${title} (${list.length})</summary>${list.map((p) => link(pid(p), p.name, own(p))).join("")}</details>` : "");
  const top = nav.scrollTop;
  nav.innerHTML = link("global", "Global") + (D.pi?.present ? link("pi", "pi", D.pi.skills.length + D.pi.extensions.length) : "") + link("projects", tr("All projects", "Tous les projets"), mine.length) + `<h2>${tr("Own setup", "Réglages propres")}</h2>${rich.map((p) => link(pid(p), p.name, own(p))).join("")}`
    + fold("f-notes", tr("Notes only", "Notes seulement"), notes) + fold("f-tp", tr("Third-party clones", "Clones tiers"), tp);
  nav.scrollTop = top;
}
// cards go to the shortest column: no holes, order kept from left to right
function layout() {
  for (const g of main.querySelectorAll(".cats")) {
    const cards = [...g.querySelectorAll(".cat")].sort((a, b) => (a.dataset.i || 0) - (b.dataset.i || 0));
    if (!cards.length) continue;
    cards.forEach((c, i) => { c.dataset.i ||= i; });
    const n = Math.max(1, Math.min(cards.length, Math.floor((g.clientWidth + 14) / 314)));
    if (g.dataset.n === String(n)) continue;
    g.dataset.n = n;
    const cols = Array.from({length: n}, () => Object.assign(document.createElement("div"), {className: "col"}));
    // moments stay in order, left to right
    const open = cards.map((c) => c.querySelectorAll("li").length + 1.5), h = cols.map(() => 0);
    cards.forEach((c, i) => { const k = g.closest("#hooks") && hookBy === "when" ? i % n : h.indexOf(Math.min(...h)); cols[k].append(c); h[k] += open[i]; });
    g.replaceChildren(...cols);
  }
}
function draw() {
  if (!D) return;
  const h = decodeURIComponent(location.hash.slice(1)) || "global", t = q.value.trim().toLowerCase();
  const p = D.projects.find((x) => pid(x) === h), cur = p || h === "projects" || (h === "pi" && D.pi?.present) ? h : "global";
  drawNav(t ? "" : cur);
  main.innerHTML = t ? viewSearch(t) : p ? viewProject(p) : h === "projects" ? viewProjects() : cur === "pi" ? viewPi() : viewGlobal();
  layout();
  foldCards(!!t);
  main.scrollTop = 0;
}
// phone: each category is one line until tapped (all open while searching)
const narrow = matchMedia("(max-width:600px)"), opened = new Set();
const cardKey = (c) => `${location.hash}|${c.querySelector("h4").textContent}`;
function foldCards(searching) {
  for (const c of main.querySelectorAll(".cat")) {
    const head = c.querySelector("header"), open = searching || opened.has(cardKey(c));
    c.classList.toggle("open", open);
    if (narrow.matches && !searching) { head.setAttribute("role", "button"); head.tabIndex = 0; head.setAttribute("aria-expanded", String(open)); }
    else { head.removeAttribute("role"); head.removeAttribute("tabindex"); head.removeAttribute("aria-expanded"); }
  }
}
function foldToggle(head) {
  const c = head.closest(".cat"), on = c.classList.toggle("open");
  opened[on ? "add" : "delete"](cardKey(c));
  head.setAttribute("aria-expanded", String(on));
}
narrow.addEventListener("change", () => redraw());
main.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches("header[role=button]")) { e.preventDefault(); foldToggle(e.target); } });
// redraws in place: same scroll, same lines open
function redraw() {
  if (!D) return;
  const top = main.scrollTop, y = scrollY, id = (c) => `${c.closest(".part")?.id}|${c.closest(".cat").querySelector("i").innerHTML}|${c.querySelector(".nm").textContent}`;
  const open = new Set([...main.querySelectorAll('.it[aria-expanded="true"]')].map(id));
  draw();
  for (const c of main.querySelectorAll(".it")) if (open.has(id(c))) toggle(c);
  main.scrollTop = top; scrollTo(0, y);
}
function toggle(c) {
  const on = c.getAttribute("aria-expanded") !== "true";
  c.setAttribute("aria-expanded", String(on)); c.nextElementSibling.hidden = !on;
}
let status = ["", ""];
const say = (en, fr) => { status = [en, fr]; $("#read").textContent = t2(status); };
const ready = () => say(`${D.machine}, read at ${D.read}`, `${D.machine}, lu à ${D.read}`);
async function get(f) { const r = await fetch(f, {cache: "no-store"}); if (!r.ok) throw new Error(r.status); return r.json(); }
async function load() {
  const b = $("#refresh"); b.disabled = true; say("Reading…", "Lecture…");
  try {
    const d = await get("data.json"), first = !D;
    if (d.off) { $("#lang").closest(".lg").hidden = true; say("Off", "Off"); main.innerHTML = `<div class="empty">The Harness page is off. Add a [harness] table to config.toml.</div>`; b.disabled = false; return; }
    const fr = d.languages.includes("fr");
    $("#lang").closest(".lg").hidden = !fr;
    if (!fr && L !== "en") setLang("en");
    D = d; first ? draw() : redraw(); ready();
    // then the sessions since the last visit are counted (a few seconds), and the numbers update in place
    say("Counting uses…", "Comptage…");
    try { D = await get("fresh.json"); redraw(); ready(); } catch { say("Uses not updated", "Utilisations pas à jour"); }
  } catch {
    say("Not up to date", "Pas à jour");
    if (!D) main.innerHTML = `<div class="empty">${tr("The harness could not be read. Check that the hub is running.", "Impossible de lire le harness. Vérifie que le hub tourne.")}<button class="btn" type="button" id="retry">${tr("Retry", "Réessayer")}</button></div>`;
  }
  b.disabled = false;
}
function setLang(l) {
  L = l; store.set("harness.lang", l); document.documentElement.lang = l;
  for (const b of document.querySelectorAll("#lang button")) { b.classList.toggle("on", b.dataset.l === L); b.setAttribute("aria-pressed", String(b.dataset.l === L)); }
  q.placeholder = tr("Search everything", "Tout chercher"); $("#ql").textContent = q.placeholder;
  $("#refresh").textContent = tr("Refresh", "Actualiser"); $("#ll").textContent = tr("Language", "Langue");
  $("#read").textContent = t2(status);
  redraw();
}
main.addEventListener("click", (e) => {
  const c = e.target.closest(".it"), go = e.target.closest("[data-go]"), d = e.target.dataset;
  const head = e.target.closest("header[role=button]");
  if (head) foldToggle(head);
  else if (c) toggle(c);
  else if (go) { e.preventDefault(); document.getElementById(go.dataset.go)?.scrollIntoView({block: "start"}); }
  else if (d.order) { order = d.order; store.set("harness.order", order); redraw(); main.querySelector(`[data-order="${order}"]`)?.focus(); }
  else if (d.hooks) { hookBy = d.hooks; store.set("harness.hooks", hookBy); redraw(); main.querySelector(`[data-hooks="${hookBy}"]`)?.focus(); }
  else if (e.target.id === "clear") { q.value = ""; draw(); q.focus(); } else if (e.target.id === "retry") load();
});
const leaveSearch = (e) => { if (e.target.closest('a[href^="#"]:not([data-go])') && q.value) { q.value = ""; setTimeout(draw, 0); } };
nav.addEventListener("click", leaveSearch); main.addEventListener("click", leaveSearch);
q.addEventListener("input", draw);
q.addEventListener("keydown", (e) => { if (e.key === "Escape") { q.value = ""; draw(); } });
addEventListener("hashchange", draw);
new ResizeObserver(layout).observe(main);
addEventListener("storage", (e) => { if (e.key === "hub.theme") { if (e.newValue) document.documentElement.dataset.theme = e.newValue; else delete document.documentElement.dataset.theme; } });
$("#lang").addEventListener("click", (e) => { if (e.target.dataset.l) setLang(e.target.dataset.l); });
$("#refresh").addEventListener("click", load);
setLang(L);
load();
