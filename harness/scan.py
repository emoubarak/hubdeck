"""Reads the Claude Code harness of this machine (global and per project) and the pi agent's for /harness/. Read only.

Only names, counts and one-line summaries leave this file: never an env value, a hook command, an MCP address or header.
"""
import datetime
import json
import os
import pathlib
import re
import socket
import subprocess

import config
from harness import db, uses

HOME = pathlib.Path.home()
CFG = config.section("harness")
CLAUDE = config.path(os.environ.get("CLAUDE_CONFIG_DIR") or CFG.get("claude_dir")) or HOME / ".claude"
PI = config.path(os.environ.get("PI_CODING_AGENT_DIR") or CFG.get("pi_dir")) or HOME / ".pi/agent"
REPOS = config.path(CFG.get("repos_dir")) or HOME / "repos"   # <owner>/<repo> under it
CATALOGUE = config.path(CFG.get("catalogue"))   # optional JSON of hand-written skill summaries
INVENTORY = config.path(CFG.get("inventory_dir"))   # optional <owner>--<repo>.json project sheets
TIERS = set(CFG.get("third_party_owners") or [])   # clones of other people's projects


def enabled():
    return "harness" in config.CONFIG and not config.DEMO
SAUTE = {"node_modules", "worktrees", "venv", "__pycache__"}


class Reader:
    """One scan: what could not be read is reported on the page, never dropped silently."""

    def __init__(self):
        self.errors = []

    def read_json(self, f):
        try:
            d = json.loads(f.read_text())
            if isinstance(d, dict):
                return d
            self.errors.append(str(f).replace(str(HOME), "~"))
        except (FileNotFoundError, NotADirectoryError):
            pass
        except (OSError, ValueError):
            self.errors.append(str(f).replace(str(HOME), "~"))
        return {}

    def listing(self, d):
        try:
            return sorted(d.iterdir())
        except (FileNotFoundError, NotADirectoryError):
            return []
        except OSError:
            self.errors.append(str(d).replace(str(HOME), "~"))
            return []

    def skills(self, d):
        return [p.name for p in self.listing(d) if not p.name.startswith(".") and (p / "SKILL.md").is_file()]

    def md(self, d):
        return [p.stem for p in self.listing(d) if p.suffix == ".md" and p.is_file()]

    def hooks(self, declared):
        """[{event, name, matcher}], without the command itself."""
        out = []
        for ev, groups in (declared if isinstance(declared, dict) else {}).items():
            for g in groups or []:
                for h in g.get("hooks") or []:
                    e = {"event": ev, "name": hook_name(h), "matcher": g.get("matcher") or ""}
                    if e not in out:
                        out.append(e)
        return out


def hook_name(h):
    full = " ".join([h.get("command") or ""] + [str(a) for a in h.get("args") or []])
    m = re.findall(r"([\w-]+)\.(?:py|sh|js|mjs|ts)\b", full)
    if m:
        return m[-1]
    word = re.match(r"[\w-]+", h.get("command") or "")
    return word.group(0) if word else h.get("type") or "hook"


def line_count(f):
    try:
        return len(f.read_text(errors="replace").splitlines())
    except OSError:
        return 0


def memory_count(reader, folder):
    d = CLAUDE / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(folder)) / "memory"
    return sum(1 for p in reader.listing(d) if p.suffix == ".md" and p.name != "MEMORY.md")


