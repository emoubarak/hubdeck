"""A session stopped on a usage limit is idle, not waiting for a permission, in the registry and in transcripts.

The JSONL fixtures are raw lines copied from real machine transcripts:
- Claude Code: a bridge-session line followed by the synthetic assistant error line ("You've hit your session limit"),
  and another transcript's "You've hit your weekly limit" error line (with apiError).
- Antigravity: unanswered Read calls followed by the RESOURCE_EXHAUSTED system notice.
"""
import json
import os
import shutil
import time
from pathlib import Path

import pytest

from overview import sessions_scan

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CLAUDE_FIXTURE = FIXTURES / "claude_usage_limit.jsonl"
CLAUDE_LIMIT_FIXTURE = FIXTURES / "claude_usage_limit_api_error.jsonl"
AGY_FIXTURE = FIXTURES / "agy_usage_limit.jsonl"


def transcript(root, name, fixture=None, record=None, age=900):
    folder = root / "project"
    folder.mkdir(parents=True)
    path = folder / unit_filename(name)
    if fixture is not None:
        shutil.copyfile(fixture, path)
    else:
        path.write_text("{}\n" + json.dumps(record) + "\n")
    old = time.time() - age
    os.utime(path, (old, old))
    return path


def unit_filename(name):
    return name if name.endswith(".jsonl") else name + ".jsonl"


def registry(tmp_path, waiting_for):
    reg = tmp_path / "sessions"
    reg.mkdir()
    sid = "22222222-2222-2222-2222-222222222222"
    (reg / "123.json").write_text(json.dumps({"sessionId": sid, "pid": os.getpid(), "status": "waiting", "waitingFor": waiting_for}))
    return sid


@pytest.mark.parametrize("waiting_for", [
    "usage limit",
    "usage_limit_reached",
    "rate limit",
    "weekly limit",
    "session limit",
    "limit reached",
    "quota reached",
])
def test_registry_waiting_on_a_usage_limit_is_idle(tmp_path, waiting_for):
    root = tmp_path / "claude"
    root.mkdir()
    sid = registry(tmp_path, waiting_for)
    transcript(root, sid, fixture=CLAUDE_FIXTURE, age=30)
    sessions = sessions_scan.scan(root=root)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "idle"


def test_registry_waiting_on_a_permission_prompt_is_still_blocked(tmp_path):
    root = tmp_path / "claude"
    root.mkdir()
    sid = registry(tmp_path, "permission prompt")
    transcript(root, sid, fixture=CLAUDE_FIXTURE, age=30)
    sessions = sessions_scan.scan(root=root)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "blocked"


@pytest.mark.parametrize("fixture,name", [
    (CLAUDE_FIXTURE, "f8e50c9c-acf2-496b-9b05-8022849d2db7"),
    (CLAUDE_LIMIT_FIXTURE, "32e2b5f4-5a9c-4845-826f-fc985e35651b"),
])
def test_claude_transcript_usage_limit_is_idle_and_permission_is_blocked(tmp_path, fixture, name):
    root = tmp_path / "claude"
    root.mkdir()
    transcript(root, name, fixture=fixture)
    sessions = sessions_scan.scan(root=root)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "idle"

    blocked_root = tmp_path / "blocked"
    blocked_root.mkdir()
    record = {
        "type": "assistant",
        "isSidechain": False,
        "cwd": "/home/example/repos/demo",
        "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]},
    }
    transcript(blocked_root, "33333333-3333-3333-3333-333333333333", record=record)
    sessions = sessions_scan.scan(root=blocked_root)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "blocked"


def test_claude_assistant_prose_mentioning_usage_limit_with_tool_call_is_blocked(tmp_path):
    root = tmp_path / "claude"
    root.mkdir()
    record = {
        "type": "assistant",
        "isSidechain": False,
        "cwd": "/home/example/repos/demo",
        "message": {
            "content": [
                {"type": "text", "text": "I hit the usage limit / quota, let me check."},
                {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
            ],
        },
    }
    transcript(root, "44444444-4444-4444-4444-444444444444", record=record, age=900)
    sessions = sessions_scan.scan(root=root)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "blocked"


def test_agy_transcript_quota_notice_is_idle(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    claude.mkdir()
    agy = tmp_path / "agy"
    (agy / "project").mkdir(parents=True)
    sid = "bf95857f-54c6-4586-bde6-e85c2e433575"
    path = agy / "project" / f"{sid}.jsonl"
    shutil.copyfile(AGY_FIXTURE, path)
    old = time.time() - 900
    os.utime(path, (old, old))
    monkeypatch.setattr(sessions_scan, "CLAUDE", claude)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {sid: os.getpid()})
    sessions = sessions_scan.scan(root=claude)
    assert len(sessions) == 1
    assert sessions[0]["state"] == "idle"
