"""How many sessions used each skill, kept in the same SQLite base as the summaries (history survives deleted transcripts).

A use = the skill was loaded, typed as /command, or one of its scripts was run (~/.claude/learn/skillhits.py, the definition
of the skills catalogue). Background sessions (claude -p) do not count; a resumed session does not count its copied history.
"""
import glob
import importlib.util
import json
import os
import pathlib
import re
import threading
import time

import config
from harness import db

LOCK = threading.Lock()


def _tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS sessions (file TEXT PRIMARY KEY, machine TEXT, size INT, lo TEXT, hi TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS uses (file TEXT, hit TEXT, name TEXT, ts TEXT, PRIMARY KEY (file, hit, name))")


def roots_of(claude, machine):
    out = [(machine, str(claude / "projects"))]
    agy = pathlib.Path.home() / ".local/share/agy/projects"
    if agy.is_dir():
        out.append((machine, str(agy)))
    for pattern in config.section("harness").get("peer_transcripts") or []:   # other machines' transcripts, copied here
        for d in sorted(glob.glob(os.path.expanduser(pattern))):
            out.append((pathlib.Path(d).parent.name, d))
    return out


def update(claude, machine):
    """Reads the transcripts that changed since the last time."""
    src = config.path(config.section("harness").get("skill_hits"))   # a module with file_hits(path) and LINKS
    if not src or not src.is_file():
        return
    with LOCK:
        spec = importlib.util.spec_from_file_location("skillhits", src)
        sh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sh)
        version = json.dumps([src.stat().st_mtime_ns, sorted(sh.LINKS.items())])   # detection changed: read all again
        c = db.connect()
        try:
            _tables(c)
            everything = not c.execute("SELECT 1 FROM meta WHERE k='skillhits' AND v=?", (version,)).fetchone()
            known_files = dict(c.execute("SELECT file, size FROM sessions"))
            for m, root_dir in roots_of(claude, machine):
                for f in glob.glob(os.path.join(root_dir, "*", "*.jsonl")):
                    try:
                        size = os.stat(f).st_size
                    except OSError:
                        continue
                    if not everything and known_files.get(f) == size:
                        continue
                    hits, (lo, hi) = sh.file_hits(f)
                    with c:
                        c.execute("DELETE FROM uses WHERE file=?", (f,))
                        c.execute("INSERT OR REPLACE INTO sessions VALUES (?,?,?,?,?)", (f, m, size, lo, hi))
                        c.executemany("INSERT OR IGNORE INTO uses VALUES (?,?,?,?)",
                                      [(f, hid or f"{f}:{ts}", nom, ts) for hid, nom, _, ts in hits if nom])
            with c:
                c.execute("INSERT OR REPLACE INTO meta VALUES ('skillhits', ?)", (version,))
        finally:
            c.close()


class Counter:
    def __init__(self, c, alias):
        _tables(c)
        self.by_name, seen = {}, set()
        for f, hid, nom, ts in c.execute("SELECT file, hit, name, ts FROM uses ORDER BY ts, file"):
            if (hid, nom) in seen:   # copied history of a resumed session
                continue
            seen.add((hid, nom))
            short_name = alias.get(nom.split(":")[-1], nom.split(":")[-1])
            for n in {short_name, nom}:
                d = self.by_name.setdefault(n, {})
                d[f] = max(d.get(f, ""), ts[:10])
        self.machines = [r[0] for r in c.execute("SELECT DISTINCT machine FROM sessions WHERE lo IS NOT NULL ORDER BY machine")]
        self.since = (c.execute("SELECT min(lo) FROM sessions WHERE lo IS NOT NULL").fetchone()[0] or "")[:10]
        self.month_start = time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400))

    def of(self, nom, listing=None, since=""):
        """{n, month, last}; dossier: only the sessions of that project (for a name that exists elsewhere too)."""
        days = {f: j for f, j in self.by_name.get(nom, {}).items() if j >= since}
        if listing:
            enc = re.sub(r"[^A-Za-z0-9]", "-", str(listing))
            days = {f: j for f, j in days.items()
                     if (d := os.path.basename(os.path.dirname(f))) == enc or d.startswith(enc + "-")}
        return {"n": len(days), "month": sum(j >= self.month_start for j in days.values()), "last": max(days.values(), default="")}
