"""Overview: the live state of everything you run, for overview/index.html (one call, cached 20 s).

Every data source is a table [overview.<name>] of the instance's config.toml; an absent table means the source is off:
no call is made, nothing is reported as unread and the page hides its section. docs/instance.md lists the keys.
Slow sources (ssh, CI, OpenRouter, money, routines) refresh in background threads, so a call never waits on them.
"""
import concurrent.futures
import datetime
import json
import os
import pathlib
import re
import shlex
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import config
import engine

try:
    from . import myday, sessions_scan
except ImportError:   # run as a script
    import myday
    import sessions_scan

OVERVIEW = config.section("overview")
SCAN = pathlib.Path(__file__).with_name("sessions_scan.py")


def cfg(name):
    return config.section("overview", name)


def on(name):
    """A source is on when its table exists, even empty."""
    return isinstance(OVERVIEW.get(name), dict)


PLACES = OVERVIEW.get("places") or []
# where a session or a routine that matches nothing lands
FALLBACK = OVERVIEW.get("fallback_place") or (PLACES[-1]["id"] if PLACES else "")
MACHINE_CFG = cfg("machines")
LOCAL = MACHINE_CFG.get("local") or socket.gethostname().split(".")[0].lower()
NEEDS_HUMAN = {"login", "captcha", "2fa", "a_valider", "bloque", "a_verifier"}

_cache = {"t": 0, "data": None}


def _run(cmd, timeout=8):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def _get(url, timeout=4):
    try:
        with urllib.request.urlopen(url, timeout=timeout, context=ssl.create_default_context()) as r:
            return json.load(r)
    except Exception:
        return None


def _http(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=4, context=ssl.create_default_context()) as r:
            return r.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500   # 401/403 = up, behind a login
    except Exception:
        return False


class _Bg:
    """a value refreshed in a background thread every `ttl` seconds; a call returns the last value at once"""
    def __init__(self, fn, ttl):
        self.fn, self.ttl, self.t, self.value, self.lock = fn, ttl, 0, None, threading.Lock()
        self.failed = False   # the last refresh raised: the value is old or absent

    def get(self):
        if time.time() - self.t > (min(self.ttl, 30) if self.failed else self.ttl) and self.lock.acquire(blocking=False):
            self.t = time.time()
            def go():
                try:
                    self.value = self.fn()
                    self.failed = False
                except Exception as e:   # keep the last good value
                    self.failed = True
                    print("overview:", self.fn.__name__, e)
                finally:
                    self.lock.release()
            threading.Thread(target=go, daemon=True).start()
        return self.value


# ---------- systemd ----------
def _units():
    try:
        items = json.loads(_run(["systemctl", "--user", "list-units", "--all", "--type=service", "--output=json"]) or "[]")
    except ValueError:
        items = []
    names = [u["unit"] for u in items if not u["unit"].startswith(("notify-failure@", "dbus-", "org.", "app-")) and len(u["unit"]) < 60]
    states = {}
    if names:
        cur = {}
        for line in _run(["systemctl", "--user", "show", *names, "-p", "Id,ActiveState,Result,ExecMainExitTimestamp"]).splitlines() + [""]:
            if not line.strip():
                if cur.get("Id"):
                    states[cur["Id"]] = cur
                cur = {}
                continue
            k, _, v = line.partition("=")
            cur[k] = v
    return states


def _timers():
    try:
        items = json.loads(_run(["systemctl", "--user", "list-timers", "--all", "--output=json"]) or "[]")
    except ValueError:
        return {}
    return {t["activates"]: int(t["next"] / 1e6) for t in items if t.get("next")}


def _epoch(stamp):
    """"Fri 2026-12-05 04:07:12 CET" → epoch seconds"""
    m = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", stamp or "")
    return int(datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp()) if m else None


def _owner(name, places):
    for p in places:
        if any(name.startswith(x) for x in p.get("routines", [])):
            return p["id"]
    return None


# ---------- slow sources (background) ----------
def _routines_app():
    d = _get(cfg("routines")["url"], timeout=10)
    if not d or "taches" not in d:
        raise RuntimeError("Routines did not answer")
    drafts = {}
    for x in d.get("brouillons") or []:
        if x.get("statut") == "a_valider" and not x.get("elsewhere"):
            g = drafts.setdefault(x.get("tache") or x.get("nom"), {"task": x.get("tache"), "name": x.get("nom") or x.get("tache"), "count": 0})
            g["count"] += 1
    return {"tasks": {t["id"]: {"title": t.get("nom"), "about": t.get("description"), "when": t.get("quand_texte"), "paused": t.get("pause")}
                      for t in d["taches"]}, "drafts": list(drafts.values())}


