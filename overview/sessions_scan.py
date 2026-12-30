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
- « idle » when its last answer ended its turn, you stopped it with Esc, or it stopped on a usage limit: nothing waits
  for you.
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
LIMIT = re.compile(
    r"you(?:'ve| have) (?:hit|reached) your .{0,40}\blimit\b"
    r"|usage[ _-]?limit (?:has been )?reached", re.I)
# a registry waiting reason can name any of the real Claude limits (weekly, 5-hour, session, spend) or a quota
LIMIT_REASON = re.compile(r"\blimit(?:ed)?\b|quota|exhaust", re.I)
# the real Antigravity quota notice: "... encountered an error ... RESOURCE_EXHAUSTED (code 429): ... quota reached"
LIMIT_META = re.compile(r"RESOURCE_EXHAUSTED\s*\(code 429\)", re.I)


def text_of(message):
    """The plain text blocks of a transcript message (not tool inputs or tool results)."""
    content = message.get("content")
    if isinstance(content, str):
        return content
    return " ".join(c.get("text") or "" for c in content or [] if isinstance(c, dict) and c.get("type") == "text")


def stopped_on_limit(message, tools):
    """An assistant message that is the synthetic usage-limit notice (real Claude Code: model "<synthetic>",
    stop_reason "stop_sequence", text only). The `not tools` guard is safe because a notice never carries a
    tool_use: when one is present, a tool call is pending and may be a real permission prompt, which stays blocked."""
    return not tools and bool(LIMIT.search(text_of(message)))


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
        for l in lines:
            if '"aiTitle"' in l or '"customTitle"' in l or '"cwd"' in l or '"type":"assistant"' in l or '"type":"user"' in l or '"type": "assistant"' in l or '"type": "user"' in l:
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                title = d.get("customTitle") or d.get("aiTitle") or title
                cwd = d.get("cwd") or cwd
                if d.get("type") in ("assistant", "user") and not d.get("isSidechain"):
                    last = d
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
            if st == "waiting":
                states = "idle" if LIMIT_REASON.search(why) else "blocked" if "permission" in why.lower() else "asks"
            else:
                states = "working" if st == "busy" else "idle"
            out.append({"id": f.stem[:8], "title": title or pathlib.Path(cwd).name, "cwd": cwd.replace(str(pathlib.Path.home()), "~"),
                        "lieu": where, "state": states, "idle_s": int(age)})
            continue
        tools = [c.get("name") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
        if last["type"] == "assistant" and stopped_on_limit(m, tools):
            states = "idle"   # stopped by a usage limit: nothing asks for a gesture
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
            limited = False
            lieux = []
            for l in lines:
                if '"cwd"' in l or '"type"' in l:
                    try:
                        d = json.loads(l)
                    except ValueError:
                        continue
                    cwd = d.get("cwd") or cwd
                    if d.get("type") == "user" and d.get("isMeta") and LIMIT_META.search(text_of(d.get("message") or {})):
                        limited = True
                    if d.get("type") in ("assistant", "user") and not d.get("isSidechain") and not d.get("isMeta"):
                        last = d
                        limited = False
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
            if limited or (last["type"] == "assistant" and stopped_on_limit(m, tools)):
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
