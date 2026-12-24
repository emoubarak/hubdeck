from overview.state import same_mission


def test_same_goal_or_prefix_before_comma():
    assert same_mission("Fetch the answers", "Fetch the answers, sessions copied")
    assert same_mission("Fetch the answers, second try", "Fetch the answers")
    assert same_mission("a", "a")


def test_different_goals_or_empty_do_not_match():
    assert not same_mission("Fetch the answers", "Fetch the prices")
    assert not same_mission("", "Fetch, x")