def _content():
    """What a content board waits for: {"count", "items": [{"kind", "project", "title"}]}."""
    d = _get(cfg("content")["url"], timeout=20)
    if not isinstance(d, dict) or "items" not in d:
        raise RuntimeError("the content board did not answer")
    return [{"task": "content", "name": ", ".join(x for x in (i.get("title"), i.get("project")) if x), "count": 1, "app": "content"} for i in d["items"]]


def _my_day():
    """tickets and PRs waiting for you (the issues API; the filtering is in myday.py)"""
    c = cfg("issues")
    gh, data = _get(c["url"], timeout=20), _get(c["prefs_url"], timeout=8) if c.get("prefs_url") else {}
    if not gh or "owners" not in gh or data is None:
        raise RuntimeError("the issues source did not answer")
    ui = data.get("ui") or {}
    return {**myday.tickets_and_prs(gh, ui, datetime.date.today().isoformat(), tuple(c.get("status_labels") or myday.STATUS),
                                    tuple(c.get("due_words") or myday.DUE_WORDS)), "problems": myday.unread_accounts(gh, ui)}


def _ask_translation(c, prompt, titles):
    """[overview.translate] command (prompt and JSON list as its last arguments) when set, else the [engine] setting"""
    if c.get("command"):
        return _run([*c["command"], prompt, titles], timeout=120)
    try:
        return engine.unfenced(engine.ask(config.section("engine"), f"{prompt}\n{titles}", timeout=120))
    except engine.EngineError as error:
        print(f"translate: {error}", file=sys.stderr)
        return ""


def _translate(titles):
    """Titles to English, once each, by the configured model; kept on disk"""
    c, cache = cfg("translate"), config.DATA_DIR / "titles.json"
    try:
        known = json.loads(cache.read_text())
    except (OSError, ValueError):
        known = {}
    todo = [t for t in titles if t not in known]
    if todo and (c.get("command") or config.section("engine")):
        keep = ", ".join(c.get("keep_names") or [])
        prompt = ("Translate each title to natural English. Keep proper names exactly as written, never translate them: "
                  + (keep + ", " if keep else "") + "people, brands, products, tools and code words. If a title is already English, "
                  "return it unchanged. Answer with a JSON object {\"<original>\": \"<english>\"}.")
        out = _ask_translation(c, prompt, json.dumps(todo, ensure_ascii=False))
        try:
            done = json.loads(out)
            known.update({k: v for k, v in done.items() if k in todo and isinstance(v, str) and v.strip()})
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(known, ensure_ascii=False, indent=1))
        except (ValueError, AttributeError):
            pass
    return known


_titles_wanted = set()
_titles = _Bg(lambda: _translate(sorted(_titles_wanted)), 60)


def _scan_options():
    c = cfg("sessions")
    return {k: c[k] for k in ("roots", "repos_dir") if k in c}


def _local_sessions():
    return sessions_scan.scan_all(_scan_options())


def _remote_sessions():
    """the same scanner, piped over ssh to the other machines"""
    hosts = cfg("sessions").get("hosts") or {}
    out, code = {}, SCAN.read_text()
    remote_opts = {k: v for k, v in _scan_options().items() if k == "repos_dir"}
    def one(item):
        name, host = item
        r = subprocess.run(["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", host, "python3", "-", shlex.quote(json.dumps(remote_opts))],
                           input=code, capture_output=True, text=True, timeout=20)
        return name, json.loads(r.stdout or "[]")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for fut in [pool.submit(one, i) for i in hosts.items()]:
            try:
                name, items = fut.result()
                out[name] = items
            except Exception:
                pass
    return out


def _busy(a, b):
    """CPU busy % between two "cpu" lines of /proc/stat (the load average can pass 100 % and says nothing about the cores)"""
    x, y = [int(v) for v in a.split()[1:]], [int(v) for v in b.split()[1:]]
    tot = sum(y) - sum(x)
    idle = (y[3] + y[4]) - (x[3] + x[4])
    return round(100 * (tot - idle) / tot) if tot > 0 else None


_last_stat = None


_ci_last = {}


