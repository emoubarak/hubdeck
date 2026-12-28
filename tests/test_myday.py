from overview import myday

TODAY = "2026-12-23"
UI = {"hide": {"owners": ["gone"], "repos": ["me/hidden"]}, "show": ["me/fork-shown"]}


def issue(n, due=None, *labels):
    return {"n": n, "title": f"t{n}", "url": f"u{n}", "body": f"x\n**Due:** {due}\n" if due else "x", "labels": [{"name": x} for x in labels]}


def gh(*repos, **extra):
    return {"owners": [{"login": "me", "repos": list(repos)}, {"login": "gone", "repos": [{"full": "gone/a", "issues": [issue(9, "2026-01-01")]}]}], **extra}


def test_overdue_due_today_and_to_review_but_not_later_nor_in_progress():
    r = {"full": "me/a", "issues": [issue(1, "2026-12-19"), issue(2, TODAY), issue(3, "2026-12-24"), issue(4, None, "status:in-progress"),
                                    issue(5, None, "status:to-review"), issue(6, "2026-12-21", "status:to-review")]}
    got = myday.tickets_and_prs(gh(r), UI, TODAY)["tickets"]
    assert [t["n"] for t in got] == [1, 6, 2, 5]   # overdue first; #6 is one row, both reasons
    assert got[1]["due"] and got[1]["review"]


def test_hidden_repos_accounts_and_forks_are_left_out():
    issues = [issue(1, "2026-12-01")]
    repos = [{"full": "me/hidden", "issues": issues}, {"full": "me/fork", "fork": True, "issues": issues},
             {"full": "me/fork-shown", "fork": True, "issues": issues}, {"full": "me/old", "archived": True, "issues": issues}]
    assert [t["repo"] for t in myday.tickets_and_prs(gh(*repos), UI, TODAY)["tickets"]] == ["me/fork-shown"]


def test_only_prs_with_failing_ci():
    r = {"full": "me/a", "prs": [{"n": 1, "ci": "failure"}, {"n": 2, "ci": "error"}, {"n": 3, "ci": "success"}, {"n": 4, "ci": "pending"}]}
    assert [p["n"] for p in myday.tickets_and_prs(gh(r), UI, TODAY)["prs"]] == [1, 2]


def test_a_stale_or_unread_account_is_reported():
    d = gh({"full": "me/a"}, stale="GitHub is limiting calls")
    d["owners"][0]["error"] = "boom"
    d["owners"][1]["error"] = "hidden account"
    assert myday.unread_accounts(d, UI) == ["GitHub is limiting calls", "me: boom"]


def event(start, end=None, **kw):
    return {"allDay": True, "start": start, "end": end, "done": [], "note": "", "ro": False, "title": "e", **kw}


def test_calendar_deadline_of_today_not_done():
    assert myday.due_today(event(TODAY, "2026-12-24"), TODAY)
    assert myday.due_today(event(TODAY, "2026-12-24", note="In Claude Code, say: check"), TODAY)
    assert not myday.due_today(event(TODAY, done=[TODAY]), TODAY)
    assert not myday.due_today(event(TODAY, ro=True, title="✓ paid"), TODAY)
    assert not myday.due_today(event(TODAY, note="routine: tickets"), TODAY)   # an automation handles it
    assert not myday.due_today(event("2026-12-22", "2026-12-23"), TODAY)       # yesterday
    assert not myday.due_today(event("2026-12-24"), TODAY)
    assert not myday.due_today(event("2026-12-15", "2026-12-25"), TODAY)       # a window open until the 24th
    assert myday.due_today(event("2026-12-15", "2026-12-24"), TODAY)           # its last day
    assert myday.due_today({"allDay": False, "start": f"{TODAY}T14:00:00", "end": f"{TODAY}T15:00:00", "done": []}, TODAY)


def test_inventory_reminder_that_renews_itself_is_not_due():
    note = "Reminder 7 days before the deadline. Auto-renew: on.\ninventory-reminder:0123abcdef:7"
    assert not myday.due_today(event(TODAY, "2026-12-24", title="Hetzner cloud server CX23 renews on 30 Dec 2026", note=note), TODAY)
    assert not myday.due_today(event(TODAY, "2026-12-24", title="OpenCode Go renews on 30 Dec 2026",
                                     note="Reminder 7 days before. Auto-renew: unknown.\ninventory-reminder:0123abcdef:7"), TODAY)
    assert not myday.due_today(event(TODAY, "2026-12-24", title="Domain example.com is left to expire on 30 Dec 2026",
                                     note="inventory-reminder:0123abcdef:7"), TODAY)
    assert myday.due_today(event(TODAY, "2026-12-24", title="Domain example.com expires on 30 Dec 2026",
                                 note="Reminder 7 days before. Auto-renew: off.\ninventory-reminder:0123abcdef:7"), TODAY)


def test_custom_labels_and_due_word():
    r = {"full": "me/a", "issues": [issue(1, None, "wip:review"), {**issue(2, None), "body": "**Deadline :** 2026-01-01"}]}
    got = myday.tickets_and_prs(gh(r), UI, TODAY, ("wip:doing", "wip:review"), ("Deadline",))["tickets"]
    assert [(t["n"], t["review"]) for t in got] == [(2, False), (1, True)]