def global_(reader, summary_of):
    s = reader.read_json(CLAUDE / "settings.json")
    enabled_map = s.get("enabledPlugins") or {}
    installed = reader.read_json(CLAUDE / "plugins/installed_plugins.json").get("plugins") or {}
    hooks = [dict(h, source="") for h in reader.hooks(s.get("hooks"))]
    hooks += [dict(h, source="") for h in reader.hooks(reader.read_json(CLAUDE / "settings.local.json").get("hooks")) if dict(h, source="") not in hooks]
    plugins, mcp = [], [{"name": n, "source": "global"} for n in sorted(reader.read_json(HOME / ".claude.json").get("mcpServers") or {})]
    for cle in sorted(set(enabled_map) | set(installed)):
        nom, _, origin = cle.partition("@")
        install = next((i for i in installed.get(cle) or [] if i.get("scope") == "user"), None)
        on = bool(enabled_map.get(cle))
        p = {"name": nom, "source": origin, "on": on, "skills": [], "hooks": [], "mcp": [], "agents": [], "commands": []}
        if install:
            r = pathlib.Path(install.get("installPath") or "/nonexistent")
            p.update(skills=reader.skills(r / "skills"), agents=reader.md(r / "agents"), commands=reader.md(r / "commands"),
                     hooks=reader.hooks(reader.read_json(r / "hooks/hooks.json").get("hooks")),
                     mcp=sorted(reader.read_json(r / ".mcp.json").get("mcpServers") or {}))
        if on:
            hooks += [dict(h, source=nom) for h in p["hooks"]]
            mcp += [{"name": n, "source": f"plugin {nom}"} for n in p["mcp"]]
        p["skills"] = [{"name": n, "summary": summary_of("skills", n, f"plugin {nom}", r / "skills" / n / "SKILL.md")} for n in p["skills"]] if install else []
        p["hooks"] = len(p["hooks"])
        p["summary"] = summary_of("plugins", nom)
        plugins.append(p)
    skills = [{"name": n, "summary": summary_of("skills", n, "", CLAUDE / "skills" / n / "SKILL.md")} for n in reader.skills(CLAUDE / "skills")]
    for m in mcp:
        m["summary"] = summary_of("mcp", m["name"])
    for h in hooks:
        h["summary"] = summary_of("hooks", h["name"], f"plugin {h['source']}" if h["source"] else "", CLAUDE / "hooks" / f"{h['name']}.py")
    return {
        "skills": skills, "hooks": hooks, "plugins": plugins, "mcp": mcp,
        "connectors": [{"name": n, "summary": summary_of("connectors", n)} for n in sorted(x.removeprefix("claude.ai ") for x in reader.read_json(HOME / ".claude.json").get("claudeAiMcpEverConnected") or [])],
        "agents": [{"name": n, "summary": summary_of("agents", n, "", CLAUDE / "agents" / f"{n}.md")} for n in reader.md(CLAUDE / "agents")],
        "commands": [{"name": n, "summary": summary_of("commands", n, "", CLAUDE / "commands" / f"{n}.md")} for n in reader.md(CLAUDE / "commands")],
        "rules": [{"name": n, "summary": summary_of("rules", n, "", CLAUDE / "rules" / f"{n}.md")} for n in reader.md(CLAUDE / "rules")],
        "claude_md": line_count(CLAUDE / "CLAUDE.md"),
        "settings": [[k, str(v)] for k, v in (("Model", s.get("model")), ("Effort", s.get("effortLevel")),
                     ("Advisor", s.get("advisorModel")), ("Output style", s.get("outputStyle")),
                     ("Default permissions", (s.get("permissions") or {}).get("defaultMode"))) if v],
    }


def first_line(f):
    """First comment line of a script (what an extension says about itself), no code."""
    try:
        for l in f.read_text(errors="replace").splitlines()[:12]:
            m = re.match(r"\s*(?://|#)\s*(.+)", l)
            if m and not m.group(1).startswith("!"):
                return m.group(1).strip()[:160]
    except OSError:
        pass
    return ""


