from overview.state import failure_for_you


def test_quiet_test_task_never_alerts():
    assert not failure_for_you({"quiet": 1, "created_by": "unit:stats", "detail": "boom"})


def test_failure_a_session_concluded_is_not_for_you():
    assert not failure_for_you({"quiet": 0, "created_by": "session:12c701cc", "detail": "tracked in ticket 31"})
    assert not failure_for_you({"quiet": 0, "created_by": "session:12c701cc", "detail": ""})


def test_engine_abandon_on_a_session_task_still_alerts():
    assert failure_for_you({"quiet": 0, "created_by": "session:12c701cc",
                            "detail": "Abandoned: no activity for 1 d and nothing was driving it"})


def test_unattended_failures_still_alert():
    for who in ("unit:nightly", "schedule:4", "backoffice", "telegram", "terminal", ""):
        assert failure_for_you({"quiet": 0, "created_by": who, "detail": "site refused"})
