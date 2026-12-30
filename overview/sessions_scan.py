"""Claude Code sessions of this machine, from the transcripts in ~/.claude/projects touched in the last 2 hours.

Imported by state.py, and sent as is to the other machines (`ssh host python3 - '<options>' < sessions_scan.py`),
so it uses the standard library only and prints JSON when run as a script. Linux only (/proc).
Options: {"roots": [transcript folders], "repos_dir": name of the folder under $HOME that holds <owner>/<repo>}.

When Claude Code keeps its registry of open terminals (~/.claude/sessions), only open terminals are listed, each with the
state it reports itself (busy, waiting, idle). Without it (older versions), the state is guessed from the transcript. A session is:
- « asks » when its last step is a question to you (AskUserQuestion or ExitPlanMode left without an answer);
- « blocked » when a tool call has had no result for more than 10 min (a permission prompt, most likely: a foreground
  command cannot run longer than that);
- « working » when it wrote less than 30 min ago and is not done;
- « idle » when its last answer ended its turn, you stopped it with Esc, or it stopped on a usage limit: nothing waits for you.
"""
import json
import os
import pathlib
import re
import sys
import time

CLAUDE = pathlib.Path.home() / ".claude" / "projects"
AGY = pathlib.Path.home() / ".local" / "share" / "agy" / "projects"
AGY_LOCK = re.compile(r"/presence/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\.lock$")
# a path a session touches: where it really works (it is often started in ~/repos and works elsewhere)
def paths_pattern(repos_dir="repos"):
    return re.compile(r"(?:/(?:home|Users)/[^/\\\"]+/|~/)(" + re.escape(repos_dir) + r"/[\w.-]+/[\w.-]+|\.claude)")


CHEMIN = paths_pattern()
QUESTIONS = {"AskUserQuestion", "ExitPlanMode"}
LIMIT = re.compile(r"hit your .*limit|usage[- ]limit|session limit|rate[_ ]?limit|quota|exhaust|limit reached", re.I)
AGY_ERROR = re.compile(r"encountered an error and has either stopped|RESOURCE_EXHAUSTED", re.I)


def entry_text(d):
    """the text of a transcript entry, to spot an API notice"""
    bits = []
    def add(x):
        if isinstance(x, str):
            bits.append(x)
        elif isinstance(x, list):
            for y in x:
                add(y)
        elif isinstance(x, dict):
            for k in ("text", "content", "message", "error", "result"):
                if k in x:
                    add(x[k])
    add(d.get("message"))
    for k in ("error", "result", "content"):
        add(d.get(k))
    return " ".join(bits)


def error_notice(d):
    """an API error or agy system notice, not ordinary assistant prose"""
    t = d.get("type")
    if t == "assistant":   # Claude Code synthetic API error entries
        return bool(d.get("isApiErrorMessage") or d.get("apiError") or d.get("error"))
    if t == "system":   # Claude Code retry notice (subtype api_error, error.message)
        return d.get("subtype") == "api_error" and bool(d.get("error"))
    if t == "result":   # Claude Code result stream entries with an error subtype
        return str(d.get("subtype") or "").startswith("error")
    if t == "user" and d.get("isMeta"):   # agy system notice in a meta user message
        return bool(AGY_ERROR.search(entry_text(d)))
    return False


def stopped_on_limit(d):
    return error_notice(d) and bool(LIMIT.search(entry_text(d)))


def live_agy():
    """Open Antigravity (agy) conversations: {conv_id: pid} read from /proc/*/fd presence locks."""
    out = {}
    for p in pathlib.Path("/proc").glob("[0-9]*"):
        try:
            if (p / "comm").read_text().strip() != "agy":
                continue
            for fd in (p / "fd").iterdir():
                try:
                    m = AGY_LOCK.search(os.readlink(fd))
                except OSError:
                    continue
                if m:
                    out[m.group(1)] = int(p.name)
        except OSError:
            continue
    return out


def live(root):
    """the open Claude Code terminals and their own state, from the registry Claude Code keeps (~/.claude/sessions/<pid>.json:
    busy, waiting for an answer or a permission, idle); None when there is no registry (older Claude Code)"""
    reg = root.parent / "sessions"
    if not reg.is_dir():
        return None
    out = {}
    for f in reg.glob("*.json"):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if d.get("sessionId") and pathlib.Path(f"/proc/{d.get('pid')}").exists():   # the terminal is still open
            out[d["sessionId"]] = d
    return out


