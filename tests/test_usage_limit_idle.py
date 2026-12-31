"""A session stopped on a usage limit is idle, not waiting for a permission."""
import json
import os
import time

import pytest

from overview import sessions_scan

TOOL = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}}


def limit(text, **extra):
    # shape of an actual Claude Code transcript entry: model <synthetic>, isApiErrorMessage true, error "rate_limit"
    return {"type": "assistant", "isApiErrorMessage": True,
            "message": {"model": "<synthetic>", "stop_reason": "stop_sequence", "content": [{"type": "text", "text": text}]}, **extra}


def says(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}, *TOOL["message"]["content"]]}}


LIMITS = [
    limit("You've hit your limit · resets 7pm", error="rate_limit"),
    limit("You've hit your weekly limit · resets Monday"),
    limit("Claude AI usage limit reached|1798750800"),
]


def write(folder, entries, age):
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "0123456789.jsonl"
    # the scanner drops the first line of a Claude Code transcript (it may be cut), hence the empty one
    f.write_text("\n".join(json.dumps(e) for e in [{}, {"cwd": "/tmp/demo"}, *entries]) + "\n")
    os.utime(f, (time.time() - age,) * 2)


def registry_state(tmp_path, entries, **session):
    root = tmp_path / "projects"
    write(root / "demo", entries, 900)
    (tmp_path / "sessions").mkdir()
    (tmp_path / "sessions" / "1.json").write_text(json.dumps({"sessionId": "0123456789", "pid": os.getpid(), **session}))
    return [s["state"] for s in sessions_scan.scan(root)]


@pytest.mark.parametrize("entry", LIMITS)
@pytest.mark.parametrize("age", [60, 900, 3600])
def test_transcript_limit_is_idle(tmp_path, entry, age):
    write(tmp_path / "projects" / "demo", [TOOL, entry], age)
    assert [s["state"] for s in sessions_scan.scan(tmp_path / "projects")] == ["idle"]


def test_agy_limit_is_idle(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions_scan, "CLAUDE", tmp_path / "projects")
    monkeypatch.setattr(sessions_scan, "AGY", tmp_path / "agy")
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {"0123456789": os.getpid()})
    write(tmp_path / "agy" / "demo", [TOOL, LIMITS[0]], 10)
    assert [s["state"] for s in sessions_scan.scan(tmp_path / "projects")] == ["idle"]


@pytest.mark.parametrize("why, last", [("usage limit", TOOL), ("dialog open", LIMITS[0])])
def test_registry_limit_is_idle(tmp_path, why, last):
    assert registry_state(tmp_path, [last],status="waiting", waitingFor=why) == ["idle"]


def test_registry_permission_prompt_with_limit_entry_stays_blocked(tmp_path):
    assert registry_state(tmp_path, [LIMITS[0]], status="waiting", waitingFor="permission prompt") == ["blocked"]


@pytest.mark.parametrize("entries", [
    [TOOL],
    [says("checking the usage limit and rate limit handling")],
    [LIMITS[0], {"type": "user", "message": {"content": "continue"}}, TOOL],
])
def test_real_permission_prompt_stays_blocked(tmp_path, entries):
    assert registry_state(tmp_path, entries,status="waiting", waitingFor="permission prompt") == ["blocked"]


def test_unanswered_tool_call_mentioning_limits_stays_blocked(tmp_path):
    write(tmp_path / "projects" / "demo", [says("you've hit your limit: checking the rate limit")], 900)
    assert [s["state"] for s in sessions_scan.scan(tmp_path / "projects")] == ["blocked"]
