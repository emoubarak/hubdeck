"""Sessions stopped on a usage limit are idle, not waiting for a permission (registry and transcript paths).

Fixtures are redacted shapes of real transcripts found in ~/.claude/projects and
~/.local/share/agy/projects, and of ~/.claude/sessions/<pid>.json.
"""
import json
import os
import time

from overview import sessions_scan


def _write_lines(path, lines, age=900):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    t = time.time() - age
    os.utime(path, (t, t))


def _write_claude(root, sid, lines, age=900):
    first = {"type": "user", "cwd": "/tmp/demo", "sessionId": sid,
             "message": {"role": "user", "content": "start"}}
    _write_lines(root / "proj" / f"{sid}.jsonl", [first, *lines], age=age)


def _registry_entry(sid, status, waiting_for=None):
    # fields from a real ~/.claude/sessions/<pid>.json, values redacted
    d = {
        "pid": os.getpid(), "sessionId": sid, "cwd": "/tmp/demo",
        "startedAt": 1798610261992, "procStart": "36547904", "version": "2.1.358",
        "peerProtocol": 1, "kind": "interactive", "entrypoint": "cli",
        "asksForConvertedSkills": None, "name": "demo", "nameSource": "auto",
        "status": status, "updatedAt": 1798610702420, "statusUpdatedAt": 1798610702420,
        "promptedAt": 1798610581948,
    }
    if waiting_for is not None:
        d["waitingFor"] = waiting_for
    return d


def _tool_call(cwd="/tmp/demo", ts="2026-10-04T19:34:50.637Z"):
    return {
        "parentUuid": "5ce53d68-1b77-477d-a3ad-f53042c70b85", "isSidechain": False,
        "type": "assistant", "uuid": "07cd2f43-60b6-423d-b6cd-838122507f90",
        "timestamp": ts, "sessionId": "s", "cwd": cwd,
        "message": {"model": "claude-fable-5-1", "role": "assistant", "stop_reason": "tool_use",
                    "content": [{"type": "tool_use", "id": "toolu_1", "name": "Bash",
                                 "input": {"command": "ls"}}]},
    }


def _synthetic_limit(cwd="/tmp/demo", text="You've hit your weekly limit · resets Nov 25, 6pm (Europe/Paris)"):
    # redacted from a real assistant entry with model <synthetic>
    return {
        "parentUuid": "61944dfb-79e1-404a-bac6-899360d4d9b3", "isSidechain": False,
        "type": "assistant", "uuid": "a27df7c7-0a77-46dc-8d75-69c4044624e7",
        "timestamp": "2026-11-19T23:02:17.274Z", "sessionId": "s", "cwd": cwd,
        "message": {"model": "<synthetic>", "role": "assistant", "stop_reason": "stop_sequence",
                    "type": "message",
                    "content": [{"type": "text", "text": text}]},
        "error": "rate_limit", "isApiErrorMessage": True, "apiErrorStatus": 429,
        "apiError": "usage_limit_reached", "apiErrorType": "rate_limit_error",
    }


def _system_api_error(cwd="/tmp/demo",
                      message='429 {"type":"error","error":{"type":"rate_limit_error",'
                              '"message":"Provider returned error","error_type":"rate_limit_exceeded"}}'):
    # redacted from a real type=system/subtype=api_error entry
    return {
        "parentUuid": "82d8be09-6ba2-4606-9082-2f456a23416b", "isSidechain": False,
        "type": "system", "subtype": "api_error", "level": "error",
        "error": {"message": message},
        "retryInMs": 542, "retryAttempt": 1, "maxRetries": 10, "source": "request_retry",
        "timestamp": "2026-10-18T21:22:53.314Z", "uuid": "fa4760ef-7852-4f81-ad5e-a5d2cb664c2a",
        "sessionId": "s", "cwd": cwd,
    }


def test_registry_waiting_on_usage_limit_is_idle(tmp_path):
    root = tmp_path / "projects"
    reg = tmp_path / "sessions"
    reg.mkdir()
    sid = "usage-limit"
    _write_claude(root, sid, [_tool_call()], age=5)
    (reg / f"{sid}.json").write_text(json.dumps(_registry_entry(sid, "waiting", "usage limit")))
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "idle"


def test_registry_permission_wait_is_still_blocked(tmp_path):
    root = tmp_path / "projects"
    reg = tmp_path / "sessions"
    reg.mkdir()
    sid = "permission-wait"
    _write_claude(root, sid, [_tool_call()], age=5)
    (reg / f"{sid}.json").write_text(json.dumps(_registry_entry(sid, "waiting", "permission")))
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "blocked"