def scan(root=CLAUDE, max_age=7200, repos_dir="repos"):
    out, now, CHEMIN = [], time.time(), paths_pattern(repos_dir)
    alive = live(root)
    files = root.glob("*/*.jsonl") if alive is None else [f for f in root.glob("*/*.jsonl") if f.stem in alive]
    for f in files:
        try:
            age = now - f.stat().st_mtime
        except OSError:
            continue
        if age > max_age and alive is None:
            continue
        try:
            with f.open("rb") as h:
                h.seek(0, 2)
                h.seek(max(0, h.tell() - 400_000))
                lines = h.read().decode("utf-8", "ignore").splitlines()[1:]
        except OSError:
            continue
        cwd = title = last = None
        lieux = []
        limit_hit = False
        for l in lines:
            if any(k in l for k in ('"aiTitle"', '"customTitle"', '"cwd"', '"type"')):
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                title = d.get("customTitle") or d.get("aiTitle") or title
                cwd = d.get("cwd") or cwd
                if d.get("type") in ("assistant", "user") and not d.get("isSidechain"):
                    limit_hit = stopped_on_limit(d)
                    last = d
                elif stopped_on_limit(d):
                    limit_hit = True
                if d.get("type") == "assistant":
                    for c in (d.get("message") or {}).get("content") or []:
                        if isinstance(c, dict) and c.get("type") == "tool_use":
                            found = CHEMIN.findall(json.dumps(c.get("input")))
                            lieux += found
        lieux = lieux[-40:]   # where it works lately: the path most touched, not the very last (a memory note is not the project)
        where = max(set(lieux), key=lieux.count) if lieux else None
        if not last or not cwd:
            continue
        m = last.get("message") or {}
        if alive is not None:   # the terminal says what it is doing: no guessing from the transcript
            st = alive[f.stem].get("status")
            why = str(alive[f.stem].get("waitingFor") or "")
            why_l = why.lower()
            if st == "waiting":
                states = "blocked" if "permission" in why_l else "idle" if LIMIT.search(why) else "asks"
            else:
                states = "working" if st == "busy" else "idle"
            out.append({"id": f.stem[:8], "title": title or pathlib.Path(cwd).name, "cwd": cwd.replace(str(pathlib.Path.home()), "~"),
                        "lieu": where, "state": states, "idle_s": int(age)})
            continue
        tools = [c.get("name") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
        if limit_hit:
            states = "idle"
        elif last["type"] == "assistant" and QUESTIONS & set(tools):
            states = "asks"
        elif last["type"] == "assistant" and tools and age > 600:
            states = "blocked"
        elif last["type"] == "assistant" and m.get("stop_reason") == "end_turn" and age > 20:
            states = "idle"
        elif last["type"] == "user" and "[Request interrupted by user" in json.dumps(m.get("content")) and age > 20:
            states = "idle"   # stopped with Esc: it waits for the next message, like a finished turn
        elif age > 1800:
            continue   # nothing written for 30 min and not done: the session was closed mid-way
        else:
            states = "working"
        out.append({"id": f.stem[:8], "title": title or pathlib.Path(cwd).name, "cwd": cwd.replace(str(pathlib.Path.home()), "~"),
                    "lieu": where, "state": states, "idle_s": int(age)})
    if root == CLAUDE and AGY.is_dir():
        agy_alive = live_agy()
        for f in AGY.glob("*/*.jsonl"):
            if f.stem not in agy_alive:
                continue
            try:
                age = now - f.stat().st_mtime
                with f.open("rb") as h:
                    head = h.read(2048).decode("utf-8", "ignore")
                    if '"entrypoint"' in head and re.search(r'"entrypoint"\s*:\s*"sdk', head):
                        continue
                    h.seek(0, 2)
                    h.seek(max(0, h.tell() - 400_000))
                    lines = h.read().decode("utf-8", "ignore").splitlines()
            except OSError:
                continue
            cwd = title = last = None
            lieux = []
            limit_hit = False
            for l in lines:
                if any(k in l for k in ('"cwd"', '"type"')):
                    try:
                        d = json.loads(l)
                    except ValueError:
                        continue
                    cwd = d.get("cwd") or cwd
                    if d.get("type") in ("assistant", "user") and not d.get("isSidechain") and not d.get("isMeta"):
                        limit_hit = stopped_on_limit(d)
                        last = d
                    elif stopped_on_limit(d):
                        limit_hit = True
                    if d.get("type") == "assistant":
                        for c in (d.get("message") or {}).get("content") or []:
                            if isinstance(c, dict) and c.get("type") == "tool_use":
                                lieux += CHEMIN.findall(json.dumps(c.get("input")))
            lieux = lieux[-40:]
            where = max(set(lieux), key=lieux.count) if lieux else None
            if not last or not cwd:
                continue
            m = last.get("message") or {}
            tools = [c.get("name") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
            if limit_hit:
                states = "idle"
            elif last["type"] == "assistant" and QUESTIONS & set(tools):
                states = "asks"
            elif last["type"] == "assistant" and tools and age > 600:
                states = "blocked"
            elif age <= 30 or (last["type"] == "user" and age <= 600):
                states = "working"
            else:
                states = "idle"
            out.append({"id": f.stem[:8], "title": title or pathlib.Path(cwd).name, "cwd": cwd.replace(str(pathlib.Path.home()), "~"),
                        "lieu": where, "state": states, "idle_s": int(age)})
    return out


def scan_all(options):
    """every configured transcript folder (default: Claude Code's own)"""
    roots = [pathlib.Path(r).expanduser() for r in options.get("roots") or []] or [CLAUDE]
    out = []
    for root in roots:
        out += scan(root, repos_dir=options.get("repos_dir") or "repos")
    return out


if __name__ == "__main__":
    print(json.dumps(scan_all(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False))