def _ci():
    """last CI run on the default branch of each repo that has one"""
    repos = cfg("ci").get("repos") or [r["full"] for o in _tree()["owners"] for r in o["repos"] if not r.get("archived")]
    def one(full):
        out = _run(["gh", "api", f"repos/{full}/actions/runs?per_page=30&exclude_pull_requests=true"], timeout=15)
        if not out.strip():
            return full, None   # network: not the same thing as "no run"
        # the default branch only: a failing run of a pull request is shown by the PR itself
        runs = [r for r in json.loads(out).get("workflow_runs") or [] if r.get("head_branch") in cfg("ci").get("branches", ["main", "master"]) and r.get("event") != "pull_request"]
        if not runs:
            return full, {}
        r = runs[0]
        return full, {"repo": full, "workflow": r.get("name"), "status": r.get("status"), "conclusion": r.get("conclusion"),
                      "at": r.get("updated_at"), "url": r.get("html_url")}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        got = dict(pool.map(one, repos))
    if repos and sum(v is None for v in got.values()) > len(repos) / 2:
        raise RuntimeError("GitHub did not answer")
    for full, v in got.items():
        if v is not None:
            _ci_last[full] = v
    return [_ci_last[f] for f in repos if _ci_last.get(f)]


def _openrouter():
    c = cfg("openrouter")
    var = c.get("key_env") or "OPENROUTER_MANAGEMENT_KEY"
    key = os.environ.get(var)
    if not key and c.get("key_file"):
        m = re.search(var + r"=[\"']?([^\"'\s]+)", config.path(c["key_file"]).read_text())
        key = m and m.group(1)
    if not key:
        raise RuntimeError(f"no OpenRouter key: set {var} or key_file")
    req = urllib.request.Request("https://openrouter.ai/api/v1/keys?include_disabled=true", headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        keys = json.load(r).get("data", [])
    keys = [{"name": k.get("name"), "month": round(k.get("usage_monthly") or 0, 2), "limit": k.get("limit")} for k in keys if not k.get("disabled")]
    keys.sort(key=lambda k: -k["month"])
    return {"month": round(sum(k["month"] for k in keys), 2), "keys": [k for k in keys if k["month"] > 0]}


def _money():
    """Your own adapter, as JSON from a command, a file or a URL (format in docs/instance.md)."""
    c = cfg("money")
    if c.get("command"):
        out = json.loads(subprocess.run(c["command"], capture_output=True, text=True, timeout=60, check=True, cwd=config.HOME_DIR).stdout)
    elif c.get("file"):
        out = json.loads(config.path(c["file"]).read_text())
    else:
        out = _get(c["url"], timeout=10)
    if not isinstance(out, dict):
        raise RuntimeError("the money source did not answer")
    return {**out, "currency": c.get("currency", "$"), "source": c.get("source", "")}


_SLOW = [("routines_app", _routines_app, 120, lambda: bool(cfg("routines").get("url"))),
         ("content", _content, 60, lambda: bool(cfg("content").get("url"))),
         ("remote_sessions", _remote_sessions, 45, lambda: bool(cfg("sessions").get("hosts"))),
         ("ci", _ci, 600, lambda: on("ci")), ("openrouter", _openrouter, 600, lambda: on("openrouter")),
         ("money", _money, 300, lambda: any(cfg("money").get(k) for k in ("command", "file", "url"))),
         ("my_day", _my_day, 60, lambda: bool(cfg("issues").get("url")))]
_bg = {k: _Bg(f, t) for k, f, t, enabled in _SLOW if enabled()}


# ---------- fast sources ----------
def _tree():
    return json.loads(config.path(cfg("tickets")["cache"]).read_text())["tree"]


def _kuma():
    try:
        db = sqlite3.connect(f"file:{config.path(cfg('kuma')['db'])}?mode=ro", uri=True, timeout=2)
        out = []
        for i, name, url in db.execute("select id, name, url from monitor where active = 1"):
            r = db.execute("select status, ping, msg, time from heartbeat where monitor_id = ? order by time desc limit 1", (i,)).fetchone()
            if r:
                out.append({"name": name, "url": url or "", "up": r[0] in (1, 2, 3), "ping": r[1], "msg": r[2] or "", "at": r[3]})
        db.close()
        return out
    except sqlite3.Error:
        return None


def _machines(remote):
    """this machine's load, then the tailnet peers listed in [overview.machines.names] (on or off)"""
    names = MACHINE_CFG.get("names") or {}
    me = {"id": LOCAL, "name": names.get(LOCAL, LOCAL), "online": True, **_local_load()}
    try:
        d = json.loads(_run(["tailscale", "status", "--json"]) or "{}") if names else {}
    except ValueError:
        d = {}
    out = [me]
    for p in (d.get("Peer") or {}).values():
        key = (p.get("DNSName") or "").split(".")[0]
        if key not in names or key == LOCAL:
            continue
        m = {"id": key, "name": names[key], "online": bool(p.get("Online"))}
        if m["online"] and key in remote:
            m.update(remote[key])
        out.append(m)
    order = list(names)
    out.sort(key=lambda m: (m["id"] != LOCAL, order.index(m["id"]) if m["id"] in order else 0))
    return out


def _local_load():
    mem = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if l.startswith(("MemTotal", "MemAvailable"))}
    disk = shutil.disk_usage("/")
    global _last_stat
    stat = open("/proc/stat").readline()
    if not _last_stat:
        time.sleep(0.3)
        _last_stat, stat = stat, open("/proc/stat").readline()
    cpu, _last_stat = _busy(_last_stat, stat), stat
    m = {"load": float(open("/proc/loadavg").read().split()[0]), "cores": os.cpu_count(), "cpu": cpu,
         "ram_used": mem["MemTotal"] - mem["MemAvailable"], "ram_total": mem["MemTotal"], "disk": round(disk.used / disk.total * 100)}
    g = _run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"], timeout=4)
    try:          # an error message (driver updated, not reloaded) or "[N/A]" is no reading: the page goes on without
        u, mu, mt, t = [x.strip() for x in g.split("\n")[0].split(",")]
        m["gpu"] = {"util": int(u), "vram_used": int(mu), "vram_total": int(mt), "temp": round(float(t))}
    except ValueError:
        pass
    try:
        s = json.loads(_run(["sensors", "-j"], timeout=4) or "{}")
        for chip, v in s.items():
            if chip.startswith("k10temp"):
                m["cpu_temp"] = round(v.get("Tctl", {}).get("temp1_input", 0))
    except ValueError:
        pass
    return m


