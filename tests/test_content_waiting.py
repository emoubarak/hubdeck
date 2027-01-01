import pytest

from overview import state


def test_content_decisions_become_rows(monkeypatch):
    monkeypatch.setattr(state, "cfg", lambda name: {"url": "http://content/api/waiting"})
    monkeypatch.setattr(state, "_get", lambda url, timeout=0: {"count": 2, "items": [
        {"kind": "approve", "project": "Orbit", "title": "Rain made of glass"}, {"kind": "fix", "project": "", "title": "Log in again"}]})
    assert [x["name"] for x in state._content()] == ["Rain made of glass, Orbit", "Log in again"]
    assert {x["app"] for x in state._content()} == {"content"}


def test_a_silent_board_is_an_error_not_a_zero(monkeypatch):
    monkeypatch.setattr(state, "cfg", lambda name: {"url": "x"})
    monkeypatch.setattr(state, "_get", lambda url, timeout=0: None)
    with pytest.raises(RuntimeError):
        state._content()


def test_drafts_decided_in_content_are_not_counted_twice(monkeypatch):
    monkeypatch.setattr(state, "cfg", lambda name: {"url": "x"})
    monkeypatch.setattr(state, "_get", lambda url, timeout=0: {"taches": [], "brouillons": [
        {"tache": "a", "nom": "A", "statut": "a_valider"}, {"tache": "b", "nom": "B", "statut": "a_valider", "elsewhere": True}]})
    assert [x["task"] for x in state._routines_app()["drafts"]] == ["a"]