def pi(reader, summary_of):
    """The pi coding agent of this machine: names, counts and one-line summaries only (no URL, no key)."""
    s, m, t = reader.read_json(PI / "settings.json"), reader.read_json(PI / "models.json"), reader.read_json(PI / "trust.json")
    skills, seen = [], set()
    for e in s.get("skills") or []:
        f = pathlib.Path(e.lstrip("+-!"))
        f = f if f.name == "SKILL.md" else f / "SKILL.md"
        if e.startswith("!") or f.parent.name in seen or not f.is_file():
            continue
        seen.add(f.parent.name)
        skills.append({"name": f.parent.name, "summary": summary_of("skills", f.parent.name, "", f)})
    ext = []
    for f in reader.listing(PI / "extensions"):
        if f.suffix in (".ts", ".js") and (f.is_file() or f.is_symlink()):
            en, fr = (CFG.get("extensions") or {}).get(f.stem) or ((first_line(f),) * 2)
            ext.append({"name": f.stem, "summary": {"en": en, "fr": fr, "short": {"en": en, "fr": fr}} if en else None})
    modeles = [{"name": mo.get("id") or "?", "provider": p, "ctx": mo.get("contextWindow")}
               for p, v in sorted((m.get("providers") or {}).items()) for mo in v.get("models") or []]
    return {
        "present": PI.is_dir(), "skills": skills, "extensions": ext, "models": modeles,
        "trusted": [{"name": k.replace(str(HOME), "~"), "on": bool(v)} for k, v in sorted(t.items())],
        "claude_md": line_count(PI / "CLAUDE.md"),
        "settings": [[k, str(v)] for k, v in (("Provider", s.get("defaultProvider")), ("Model", s.get("defaultModel")),
                     ("Thinking", s.get("defaultThinkingLevel"))) if v],
    }


def claude_folder(reader, d, prefix, owner, summary_of, p):
    c = d / ".claude"
    if d != HOME:   # never the global folder again
        for n in reader.skills(c / "skills"):
            p["skills"].append({"name": prefix + n, "summary": summary_of("skills", n, owner, c / "skills" / n / "SKILL.md")})
        for kind in ("agents", "commands", "rules"):
            p[kind] += [{"name": prefix + n, "summary": summary_of(kind, n, owner, c / kind / f"{n}.md")} for n in reader.md(c / kind)]
        for nom in ("settings.json", "settings.local.json"):
            s = reader.read_json(c / nom)
            for h in reader.hooks(s.get("hooks")):
                e = dict(h, name=prefix + h["name"], summary=summary_of("hooks", h["name"], owner, c / "hooks" / f"{h['name']}.py"))
                if e not in p["hooks"]:
                    p["hooks"].append(e)
            for n, v in (s.get("enabledPlugins") or {}).items():
                if not any(x["name"] == n.partition("@")[0] for x in p["plugins"]):
                    p["plugins"].append({"name": n.partition("@")[0], "on": bool(v)})
    p["mcp"] += [{"name": prefix + n} for n in sorted(reader.read_json(d / ".mcp.json").get("mcpServers") or {})]
    for f in (d / "CLAUDE.md", c / "CLAUDE.md", d / "CLAUDE.local.md"):
        if f.is_file():
            p["claude_md"].append({"name": str(f.relative_to(p["_d"])), "lines": line_count(f)})
    p["memories"] += memory_count(reader, d)


def project(reader, d, owner, summary_of, local_mcp, deep=True):
    nom = f"{owner}/{d.name}" if owner else "~/repos"
    p = {"name": d.name if owner else "~/repos", "owner": owner, "third_party": owner in TIERS, "_d": d, "skills": [], "agents": [],
         "commands": [], "rules": [], "hooks": [], "plugins": [], "mcp": [], "claude_md": [], "memories": 0}
    claude_folder(reader, d, "", nom, summary_of, p)
    p["mcp"] += [{"name": n} for n in sorted(local_mcp.get(str(d)) or {})]
    if deep:
        for sub in reader.listing(d):
            if sub.is_dir() and not sub.is_symlink() and not sub.name.startswith(".") and sub.name not in SAUTE:
                claude_folder(reader, sub, sub.name + "/", nom, summary_of, p)
                p["mcp"] += [{"name": f"{sub.name}/{n}"} for n in sorted(local_mcp.get(str(sub)) or {})]
    p.pop("_d")
    return p


def set_uses(counter, g, projects):
    for x in g["skills"]:
        x["uses"] = counter.of(x["name"])
    for p in g["plugins"]:
        for x in p["skills"]:
            x["uses"] = counter.of(f"{p['name']}:{x['name']}")
    # a name that exists in several places: a project's own skill counts only the sessions of that project
    own_skills = [(p, x, REPOS / p["owner"] / p["name"] / x["name"].rpartition("/")[0], x["name"].split("/")[-1])
             for p in projects for x in p["skills"]]
    places_seen = {}   # a linked copy of a skill is the same skill, not a namesake
    for x in g["skills"]:
        places_seen.setdefault(x["name"], set()).add((CLAUDE / "skills" / x["name"]).resolve())
    for p, x, d, nom in own_skills:
        places_seen.setdefault(nom, set()).add((d / ".claude/skills" / nom).resolve())
    for p, x, d, nom in own_skills:
        # several skills of that name: only the sessions of this project; and nothing older than the project itself
        x["uses"] = counter.of(nom, d if len(places_seen[nom]) > 1 or p["third_party"] else None, born(REPOS / p["owner"] / p["name"]))