def _tickets():
    try:
        tree = _tree()
    except (OSError, ValueError, KeyError):
        return None
    wanted = set(cfg("tickets").get("labels") or {myday.STATUS[1]: "To approve"})
    repos, foryou = [], []
    for o in tree.get("owners", []):
        for r in o.get("repos", []):
            if r.get("archived"):
                continue
            repos.append({"repo": r["full"], "open": r.get("open") or len(r.get("issues") or [])})
            for i in r.get("issues") or []:
                labels = {l.get("name") for l in i.get("labels") or []}
                if labels & wanted:
                    foryou.append({"repo": r["full"], "n": i.get("n"), "title": i.get("title"), "url": i.get("url"),
                                   "label": sorted(labels & wanted)[0]})
    return {"at": tree.get("at"), "repos": repos, "for_you": foryou}


def same_mission(a, b):
    """Same goal, or same goal before the first comma (a retry often adds ", essai shared")."""
    a, b = (a or "").strip(), (b or "").strip()
    return a == b or (bool(a) and a.split(",")[0].strip() == b.split(",")[0].strip())


def failure_for_you(t):
    """A failed mission is for you unless an agent already owns the outcome: a test (quiet) never alerts, and a Claude session that set `echec` itself has read why and reports it (ticket, next try, its answer);
    only the engine's own endings (orphans.py: "Abandoned: ...", nobody left driving) stay, whoever created the task."""
    if t.get("quiet"):
        return False
    if str(t.get("created_by") or "").startswith("session:"):
        return str(t.get("detail") or "").startswith("Abandoned:")
    return True


def _agents():
    tasks = _get(cfg("browsie")["url"], timeout=3)
    if tasks is None:
        return None
    tasks = tasks if isinstance(tasks, list) else tasks.get("tasks", [])
    def short(t):
        try:
            sites = json.loads(t.get("sites") or "[]")
        except ValueError:
            sites = []
        return {"id": t.get("id"), "goal": (t.get("goal") or "")[:160], "profile": t.get("identity"), "status": t.get("status"),
                "sites": sites, "url": t.get("takeover_url"), "at": t.get("created_at")}
    day_ago = time.time() - 86400
    def recent(t):   # created_at is epoch seconds (older rows: ISO text)
        c = t.get("created_at")
        try:
            return (float(c) if isinstance(c, (int, float)) else datetime.datetime.fromisoformat(str(c).replace("Z", "+00:00")).timestamp()) > day_ago
        except (ValueError, TypeError):
            return False
    def retried(t):   # resent since (same identity, same goal or same goal prefix) and that one finished or is under way: the failure is dealt with
        return any(u.get("identity") == t.get("identity") and same_mission(u.get("goal"), t.get("goal")) and (u.get("id") or 0) > (t.get("id") or 0)
                   and u.get("status") in ("termine", "en_cours", "en_attente", "demandee", "prete") for u in tasks)
    # a task stays `en_cours` for up to a day after its browser copy stopped (orphans.py: STALE_END); only a mission whose
    # copy is running now is working now (vnc_url and takeover_url are set only while its copy is observed running)
    return {"running": [short(t) for t in tasks if t.get("status") in ("en_cours", "en_attente", "demandee", "prete")
                        and (t.get("takeover_url") or t.get("vnc_url"))],
            "waiting": [short(t) for t in tasks if t.get("status") in NEEDS_HUMAN or t.get("needs_human")],
            "done_24h": sum(1 for t in tasks if t.get("status") == "termine" and recent(t)),
            "failed_24h": list({(t.get("identity"), t.get("goal")): short(t) for t in sorted(tasks, key=lambda t: t.get("id") or 0)
                                if t.get("status") in ("echec", "erreur") and recent(t) and not retried(t) and failure_for_you(t)}.values())}   # one line per mission, the last try


