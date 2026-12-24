"""The model behind translation and Harness summaries: the older command keys first, else [engine]; no default."""
import json
import sys

import pytest

FAKE = [sys.executable, "-c", "import json,sys; print(json.dumps({'args': sys.argv[1:], 'stdin': sys.stdin.read()}))"]
FENCED = [sys.executable, "-c", "print('```json'); print('{\"Bonjour\": \"Hello\"}'); print('```')"]


def test_the_translate_command_keeps_its_arguments(monkeypatch):
    from overview import state
    answer = json.loads(state._ask_translation({"command": FAKE}, "PROMPT", '["a"]'))
    assert answer["args"] == ["PROMPT", '["a"]']


def test_translation_through_the_engine(monkeypatch, tmp_path):
    import config
    from overview import state
    monkeypatch.setattr(config, "CONFIG", {"engine": {"type": "command", "command": FENCED}})
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(state, "cfg", lambda name: {})
    assert state._translate(["Bonjour"]) == {"Bonjour": "Hello"}


def test_summaries_need_a_model(monkeypatch):
    import config
    from harness import db
    monkeypatch.setattr(config, "CONFIG", {})
    with pytest.raises(SystemExit, match="no engine configured"):
        db.ask("x")
    monkeypatch.setattr(config, "CONFIG", {"harness": {"summarize": FAKE}})
    assert json.loads(db.ask("x"))["args"] == ["x"]