BORN = {}


def born(repo):
    """Date of the first commit, kept while the server runs."""
    if repo not in BORN:
        try:
            r = subprocess.run(["git", "-C", str(repo), "log", "--max-parents=0", "--format=%as"], capture_output=True, text=True, timeout=5)
            BORN[repo] = min(r.stdout.split(), default="")
        except (OSError, subprocess.TimeoutExpired):
            return ""
    return BORN[repo]


def scan(missing_items=False):
    if config.DEMO:
        return json.loads((config.ENGINE / "demo" / "harness.json").read_text())
    if not enabled():
        return {"off": True}
    reader = Reader()
    missing, base, counter = {}, {}, None
    try:
        c = db.connect()
        try:
            if CATALOGUE:
                db.import_catalogue(c, CATALOGUE)
            base = db.all_rows(c)
            counter = uses.Counter(c, (reader.read_json(CATALOGUE) if CATALOGUE else {}).get("alias") or {})
        finally:
            c.close()
    except (OSError, ValueError, db.sqlite3.Error):
        reader.errors.append("summaries database")

    def summary_of(kind, nom, espace="", fichier=""):
        # the global summary also serves the owner's project skills, not a plugin's or a third party's namesake
        foreign = espace.startswith("plugin ") or espace.split("/")[0] in TIERS
        r = base.get((kind, espace, nom)) or (None if foreign else base.get((kind, "", nom)))
        if not r or not r["done"]:
            found = (kind, "", nom) if r and (kind, espace, nom) not in base else (kind, espace, nom)
            missing[found] = str(fichier)
        return r

    local_mcp = {k: v.get("mcpServers") for k, v in (reader.read_json(HOME / ".claude.json").get("projects") or {}).items() if isinstance(v, dict)}
    g = global_(reader, summary_of)
    pi_ = pi(reader, summary_of)
    projects = [project(reader, REPOS, "", summary_of, local_mcp, deep=False)]
    for owner in reader.listing(REPOS):
        if not owner.is_dir() or owner.is_symlink() or owner.name.startswith(".") or owner.name.endswith(".git"):
            continue
        for d in reader.listing(owner):
            if d.is_dir() and not d.is_symlink() and not d.name.startswith("."):
                projects.append(project(reader, d, owner.name, summary_of, local_mcp))
    genres = ("skills", "agents", "commands", "rules", "hooks", "plugins", "mcp", "claude_md", "memories")
    with_setup = [p for p in projects if any(p[g] for g in genres)]
    for p in with_setup:
        for x in p["plugins"] + p["mcp"]:
            x["summary"] = summary_of("plugins" if x in p["plugins"] else "mcp", x["name"])
        sheet = INVENTORY / f"{p['owner']}--{p['name']}.json" if INVENTORY else None
        p["summary"] = summary_of("projects", p["name"], p["owner"], sheet if sheet and sheet.is_file() else REPOS / p["owner"] / p["name"] / "README.md")
    if counter:
        set_uses(counter, g, with_setup)
    return {"languages": CFG.get("languages") or ["en"], "machine": socket.gethostname(), "read": datetime.datetime.now().strftime("%H:%M"), "global": g, "pi": pi_,
            "uses": {"machines": counter.machines, "since": counter.since} if counter and counter.since else None,
            "projects": with_setup, "bare": len(projects) - len(with_setup), "errors": sorted(set(reader.errors)),
            **({"missing": [{"kind": k, "space": e, "name": n, "file": f} for (k, e, n), f in missing.items()]} if missing_items else {})}


if __name__ == "__main__":
    print(json.dumps(scan(), indent=1))