def _terminals():
    """Open terminals of another web terminal app (agents the Claude Code scan does not see), from its live list."""
    c = cfg("terminals")
    d = _get(c["url"], timeout=3) or {}
    now, out = time.time(), []
    repos = c.get("repos_dir", "~/repos")
    for s in d.get("sessions") or []:
        if s.get("agent") not in c.get("agents", ["opencode", "pi"]) or s.get("offline"):
            continue
        repo = str(s.get("repo") or "")
        cwd = repo if repo.startswith("~") else f"{repos}/{repo}" if repo else "~"
        host = s.get("host")
        out.append({"id": s.get("id"), "title": s.get("name") or cwd.rsplit("/", 1)[-1], "cwd": cwd,
                    "state": {"busy": "working", "wait": "asks"}.get(s.get("state"), "idle"),
                    "idle_s": max(0, int(now - (s.get("t") or s.get("created") or now))),
                    "machine": host if host in (cfg("sessions").get("hosts") or {}) else LOCAL})
    return out


def _agenda():
    today = datetime.date.today()
    url = cfg("agenda")["url"]
    d = _get(f"{url}{'&' if '?' in url else '?'}from={today}&to={today + datetime.timedelta(days=8)}", timeout=3)
    if d is None or d.get("error"):
        return None
    return [{"title": e.get("title"), "start": e.get("start"), "allDay": e.get("allDay"), "cal": e.get("cal"), "color": e.get("color"), "repo": e.get("repo"),
             "due": myday.due_today(e, today.isoformat())}
            for e in sorted(d.get("events", []), key=lambda e: e.get("start") or "")]


def _backups(units):
    c = cfg("backups")
    out = []
    for unit, label in (c.get("units") or {}).items():
        u = units.get(unit + ".service", {})
        out.append({"name": unit, "label": label, "ok": u.get("Result") in ("success", None, "") and u.get("ActiveState") != "failed",
                    "last": _epoch(u.get("ExecMainExitTimestamp"))})
    snaps = []
    if c.get("journal_unit") and c.get("journal_pattern"):
        pattern = re.compile(c["journal_pattern"])   # groups: repo, state, date and time
        for line in _run(["journalctl", "--user", "-u", c["journal_unit"], "-n", "12", "-o", "cat"], timeout=4).splitlines():
            m = pattern.search(line)
            if m:
                # the journal's time is local: send it with its offset, or a browser in another time zone shifts the age
                at = datetime.datetime.strptime(m["at"], "%Y-%m-%d %H:%M").astimezone().isoformat(timespec="minutes")
                snaps = [x for x in snaps if x["repo"] != m["repo"]] + [{"repo": m["repo"], "ok": m["state"] == "ok", "at": at}]
    return {"jobs": out, "snapshots": snaps, "max_hours": c.get("max_hours", 26)}


def _quota():
    d = _get(cfg("quota")["url"], timeout=3) or {}
    w = next((l for l in d.get("limits", []) if l.get("kind") == "weekly_all"), None)
    return {"week": w.get("percent"), "resets": w.get("resets_at")} if w else None


def _hermes():
    try:
        jobs = json.loads(config.path(cfg("hermes")["jobs"]).read_text()).get("jobs", [])
    except (OSError, ValueError):
        return []
    out = []
    for j in jobs:
        nxt = j.get("next_run_at")
        out.append({"name": "hermes:" + j.get("name", "?"), "failed": j.get("last_status") == "error", "running": False,
                    "last": j.get("last_run_at", ""), "next": int(datetime.datetime.fromisoformat(nxt).timestamp()) if nxt else None,
                    "error": j.get("last_error")})
    return out


