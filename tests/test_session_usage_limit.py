"""Overview sessions: a session stopped on a usage limit is idle, not waiting for a permission (registry and transcript)."""
import json
import os

from overview import sessions_scan


def _write(root, sid, entries, age=5, project="-proj"):
    folder = root / project
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{sid}.jsonl"
    # scan drops the first line when reading a short file; keep a harmless header
    lines = [json.dumps({"type": "summary"})] + [json.dumps(e, ensure_ascii=False) for e in entries]
    f.write_text("\n".join(lines) + "\n")
    old = f.stat().st_mtime - age
    os.utime(f, (old, old))
    return f


def _assistant_tool(cwd):
    return {"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}], "stop_reason": "tool_use"}}


def _registry(root, sid, waiting_for):
    reg = root.parent / "sessions"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / f"{os.getpid()}.json").write_text(json.dumps({
        "pid": os.getpid(), "sessionId": sid, "status": "waiting", "waitingFor": waiting_for}))


def _cwd(tmp_path):
    return str(tmp_path / "repos" / "demo")


def test_registry_waiting_usage_limit_is_idle_and_permission_stays_blocked(tmp_path):
    cwd = _cwd(tmp_path)
    for name, why, expected in [
        ("limit", "usage limited", "idle"),
        ("reach", "usage limit reached", "idle"),
        ("permission", "permission prompt", "blocked"),
    ]:
        root = tmp_path / name / "projects"
        sid = f"{name}-session"
        _write(root, sid, [{"type": "assistant", "cwd": cwd, "message": {
            "role": "assistant", "content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn"}}])
        _registry(root, sid, why)
        got = sessions_scan.scan(root=root)
        assert got and got[0]["state"] == expected, (why, got)


def test_claude_usage_limit_error_transcript_is_idle(tmp_path):
    cwd = _cwd(tmp_path)
    root = tmp_path / "limit" / "projects"
    f = _write(root, "claude-limit", [
        _assistant_tool(cwd),
        {"type": "assistant", "cwd": cwd, "isApiErrorMessage": True, "apiError": "usage_limit_reached", "error": "rate_limit",
         "message": {"role": "assistant", "model": "<synthetic>", "stop_reason": "stop_sequence",
                     "content": [{"type": "text", "text": "You've hit your weekly limit · resets Oct 14, 7pm (Europe/Paris)"}]}},
    ])
    got = sessions_scan.scan(root=root)
    assert got and got[0]["id"] == f.stem[:8] and got[0]["state"] == "idle", got


def test_claude_usage_limit_notice_after_unanswered_tool_is_idle(tmp_path):
    cwd = _cwd(tmp_path)
    root = tmp_path / "notice" / "projects"
    _write(root, "claude-notice", [
        _assistant_tool(cwd),
        {"type": "system", "subtype": "informational", "level": "notice", "cwd": cwd,
         "content": "Usage limit reached · continuing automatically at 5:40am · esc to cancel"},
    ], age=700)
    got = sessions_scan.scan(root=root)
    assert got and got[0]["state"] == "idle", got


def test_claude_permission_prompt_transcript_stays_blocked(tmp_path):
    cwd = _cwd(tmp_path)
    root = tmp_path / "permission" / "projects"
    _write(root, "claude-permission", [_assistant_tool(cwd)], age=700)
    got = sessions_scan.scan(root=root)
    assert got and got[0]["state"] == "blocked", got


def test_agy_usage_limit_transcript_is_idle(tmp_path, monkeypatch):
    cwd = _cwd(tmp_path)
    claude_root = tmp_path / "claude" / "projects"
    claude_root.mkdir(parents=True)
    agy_root = tmp_path / "agy" / "projects"
    sid = "agy-limit-session"
    _write(agy_root, sid, [
        _assistant_tool(cwd),
        {"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": [
            {"type": "text", "text": "Usage limit reached"}]}},
    ])
    _write(agy_root, "agy-notice", [
        _assistant_tool(cwd),
        {"type": "system", "subtype": "informational", "level": "notice", "cwd": cwd,
         "content": "Usage limit reached · continuing automatically at 5:40am · esc to cancel"},
    ], age=700, project="-other")
    monkeypatch.setattr(sessions_scan, "CLAUDE", claude_root)
    monkeypatch.setattr(sessions_scan, "AGY", agy_root)
    monkeypatch.setattr(sessions_scan, "live_agy", lambda: {sid: os.getpid(), "agy-notice": os.getpid()})
    got = {s["id"]: s["state"] for s in sessions_scan.scan(root=claude_root)}
    assert got == {sid[:8]: "idle", "agy-noti": "idle"}, got
