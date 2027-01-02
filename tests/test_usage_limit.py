"""Overview sessions: a session stopped on a usage limit is idle, not waiting for a permission.

The limit entries are made up, for Claude Code and for agy: an `isApiErrorMessage` entry holding the limit banner. No
real transcript of a session stopped on a limit was read, so these tests do not show what either harness writes."""
import json
import os
import time

import pytest

from overview import sessions_scan

SID = "0a1b2c3d-1111-2222-3333-444455556666"
CWD = "/tmp/project"
PROMPT = {"type": "user", "cwd": CWD, "message": {"content": "do it"}}
TOOL = {"type": "assistant", "cwd": CWD, "message": {"stop_reason": "tool_use", "content": [{"type": "tool_use", "name": "Task", "input": {}}]}}
BANNER = "You've hit your session limit · resets 5pm"
NOTICE = {"type": "assistant", "cwd": CWD, "isApiErrorMessage": True,
          "message": {"stop_reason": "stop_sequence", "content": [{"type": "text", "text": BANNER}]}}
SIDECHAIN = {**NOTICE, "isSidechain": True}   # written by a subagent
# the notice after a tool call that never gets its result, as an assistant entry or as a system one
AFTER_TOOL = [NOTICE, {**NOTICE, "type": "system"}]


def write(path, entries, age):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in entries))
    then = time.time() - age
    os.utime(path, (then, then))


def claude_state(tmp_path, entries, age=700, registry=None):
    root = tmp_path / "projects"
    write(root / "p" / f"{SID}.jsonl", entries, age)
    if registry:
        (tmp_path / "sessions").mkdir(exist_ok=True)
        (tmp_path / "sessions" / "1.json").write_text(json.dumps({"sessionId": SID, "pid": os.getpid(), **registry}))
    [session] = sessions_scan.scan(root)
    return session["state"]


def agy_state(tmp_path, monkeypatch, entries, age=700):
    monkeypatch.setattr(sessions_scan, "CLAUDE", tmp_path / "claude")
    monkeypatch.setattr(sessions_scan, "AGY", tmp_path / "agy")
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {SID: os.getpid()})
    write(tmp_path / "agy" / "p" / f"{SID}.jsonl", entries, age)
    [session] = sessions_scan.scan(sessions_scan.CLAUDE)
    return session["state"]


@pytest.mark.parametrize("notice", AFTER_TOOL)
def test_transcript_blocked_becomes_idle(tmp_path, notice):
    assert claude_state(tmp_path, [PROMPT, TOOL]) == "blocked"
    assert claude_state(tmp_path, [PROMPT, TOOL, notice]) == "idle"


@pytest.mark.parametrize("notice", AFTER_TOOL)
def test_agy_blocked_becomes_idle(tmp_path, monkeypatch, notice):
    assert agy_state(tmp_path, monkeypatch, [PROMPT, TOOL]) == "blocked"
    assert agy_state(tmp_path, monkeypatch, [PROMPT, TOOL, notice]) == "idle"


def test_transcript_ending_on_the_notice_is_idle(tmp_path):
    assert claude_state(tmp_path, [PROMPT, NOTICE], age=5) == "idle"


@pytest.mark.parametrize("why", ["permission prompt", "dialog open"])
def test_registry_waiting_on_a_limit_is_idle(tmp_path, why):
    registry = {"status": "waiting", "waitingFor": why}
    assert claude_state(tmp_path, [PROMPT, TOOL, NOTICE], registry=registry) == "idle"


def test_registry_busy_stays_working(tmp_path):
    assert claude_state(tmp_path, [PROMPT, NOTICE], registry={"status": "busy"}) == "working"


def test_real_permission_prompt_after_a_limit_still_blocked(tmp_path):
    registry = {"status": "waiting", "waitingFor": "permission prompt"}
    assert claude_state(tmp_path, [PROMPT, NOTICE, PROMPT, TOOL], registry=registry) == "blocked"


def test_a_subagent_notice_alone_does_not_stop_the_session(tmp_path, monkeypatch):
    assert claude_state(tmp_path, [PROMPT, TOOL, SIDECHAIN]) == "blocked"
    assert agy_state(tmp_path, monkeypatch, [PROMPT, TOOL, SIDECHAIN]) == "blocked"


def test_a_subagent_notice_keeps_the_session_one(tmp_path, monkeypatch):
    assert claude_state(tmp_path, [PROMPT, TOOL, NOTICE, SIDECHAIN]) == "idle"
    assert agy_state(tmp_path, monkeypatch, [PROMPT, TOOL, NOTICE, SIDECHAIN]) == "idle"


def test_the_banner_quoted_by_you_or_the_model_does_not_count(tmp_path):
    quoted = [{**NOTICE, "isApiErrorMessage": False}, {"type": "user", "cwd": CWD, "message": {"content": BANNER}}]
    for entry in quoted:
        assert claude_state(tmp_path, [PROMPT, entry, TOOL]) == "blocked"
        assert claude_state(tmp_path, [PROMPT, TOOL, {**entry, "type": "system"}]) == "blocked"