def _match_kuma(mon, places, inv):
    """the place a Kuma monitor belongs to; a site listed by two projects goes to the one named in its host"""
    hits = _kuma_hits(mon, places, inv)
    host = re.sub(r"^https?://(www\.)?", "", mon["url"].lower()).split("/")[0]
    return next((h for h in hits if h.replace("-", "") in host.replace("-", "")), hits[0] if hits else None)


def _kuma_hits(mon, places, inv):
    out = []
    url, name = mon["url"].lower(), mon["name"].lower()
    port = re.search(r":(\d+)", url.split("//")[-1])
    port = int(port.group(1)) if port else None
    host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0].split(":")[0]
    for p in places:
        if port and port in p.get("ports", []) and (host in ("127.0.0.1", "localhost") or any(x in host for x in cfg("kuma").get("local_hosts", []))):
            out.append(p["id"])
        if any(w in name for w in p.get("kuma", [])):
            out.append(p["id"])
        for iid in p.get("inv", []):
            for l in (inv.get(iid) or {}).get("links", []):
                h = re.sub(r"^https?://(www\.)?", "", (l.get("url") or "").lower()).split("/")[0]
                if h and h == host:
                    out.append(p["id"])
    return list(dict.fromkeys(out))


def _best(path, places):
    """the place whose repo fragment matches the path, the longest fragment winning; case does not count
    (GitHub keeps "Org/Repo", an inventory may write "org/repo")"""
    path, best = (path or "").lower(), (0, None)
    for p in places:
        for x in p.get("repos", []):
            if x and x.lower() in path and len(x) > best[0]:
                best = (len(x), p["id"])
    return best[1]


_recompute = threading.Lock()


def state():
    """The last state at once; a state older than 20 s is recomputed in the background (0.5 to 1 s, the page polls every
    10 s), so opening the page never waits on it. Only the very first call computes in line."""
    if config.DEMO:
        return demo_state()
    if _cache["data"] is None:
        with _recompute:
            if _cache["data"] is None:
                _compute()
    elif time.time() - _cache["t"] >= 20 and _recompute.acquire(blocking=False):
        def go():
            try:
                _compute()
            except Exception as e:   # keep the last good state
                print("overview: state", e)
            finally:
                _recompute.release()
        threading.Thread(target=go, daemon=True).start()
    return _cache["data"]


def keep_warm(every=300):
    """Started by the server: computes the state at once, then every 5 min, so a first visit after a long idle does not
    show a stale state for more than one poll."""
    if config.DEMO or not OVERVIEW:
        return
    def loop():
        while True:
            try:
                if time.time() - _cache["t"] >= every and _recompute.acquire(blocking=False):
                    try:
                        _compute()
                    finally:
                        _recompute.release()
            except Exception as e:
                print("overview: keep_warm", e)
            time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()


def ui():
    """what the page needs from the instance"""
    machines = MACHINE_CFG
    return {"links": {k: cfg(t).get("link", "") for k, t in (("agents", "browsie"), ("routines", "routines"), ("calendar", "agenda"), ("content", "content"))},
            "districts": OVERVIEW.get("districts") or list(dict.fromkeys(p.get("district", "Apps") for p in PLACES)),
            "main_machine": LOCAL, "machine_icons": machines.get("icons") or {}, "labels": cfg("tickets").get("labels") or {},
            "sources": sorted([k for k, v in OVERVIEW.items() if isinstance(v, dict)] + (["places"] if PLACES else []))}


def demo_state():
    """demo/state.json, its times counted from now: {"$ago": seconds} epoch, {"$day": n} a date n days ahead"""
    now = time.time()
    def fill(x):
        if isinstance(x, dict):
            if "$ago" in x:
                return int(now - x["$ago"])
            if "$day" in x:
                return (datetime.date.today() + datetime.timedelta(days=x["$day"])).isoformat() + x.get("time", "")
            return {k: fill(v) for k, v in x.items()}
        return [fill(v) for v in x] if isinstance(x, list) else x
    return fill(json.loads((config.ENGINE / "demo" / "state.json").read_text()))


def wants_units():
    """systemd is read when [overview.units] is set, or a place or a backup names units."""
    return on("units") or bool(cfg("backups").get("units")) or any(p.get("units") for p in PLACES)


