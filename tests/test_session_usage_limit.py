"""Overview sessions: a session stopped on a usage limit is idle, not waiting for a permission.

The transcript messages below are the real Claude Code and Antigravity shapes seen in ~/.claude/projects and
~/.local/share/agy/projects on this machine, with the paths and ids anonymized.
"""
import json
import os
import time

from overview import sessions_scan

SID = "11111111-2222-3333-4444-555555555555"
CWD = "/home/user/repos/demo/app"


def transcript(folder, sid, *entries):
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{sid}.jsonl"
    # the scanner drops the first line because it reads a tail window of a live transcript
    f.write_text("\n".join(json.dumps(x) for x in ({"type": "summary"}, *entries)) + "\n")
    return f


def age(f, seconds):
    t = time.time() - seconds
    os.utime(f, (t, t))


def claude_assistant(*content, stop_reason):
    return {"type": "assistant", "cwd": CWD, "isSidechain": False,
            "message": {"model": "claude-opus-5-5", "role": "assistant", "stop_reason": stop_reason, "content": list(content)}}


def test_registry_usage_limit_is_idle_and_permission_is_blocked(tmp_path):
    root, reg = tmp_path / "claude", tmp_path / "sessions"
    reg.mkdir()
    regular = transcript(root / "proj", SID,
                         {"type": "user", "cwd": CWD, "message": {"role": "user", "content": "go"}},
                         claude_assistant({"type": "text", "text": "Working."}, stop_reason="end_turn"))
    age(regular, 5)
    # real Claude Code limit wording, shown in its transcripts, used as the waiting reason
    for why in ("You've hit your 5-hour limit \u00b7 resets 6:40pm (Europe/Paris)",
                "You've hit your weekly limit \u00b7 resets Nov 25, 6pm (Europe/Paris)",
                "You've hit your session limit \u00b7 resets 10:50am (Europe/Paris)"):
        (reg / "1.json").write_text(json.dumps({"pid": os.getpid(), "sessionId": SID, "cwd": CWD,
                                                "kind": "interactive", "status": "waiting", "waitingFor": why}))
        assert sessions_scan.scan(root)[0]["state"] == "idle"

    (reg / "1.json").write_text(json.dumps({"pid": os.getpid(), "sessionId": SID, "cwd": CWD,
                                            "kind": "interactive", "status": "waiting", "waitingFor": "permission prompt"}))
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_transcript_usage_limit_is_idle_after_thirty_minutes(tmp_path):
    for i, notice in enumerate((
        "You've hit your weekly limit \u00b7 resets Nov 25, 6pm (Europe/Paris)",
        "You've hit your 5-hour limit \u00b7 resets 6:40pm (Europe/Paris)",
        "You've hit your session limit \u00b7 resets 10:50am (Europe/Paris)",
    )):
        root = tmp_path / f"claude{i}"
        f = transcript(root / "proj", SID,
                       {"type": "user", "cwd": CWD, "message": {"role": "user", "content": "continue"}},
                       {"type": "assistant", "cwd": CWD, "isSidechain": False,
                        "message": {"model": "<synthetic>", "role": "assistant", "stop_reason": "stop_sequence",
                                    "stop_sequence": "",
                                    "content": [{"type": "text", "text": notice}]}})
        age(f, 2000)
        assert [(s["id"], s["state"]) for s in sessions_scan.scan(root)] == [(SID[:8], "idle")]


def test_claude_transcript_unanswered_tool_without_limit_is_blocked(tmp_path):
    root = tmp_path / "claude"
    f = transcript(root / "proj", SID,
                   {"type": "user", "cwd": CWD, "message": {"role": "user", "content": "run it"}},
                   claude_assistant({"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}},
                                    stop_reason="tool_use"))
    age(f, 700)
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_claude_transcript_limit_text_with_tool_use_stays_blocked(tmp_path):
    root = tmp_path / "claude"
    f = transcript(root / "proj", SID,
                   {"type": "user", "cwd": CWD, "message": {"role": "user", "content": "check the limit text"}},
                   claude_assistant({"type": "text", "text": "You've hit your session limit meaning the quota ran out."},
                                    {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}},
                                    stop_reason="tool_use"))
    age(f, 700)
    assert sessions_scan.scan(root)[0]["state"] == "blocked"


def test_agy_transcript_quota_error_is_idle(tmp_path, monkeypatch):
    claude, agy = tmp_path / "claude", tmp_path / "agy"
    claude.mkdir()
    monkeypatch.setattr(sessions_scan, "CLAUDE", claude)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {SID: os.getpid()})
    f = transcript(agy / "proj", SID,
                   {"type": "assistant", "cwd": CWD, "sessionId": SID,
                    "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}]}},
                   {"type": "user", "isMeta": True, "cwd": CWD, "sessionId": SID,
                    "message": {"role": "user", "content": [{"type": "text", "text": (
                        "<The following is a <SYSTEM_MESSAGE> not actually sent by the user. "
                        "[Message] sender=system priority=MESSAGE_PRIORITY_HIGH content=The subagent "
                        "encountered an error and has either stopped or failed to start execution: "
                        "RESOURCE_EXHAUSTED (code 429): Individual quota reached. Resets in 1h45m55s.</SYSTEM_MESSAGE>"
                    )}]}})
    age(f, 700)
    assert sessions_scan.scan(claude)[0]["state"] == "idle"
