"""A session stopped on a usage limit is idle, not waiting for a permission."""
import json
import os
import time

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
    return {"type": "assistant", "cwd": "/home/me/repos/me/app",
            "message": {"role": "assistant", "content": content, "stop_reason": "tool_use" if tools else "stop_sequence"}, **extra}


def test_registry_waiting_on_usage_limit_is_idle_and_permission_stays_blocked(tmp_path, monkeypatch):
    root = tmp_path / "claude" / "projects"
    sessions = root.parent / "sessions"
    sessions.mkdir(parents=True)
    stem = "11111111-1111-1111-1111-111111111111"
    write_transcript(root, stem, [assistant("working")], age=120)
    reg = sessions / f"{os.getpid()}.json"
    reg.write_text(json.dumps({"sessionId": stem, "pid": os.getpid(), "status": "waiting", "waitingFor": "usage limit"}))
    assert sessions_scan.scan(root)[0]["state"] == "idle"
    reg.write_text(json.dumps({"sessionId": stem, "pid": os.getpid(), "status": "waiting", "waitingFor": "permission prompt"}))
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_transcript_stopped_on_usage_limit_is_idle(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "22222222-2222-2222-2222-222222222222"
    write_transcript(root, stem, [
        assistant("You've hit your weekly limit · resets 7pm (Europe/Paris)", tools=("Bash",)),
    ])
    assert sessions_scan.scan(root)[0]["state"] == "idle"


def test_claude_transcript_pending_tool_with_normal_text_is_blocked(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "44444444-4444-4444-4444-444444444444"
    write_transcript(root, stem, [
        assistant("Let me check the current status.", tools=("Bash",)),
    ])
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_transcript_prose_mentioning_rate_limit_is_blocked(tmp_path):
    root = tmp_path / "claude" / "projects"
    stem = "55555555-5555-5555-5555-555555555555"
    write_transcript(root, stem, [
        assistant("The logs show rate limit reached on the upstream call, so I will add a retry.", tools=("Bash",)),
    ])
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_agy_transcript_stopped_on_usage_limit_is_idle(tmp_path, monkeypatch):
    root = tmp_path / "claude" / "projects"
    root.mkdir(parents=True)
    agy = tmp_path / "agy"
    stem = "33333333-3333-3333-3333-333333333333"
    write_transcript(agy, stem, [assistant("You've hit your usage limit · resets 7pm", tools=("Bash",))])
    monkeypatch.setattr(sessions_scan, "CLAUDE", root)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {stem: os.getpid()})
    assert sessions_scan.scan(root)[0]["state"] == "idle"