def test_claude_synthetic_api_limit_is_idle(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-synthetic-limit"
    _write_claude(root, sid, [_tool_call(), _synthetic_limit()])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "idle"


def test_claude_system_api_error_limit_after_tool_call_is_idle(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-system-api-error"
    _write_claude(root, sid, [_tool_call(), _system_api_error()])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "idle"


def test_claude_system_notice_mentioning_limit_does_not_become_idle(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-system-informational"
    notice = {
        "parentUuid": "c296e851-b39b-46cc-a4e8-cf82e41d793c", "isSidechain": False,
        "type": "system", "subtype": "informational",
        "content": "Goal paused · usage limit reached · continues automatically when it resets",
        "isMeta": False, "timestamp": "2026-10-04T19:36:02.499Z",
        "uuid": "01926752-b8dd-49dc-8ca4-621f1a7fe1de", "level": "notice",
        "sessionId": "s", "cwd": "/tmp/demo",
    }
    _write_claude(root, sid, [_tool_call(), notice])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "blocked"


def test_claude_meta_limit_release_note_does_not_become_idle(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-meta-release"
    meta = {
        "parentUuid": "560bd20c-62dd-432f-9cda-05262ca06b34", "isSidechain": False,
        "type": "user", "isMeta": True, "turnCompanion": True, "usageLimitNote": "release",
        "message": {"role": "user",
                    "content": "[Earlier usage-limit notes no longer apply. Continue working normally. Don't mention this to the user.]"},
        "uuid": "61944dfb-79e1-404a-bac6-899360d4d9b3",
        "timestamp": "2026-10-04T19:36:00.565Z", "sessionId": "s", "cwd": "/tmp/demo",
    }
    _write_claude(root, sid, [_tool_call(), meta])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] != "idle"


def test_claude_transcript_prose_mentioning_limit_stays_blocked(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-prose-limit"
    prose = {
        "type": "assistant", "isSidechain": False, "cwd": "/tmp/demo", "sessionId": "s",
        "message": {"role": "assistant", "stop_reason": "tool_use",
                    "content": [{"type": "text",
                                 "text": "The usage limit and quota are fine, running the check."},
                                {"type": "tool_use", "id": "toolu_1", "name": "Bash",
                                 "input": {"command": "ls"}}]},
    }
    _write_claude(root, sid, [prose])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "blocked"


def test_claude_result_error_subtype_limit_is_idle(tmp_path):
    root = tmp_path / "projects"
    sid = "claude-result-limit"
    result = {
        "type": "result", "subtype": "error_during_execution", "is_error": True,
        "result": "You've hit your usage limit",
    }
    _write_claude(root, sid, [_tool_call(), result])
    out = sessions_scan.scan(root=root)
    assert out[0]["state"] == "idle"


def test_agy_meta_quota_notice_is_idle(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    agy = tmp_path / "agy"
    claude.mkdir()
    agy.mkdir()
    sid = "agy-exhausted"
    notice = {
        "type": "user", "isMeta": True, "timestamp": "2026-12-18T22:15:06Z",
        "cwd": "/tmp/demo", "sessionId": sid,
        "message": {"role": "user", "content": [{"type": "text", "text":
            "<The following is a <SYSTEM_MESSAGE> not actually sent by the user.\n\n"
            "<SYSTEM_MESSAGE>\n[Message] timestamp=2026-12-18T22:15:05Z sender=system "
            "priority=MESSAGE_PRIORITY_HIGH content=The subagent with id \"c9a82e3c\" "
            "encountered an error and has either stopped or failed to start execution: "
            "RESOURCE_EXHAUSTED (code 429): Third-party quota reached. Please switch to "
            "Gemini models or upgrade your subscription to increase your limits. "
            "Resets in 162h41m37s.\n</SYSTEM_MESSAGE>"}]},
    }
    _write_lines(agy / "proj" / f"{sid}.jsonl", [_tool_call(), notice])
    monkeypatch.setattr(sessions_scan, "CLAUDE", claude)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {sid: 1234})
    out = sessions_scan.scan(root=claude)
    assert out[0]["state"] == "idle"


def test_agy_meta_mentioning_limit_without_error_stays_blocked(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    agy = tmp_path / "agy"
    claude.mkdir()
    agy.mkdir()
    sid = "agy-meta-limit"
    meta = {
        "type": "user", "isMeta": True, "timestamp": "2026-12-18T22:15:06Z",
        "cwd": "/tmp/demo", "sessionId": sid,
        "message": {"role": "user", "content": [{"type": "text", "text":
            "Command exited with code 0.\n\nCommand output:\n6000 token limit reached in docs\n"}]},
    }
    _write_lines(agy / "proj" / f"{sid}.jsonl", [_tool_call(), meta])
    monkeypatch.setattr(sessions_scan, "CLAUDE", claude)
    monkeypatch.setattr(sessions_scan, "AGY", agy)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {sid: 1234})
    out = sessions_scan.scan(root=claude)
    assert out[0]["state"] == "blocked"
