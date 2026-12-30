"""Overview sessions: a session stopped on a usage limit is idle, not waiting for a permission."""
import importlib.util
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("sessions_scan", ROOT / "overview" / "sessions_scan.py")
sessions_scan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sessions_scan)


def write_jsonl(path, rows, age):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    t = time.time() - age
    os.utime(path, (t, t))
    return path


def registry(root, session_id, status, waiting_for):
    reg = root.parent / "sessions"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / f"{os.getpid()}.json").write_text(json.dumps({
        "sessionId": session_id, "pid": os.getpid(), "status": status, "waitingFor": waiting_for,
    }))


def transcript(root, session_id="abcdef12", age=1200):
    rows = [
        {"type": "assistant", "cwd": "/home/me/projects/demo", "message": {"content": [{"type": "text", "text": "starting"}]}},
        {"type": "assistant", "cwd": "/home/me/projects/demo", "message": {
            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}],
        }},
    ]
    return write_jsonl(root / "demo" / f"{session_id}.jsonl", rows, age)


def scan_one(tmp_path):
    root = tmp_path / "projects"
    out = sessions_scan.scan(root=root)
    assert len(out) == 1, out
    return out[0]


def test_registry_waiting_on_usage_limit_is_idle(tmp_path):
    root = tmp_path / "projects"
    transcript(root)
    registry(root, "abcdef12", "waiting", "usage limit")
    assert scan_one(tmp_path)["state"] == "idle"


def test_registry_waiting_on_permission_is_still_blocked(tmp_path):
    root = tmp_path / "projects"
    transcript(root)
    registry(root, "abcdef12", "waiting", "permission")
    assert scan_one(tmp_path)["state"] == "blocked"


def test_transcript_usage_limit_notice_is_idle(tmp_path):
    root = tmp_path / "projects"
    rows = [
        {"type": "assistant", "cwd": "/home/me/projects/demo", "message": {"content": [{"type": "text", "text": "working"}]}},
        {"type": "assistant", "cwd": "/home/me/projects/demo", "message": {
            "stop_reason": "stop_sequence",
            "content": [{"type": "text", "text": "<synthetic>You've hit your limit · resets 3pm (UTC)"}],
        }},
    ]
    write_jsonl(root / "demo" / "abcdef12.jsonl", rows, 1200)
    assert scan_one(tmp_path)["state"] == "idle"


def test_transcript_unanswered_tool_call_is_still_blocked(tmp_path):
    root = tmp_path / "projects"
    transcript(root)
    assert scan_one(tmp_path)["state"] == "blocked"


def test_transcript_tool_call_in_rate_limit_path_or_command_is_still_blocked(tmp_path):
    cases = [
        ("/home/me/rate-limit/demo", "ls"),
        ("/home/me/projects/demo", "curl -sS http://localhost/demo && echo 'rate limit 429'"),
    ]
    for i, (cwd, command) in enumerate(cases):
        root = tmp_path / f"projects-{i}"
        rows = [
            {"type": "assistant", "cwd": cwd, "message": {"content": [{"type": "text", "text": "starting"}]}},
            {"type": "assistant", "cwd": cwd, "message": {
                "content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}],
            }},
        ]
        write_jsonl(root / "demo" / "abcdef12.jsonl", rows, 1200)
        out = sessions_scan.scan(root=root)
        assert len(out) == 1, out
        assert out[0]["state"] == "blocked", (cwd, command, out[0])


def test_agy_transcript_resource_exhausted_is_idle(tmp_path):
    root = tmp_path / "claude-projects"
    agy = tmp_path / "agy-projects"
    rows = [
        {"type": "assistant", "cwd": "/home/me/projects/demo", "message": {
            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}],
        }},
        {"type": "meta", "cwd": "/home/me/projects/demo", "message": {"content": "RESOURCE_EXHAUSTED (code 429)"}},
    ]
    write_jsonl(agy / "demo" / "abcdef12.jsonl", rows, 1200)
    old = (sessions_scan.CLAUDE, sessions_scan.AGY, sessions_scan.live_agy)
    sessions_scan.CLAUDE, sessions_scan.AGY = root, agy
    sessions_scan.live_agy = lambda: {"abcdef12": os.getpid()}
    try:
        out = sessions_scan.scan(root=root)
        assert len(out) == 1, out
        assert out[0]["state"] == "idle"
    finally:
        sessions_scan.CLAUDE, sessions_scan.AGY, sessions_scan.live_agy = old