def _compute():
    local = [("units", _units, wants_units(), {}), ("timers", _timers, wants_units(), {}), ("kuma", _kuma, bool(cfg("kuma").get("db")), []),
             ("tickets", _tickets, bool(cfg("tickets").get("cache")), None), ("agents", _agents, bool(cfg("browsie").get("url")), None),
             ("terms", _terminals, bool(cfg("terminals").get("url")), []), ("agenda", _agenda, bool(cfg("agenda").get("url")), []),
             ("quota", _quota, bool(cfg("quota").get("url")), None), ("hermes", _hermes, bool(cfg("hermes").get("jobs")), []),
             ("local", _local_sessions, on("sessions"), []),
             ("inv", lambda: _get(cfg("inventory")["url"], timeout=4), bool(cfg("inventory").get("url")), None)]
    used = {k for k, _, enabled, _ in local if enabled}
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        f = {k: pool.submit(fn) for k, fn, enabled, _ in local if enabled}
        r = {k: f[k].result() if k in f else off for k, _, _, off in local}
    units, timers = r["units"], r["timers"]
    inv = {p["id"]: p for p in ((r["inv"] or {}).get("projects") or [])}
    remote = {k: b.get() for k, b in _bg.items()}
    prefix = cfg("units").get("prefix", "")

    # places: the fixed ones, then each live business project of the inventory that has none
    places = [dict(p, district=p.get("district", "Apps")) for p in PLACES]
    covered = {i for p in places for i in p.get("inv", [])}
    auto = cfg("inventory").get("auto_district")
    for iid, p in inv.items():
        if auto and iid not in covered and p.get("section") == "business" and p.get("status") in ("live", "in-progress"):
            prod = [l.get("url") for l in p.get("links") or [] if l.get("kind") == "prod" and str(l.get("url", "")).startswith("https://")]
            places.append({"id": iid, "name": p.get("name") or iid, "district": auto, "inv": [iid], "url": prod[0] if prod else None,
                           "icon": (cfg("inventory").get("icons") or {}).get(iid, "box"),
                           "repos": [x.get("id") for x in p.get("repo_list") or [] if x.get("id")]})
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        web = dict(zip([p["id"] for p in places if p.get("url")], pool.map(_http, [p["url"] for p in places if p.get("url")])))
    for p in places:
        for iid in p.get("inv", []):
            p["repos"] = list(dict.fromkeys(p.get("repos", []) + [x.get("id") for x in (inv.get(iid) or {}).get("repo_list") or [] if x.get("id")]))

    # routines: timer units (those of a place, or starting with [overview.units] prefix), then Hermes jobs
    app = (remote.get("routines_app") or {}).get("tasks", {})
    routines = []
    for name, u in units.items():
        b = _owner(name, places)
        mine = bool(prefix) and name.startswith(prefix)
        if not b and not mine:
            continue
        if name not in timers and u.get("ActiveState") != "failed" and not mine:
            continue   # a routine runs on a timer
        short = name.removesuffix(".service")
        info = app.get(short.removeprefix(prefix), {})
        routines.append({"name": short, "title": info.get("title"), "about": info.get("about"), "when": info.get("when"),
                         "paused": bool(info.get("paused")), "place": b or FALLBACK,
                         "running": u.get("ActiveState") in ("active", "activating"),
                         "failed": u.get("ActiveState") == "failed" or u.get("Result") not in ("success", "", None),
                         "last": _epoch(u.get("ExecMainExitTimestamp")), "next": timers.get(name)})
    for h in r["hermes"]:
        h.update(place=cfg("hermes").get("place", FALLBACK), title="Hermes: " + h["name"].split(":", 1)[1], last=_epoch(h["last"].replace("T", " ")))
        routines.append(h)

    # sessions of every machine
    sessions = [dict(s, machine=LOCAL) for s in r["local"]]
    for mname, items in (remote.get("remote_sessions") or {}).items():
        sessions += [dict(s, machine=mname) for s in items]
    sessions += r["terms"]
    agenda, tk0 = r["agenda"] or [], r["tickets"] or {"for_you": []}
    waits = remote.get("my_day") or {"tickets": [], "prs": [], "problems": []}
    drafts = (remote.get("routines_app") or {}).get("drafts", []) + (remote.get("content") or [])
    _titles_wanted.update([x["title"] for x in waits["tickets"] + waits["prs"] if x.get("title")])
    goals = [t for k in ("running", "waiting", "failed_24h") for t in (r["agents"] or {}).get(k, [])]
    _titles_wanted.update([s["title"] for s in sessions] + [e["title"] for e in agenda if e.get("title")]
                          + [t["title"] for t in tk0["for_you"] if t.get("title")] + [g["goal"] for g in goals if g.get("goal")]
                          + [x["about"] for x in routines if x.get("about")])
    remote_titles = _titles.get() or {}
    for x in agenda + tk0["for_you"] + waits["tickets"] + waits["prs"]:
        x["title_en"] = remote_titles.get(x.get("title"), x.get("title"))
    for x in routines:
        if x.get("about"):
            x["about"] = remote_titles.get(x["about"], x["about"])
    for g in goals:
        g["goal_en"] = remote_titles.get(g.get("goal"), g.get("goal"))
    for s in sessions:
        s["title_en"] = remote_titles.get(s["title"], s["title"])
        ou = s.get("lieu") or s["cwd"]
        s["place"] = _best(ou, places) or FALLBACK
        if s.get("lieu"):
            s["cwd"] = "~/" + s.pop("lieu")
        s.pop("lieu", None)

    # sites and services watched by Kuma
    sites = []
    for m in r["kuma"] or []:
        m["place"] = _match_kuma(m, places, inv)
        sites.append(m)

    # tickets per place
    tk = r["tickets"] or {"repos": [], "for_you": []}
    def place_of_repo(full):
        return _best(full, places)
    for t in tk["for_you"]:
        t["place"] = place_of_repo(t["repo"])
    for x in waits["tickets"] + waits["prs"]:
        x["place"] = place_of_repo(x["repo"])
    ci = remote.get("ci") or []
    for c in ci:
        c["place"] = place_of_repo(c["repo"])

    for p in places:
        down = [u for u in p.get("units", []) if units.get(u, {}).get("ActiveState") not in ("active", "activating")]
        p["down"] = [u.removesuffix(".service") for u in down] + ([] if web.get(p["id"]) in (True, None) else ["web page"])
        p["down"] += [m["name"] for m in sites if m["place"] == p["id"] and not m["up"]]
        p["sites"] = [m["name"] for m in sites if m["place"] == p["id"]]
        p["checked"] = bool(p.get("url") or p.get("units") or p["sites"])
        mine = [x for x in routines if x["place"] == p["id"]]
        p["routines_total"] = len(mine)
        p["routines_failed"] = [x["name"] for x in mine if x["failed"]]
        p["routines_running"] = [x["name"] for x in mine if x["running"]]
        p["tickets"] = sum(x["open"] for x in tk["repos"] if place_of_repo(x["repo"]) == p["id"])
        p["ci_failed"] = [c["repo"] for c in ci if c["place"] == p["id"] and c["conclusion"] in ("failure", "timed_out", "startup_failure")]
        p["status"] = "down" if p["down"] else "warn" if p["routines_failed"] or p["ci_failed"] else "ok" if p["checked"] else "unknown"
        i = next((inv[x] for x in p.get("inv", []) if x in inv), None)
        if i:
            p["summary"] = i.get("summary")
            p["links"] = [{"label": l.get("label"), "url": l.get("url")} for x in p["inv"] for l in (inv.get(x) or {}).get("links", [])
                          if l.get("kind") == "prod"][:6]
        for k in ("units", "repos", "routines", "ports", "kuma", "inv"):
            p.pop(k, None)
    archived = [{"id": k, "name": v.get("name"), "summary": v.get("summary")} for k, v in inv.items() if v.get("status") in ("archived", "paused", "stopped")]

    # "All calm" needs every source of "Needs you" read: the ones that failed, and the ones still being read
    slow = {k: n for k, n in (("my_day", "Issues"), ("routines_app", "Routines"), ("content", "Content"), ("ci", "CI")) if k in _bg}
    unread = [n for k, n in slow.items() if _bg[k].failed]
    unread += [n for k, n in (("agenda", "Calendar"), ("agents", "Browsie"), ("kuma", "Uptime Kuma")) if k in used and r[k] is None]
    unread += waits["problems"]
    reading = [n for k, n in slow.items() if remote[k] is None and not _bg[k].failed]

    data = {"at": int(time.time()), "my_day": {"tickets": waits["tickets"], "prs": waits["prs"]}, "drafts": drafts,
            "unread": unread, "reading": reading, "places": places, "routines": routines, "sessions": sessions,
            "machines": _machines({}) if on("machines") else [], "sites": sites, "tickets": {"at": tk.get("at"), "for_you": tk["for_you"],
            "total": sum(x["open"] for x in tk["repos"])}, "ci": ci, "agents": r["agents"], "agenda": agenda,
            "backups": _backups(units) if on("backups") else None, "quota": r["quota"], "openrouter": remote.get("openrouter"), "money": remote.get("money"),
            "ui": ui(),
            "archived": archived, "loading": [k for k, v in remote.items() if v is None]}
    _cache.update(t=time.time(), data=data)
    return data


if __name__ == "__main__":
    state()
    time.sleep(20)   # let the background sources fill once
    print(json.dumps(_compute(), indent=1, ensure_ascii=False, default=str))
