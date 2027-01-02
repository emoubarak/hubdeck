"""A session that stopped on a usage limit is idle, not a permission wait.

Covers the registry (status waiting, with waitingFor) and the transcript guess used for older Claude Code and for agy.
The waitingFor value, the banner texts and the error entries below are made up: none comes from a real session that hit
its limit.
The Claude reader drops the first transcript line, so each file starts with a discarded placeholder.
"""
import json
import os
import time

from overview import sessions_scan

CWD = "/home/user/repos/demo/shop"
AGE = 900  # older than the 10 min permission guess, still inside the 2 h window
BANNER = "You've hit your limit · resets 3pm"
PROMPT = "Error: rate limit on our API, add backoff"


def _write(path, events, age=AGE):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["{}"] + [json.dumps(ev) for ev in events]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    old = time.time() - age
    os.utime(path, (old, old))


def _turn(text=None, tools=("Bash",), command="ls", title=None, api_error=False):
    content = []
    if text:
        content.append({"type": "text", "text": text})
    for name in tools:
        content.append({"type": "tool_use", "name": name, "input": {"command": command}})
    ev = {"type": "assistant", "cwd": CWD, "message": {"role": "assistant", "content": content}}
    if title:
        ev["aiTitle"] = title
    if api_error:
        ev["isApiErrorMessage"] = True
    return ev


def _limit(text=BANNER):
    """the entry Claude Code writes itself when it gives up on an API error"""
    return _turn(text=text, tools=(), api_error=True)


def _user(text):
    return {"type": "user", "cwd": CWD, "message": {"role": "user", "content": text}}


def _reg(projects, session_id, status, waiting=None):
    reg = projects.parent / "sessions"
    reg.mkdir(parents=True, exist_ok=True)
    body = {"sessionId": session_id, "pid": os.getpid(), "status": status}
    if waiting is not None:
        body["waitingFor"] = waiting
    (reg / f"{session_id}.json").write_text(json.dumps(body), encoding="utf-8")


def _session(projects, session_id, events, age=AGE):
    _write(projects / "shop" / f"{session_id}.jsonl", events, age)


def _states(rows):
    return {s["id"]: s["state"] for s in rows}


def test_registry_usage_limit_is_idle_and_permission_stays_blocked(tmp_path):
    projects = tmp_path / "claude" / "projects"
    projects.mkdir(parents=True)
    cases = {
        "usage123-1111-4111-8111-111111111111": ("waiting", "usage_limit", [_turn()], "idle"),
        "rate1234-2222-4222-8222-222222222222": ("waiting", "rate_limit", [_turn()], "idle"),
        "banner12-3333-4333-8333-333333333333": ("waiting", BANNER, [_turn()], "idle"),
        "both1234-4444-4444-8444-444444444444": ("waiting", "permission", [_limit()], "idle"),
        "perm1234-5555-4555-8555-555555555555": ("waiting", "permission", [_turn()], "blocked"),
        "misreg12-6666-4666-8666-666666666666": (
            "waiting", "permission",
            [_turn(text="The usage limit is documented in rate_limit.py", title="You've hit your limit",
                   command="echo You've hit your limit; cat rate_limit_error")],
            "blocked",
        ),
        "busy1234-7777-4777-8777-777777777777": ("busy", None, [_turn()], "working"),
        "asks1234-8888-4888-8888-888888888888": ("waiting", "user_input", [_turn(tools=("AskUserQuestion",))], "asks"),
        "prompt12-9999-4999-8999-999999999999": ("busy", None, [_user(PROMPT)], "working"),
        "retrying-aaaa-4aaa-8aaa-aaaaaaaaaaaa": ("busy", None, [_limit()], "working"),
    }
    for sid, (status, waiting, events, _) in cases.items():
        _reg(projects, sid, status, waiting)
        _session(projects, sid, events)
    got = _states(sessions_scan.scan(projects))
    assert {sid[:8]: state for sid, (*_, state) in cases.items()} == {sid[:8]: got[sid[:8]] for sid in cases}


def test_transcript_usage_limit_is_idle_and_permission_stays_blocked(tmp_path):
    projects = tmp_path / "claude" / "projects"
    projects.mkdir(parents=True)
    # no sessions/ registry: the state is guessed from the transcript (older Claude Code)
    cases = {
        "hitlimit-1111-4111-8111-111111111111": ([_limit()], AGE, "idle"),
        "apierror-2222-4222-8222-222222222222": (
            [_limit('API Error: 429 {"type":"error","error":{"type":"rate_limit_error"}}')], AGE, "idle"),
        # an error the session got over, or that only a side entry mentions, is not a stop
        "recover1-3333-4333-8333-333333333333": ([_limit("API Error: 429 rate_limit_error"), _turn()], AGE, "blocked"),
        "sideline-4444-4444-8444-444444444444": (
            [_turn(), {"type": "system", "cwd": CWD, "error": "rate_limit_error"}], AGE, "blocked"),
        "mislead5-5555-4555-8555-555555555555": (
            [_turn(text="Rate limit exceeded is what the API returns.")], AGE, "blocked"),
        "asksuser-6666-4666-8666-666666666666": ([_turn(tools=("AskUserQuestion",))], AGE, "asks"),
        "escstop1-7777-4777-8777-777777777777": ([_user("[Request interrupted by user]")], AGE, "idle"),
        "prompt12-8888-4888-8888-888888888888": ([_user(PROMPT)], 5, "working"),
        "resumed1-9999-4999-8999-999999999999": ([_limit(), _user("continue")], 5, "working"),
    }
    for sid, (events, age, _) in cases.items():
        _session(projects, sid, events, age)
    got = _states(sessions_scan.scan(projects))
    assert {sid[:8]: state for sid, (*_, state) in cases.items()} == {sid[:8]: got[sid[:8]] for sid in cases}


def test_agy_transcript_usage_limit_is_idle_and_permission_stays_blocked(monkeypatch, tmp_path):
    projects = tmp_path / "projects"
    projects.mkdir()
    agy = tmp_path / "agy"
    cases = {
        "11111111-2222-4333-8444-555555555555": (
            [_turn(text="You have reached the usage limit. Try again later.", tools=())], 5, "idle"),  # idle at once
        "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee": ([_turn()], AGE, "blocked"),
        "bbbbbbbb-cccc-4ddd-8eee-ffffffffffff": (
            [_turn(text="Rate limit reached in the tests, let me look.")], AGE, "blocked"),
        "cccccccc-dddd-4eee-8fff-000000000000": ([_user(PROMPT)], 5, "working"),
    }
    for sid, (events, age, _) in cases.items():
        _write(agy / "proj" / f"{sid}.jsonl", events, age)
    monkeypatch.setattr(sessions_scan, "CLAUDE", projects)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {sid: os.getpid() for sid in cases})
    got = _states(sessions_scan.scan(projects))
    assert {sid[:8]: state for sid, (*_, state) in cases.items()} == {sid[:8]: got[sid[:8]] for sid in cases}
