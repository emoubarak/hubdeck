"""A session stopped on a usage limit is idle, not waiting for a permission."""
import json
import os
import time

import pytest

from overview import sessions_scan


def write_transcript(root, stem, records, age=3600):
    path = root / "project" / f"{stem}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    first = {"type": "user", "cwd": "/home/me/repos/me/app", "message": {"role": "user", "content": "go"}}
    path.write_text("\n".join(json.dumps(r) for r in [first, *records]) + "\n")
    old = time.time() - age
    os.utime(path, (old, old))
    return path


def assistant(text=None, tools=(), **extra):
    content = [{"type": "text", "text": text}] if text else []
    content += [{"type": "tool_use", "id": f"t{i}", "name": name, "input": {}} for i, name in enumerate(tools)]
    message = {"role": "assistant", "content": content, "stop_reason": "tool_use" if tools else "stop_sequence"}
    return {"type": "assistant", "cwd": "/home/me/repos/me/app", "message": message, **extra}


def agy_limit_notice():
    # exact shape from an actual Antigravity transcript where the model hit its quota
    text = (
        "<The following is a <SYSTEM_MESSAGE> not actually sent by the user. It is provided by the system as "
        "important information to pay attention to.\n\n<SYSTEM_MESSAGE>\n[Message] timestamp=2026-12-29T04:59:20Z "
        "sender=system priority=MESSAGE_PRIORITY_HIGH content=The subagent Batch A UI Migrator (self) with id "
        '"d2bbdb9a-fa1b-4990-b790-18410c8d1da6" encountered an error and has either stopped or failed to start '
        "execution: RESOURCE_EXHAUSTED (code 429): Individual quota reached. Please upgrade your subscription to "
        "increase your limits. Resets in 1h45m55s.\n</SYSTEM_MESSAGE>"
    )
    return {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{"type": "text", "text": text}]}}


@pytest.mark.parametrize("why", ["usage limit", "usage limit reached", "usage_limit_reached", "rate limit"])
def test_registry_waiting_on_usage_limit_is_idle_and_permission_stays_blocked(tmp_path, why):
    root = tmp_path / "claude" / "projects"
    sessions = root.parent / "sessions"
    sessions.mkdir(parents=True)
    stem = "11111111-1111-1111-1111-111111111111"
    write_transcript(root, stem, [assistant("working")], age=120)
    reg = sessions / f"{os.getpid()}.json"
    reg.write_text(json.dumps({"sessionId": stem, "pid": os.getpid(), "status": "waiting", "waitingFor": why}))
    assert sessions_scan.scan(root)[0]["state"] == "idle"
    reg.write_text(json.dumps({"sessionId": stem, "pid": os.getpid(), "status": "waiting", "waitingFor": "permission prompt"}))
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_transcript_stopped_on_usage_limit_is_idle(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "22222222-2222-2222-2222-222222222222"
    write_transcript(root, stem, [
        assistant("You've hit your weekly limit · resets Nov 25, 6pm (Europe/Paris)",
                  apiError="usage_limit_reached", isApiErrorMessage=True, apiErrorStatus=429, apiErrorType="rate_limit_error"),
    ], age=120)
    assert sessions_scan.scan(root)[0]["state"] == "idle"


def test_claude_session_limit_shape_without_api_error_is_idle(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "66666666-6666-6666-6666-666666666666"
    write_transcript(root, stem, [
        assistant("You've hit your session limit · resets 10:50am (Europe/Paris)",
                  isApiErrorMessage=True, apiErrorStatus=429),
    ], age=120)
    assert sessions_scan.scan(root)[0]["state"] == "idle"


def test_claude_pending_tool_with_normal_text_is_blocked(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "44444444-4444-4444-4444-444444444444"
    write_transcript(root, stem, [
        assistant("Let me check the current status.", tools=("Bash",)),
    ])
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_prose_mentioning_rate_limit_is_blocked(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "55555555-5555-5555-5555-555555555555"
    write_transcript(root, stem, [
        assistant("The logs show rate limit reached on the upstream call, so I will add a retry.", tools=("Bash",)),
    ])
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_limit_prefixed_fresh_pending_tool_stays_working(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "77777777-7777-7777-7777-777777777777"
    write_transcript(root, stem, [
        assistant("You've hit your weekly limit · continuing with a pending tool", tools=("Bash",)),
    ], age=120)
    assert sessions_scan.scan(root)[0]["state"] == "working"


def test_claude_limit_prefixed_old_pending_tool_is_idle(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "88888888-8888-8888-8888-888888888888"
    write_transcript(root, stem, [
        assistant("You've hit your weekly limit · stopped", tools=("Bash",)),
    ], age=3600)
    assert sessions_scan.scan(root)[0]["state"] == "idle"


def test_claude_limit_prefixed_question_tool_stays_asks(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "99999999-9999-9999-9999-999999999999"
    write_transcript(root, stem, [
        assistant("You've hit your weekly limit · which option?", tools=("AskUserQuestion",)),
    ], age=3600)
    assert sessions_scan.scan(root)[0]["state"] == "asks"


def test_agy_transcript_limit_notice_is_idle(tmp_path, monkeypatch):
    root = tmp_path / "claude" / "projects"
    root.mkdir(parents=True)
    agy = tmp_path / "agy"
    stem = "33333333-3333-3333-3333-333333333333"
    write_transcript(agy, stem, [
        assistant("Let me run the checks.", tools=("Bash",)),
        agy_limit_notice(),
    ])
    monkeypatch.setattr(sessions_scan, "CLAUDE", root)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {stem: os.getpid()})
    assert sessions_scan.scan(root)[0]["state"] == "idle"


def test_agy_limit_prefixed_fresh_pending_tool_stays_working(tmp_path, monkeypatch):
    root = tmp_path / "claude" / "projects"
    root.mkdir(parents=True)
    agy = tmp_path / "agy"
    stem = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    write_transcript(agy, stem, [
        assistant("You've hit your weekly limit · continuing with a pending tool", tools=("Bash",)),
    ], age=10)
    monkeypatch.setattr(sessions_scan, "CLAUDE", root)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {stem: os.getpid()})
    assert sessions_scan.scan(root)[0]["state"] == "working"


def test_agy_limit_prefixed_question_tool_stays_asks(tmp_path, monkeypatch):
    root = tmp_path / "claude" / "projects"
    root.mkdir(parents=True)
    agy = tmp_path / "agy"
    stem = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    write_transcript(agy, stem, [
        assistant("You've hit your weekly limit · which option?", tools=("AskUserQuestion",)),
    ], age=3600)
    monkeypatch.setattr(sessions_scan, "CLAUDE", root)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {stem: os.getpid()})
    assert sessions_scan.scan(root)[0]["state"] == "asks"
