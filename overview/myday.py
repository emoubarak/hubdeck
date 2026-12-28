"""What waits for you in the issue list and in the calendar today: pure functions, no I/O.

A ticket is due from a line "Due: YYYY-MM-DD" in its body (the word is configurable); two labels, configurable too,
mean in progress and to review.
"""
import datetime
import re

DUE_WORDS = ("Due",)
STATUS = ("status:in-progress", "status:to-review")


def due_date(body, words=DUE_WORDS):
    """the date of a "Due: YYYY-MM-DD" line, bold or not; "" without one"""
    word = "|".join(map(re.escape, words))
    m = re.search(rf"^[ \t]*(?:\*\*)?(?:{word})[ \t]*:?[ \t]*(?:\*\*)?[ \t]*:?[ \t]*(\d{{4}}-\d{{2}}-\d{{2}})[ \t]*$", body or "", re.I | re.M)
    return m.group(1) if m else ""


AUTOMATED = re.compile(r"(^|\n)routine:\s*\S")


def visible_repos(gh, ui):
    """the repos the issue source shows: hidden accounts and repos left out, forks and archives too unless shown"""
    hide, show = (ui or {}).get("hide") or {}, (ui or {}).get("show") or []
    for o in gh.get("owners", []):
        if o.get("login") in hide.get("owners", []):
            continue
        for r in o.get("repos", []):
            if r.get("full") in hide.get("repos", []) or ((r.get("fork") or r.get("archived")) and r.get("full") not in show):
                continue
            yield r


def tickets_and_prs(gh, ui, today, status=STATUS, due_words=DUE_WORDS):
    """one row per ticket (overdue or due today, and/or "To review"), and the open PRs whose CI fails"""
    tickets, prs = [], []
    for r in visible_repos(gh, ui):
        for i in r.get("issues") or []:
            due = due_date(str(i.get("body") or ""), due_words)
            due = due if due <= today else ""
            names = [l.get("name") for l in i.get("labels") or []]
            review = next((n for n in names if n in status), "") == status[1]
            if due or review:
                tickets.append({"repo": r["full"], "n": i.get("n"), "title": i.get("title"), "url": i.get("url"), "due": due, "review": review})
        for p in r.get("prs") or []:
            if p.get("ci") in ("failure", "error"):
                prs.append({"repo": r["full"], "n": p.get("n"), "title": p.get("title"), "url": p.get("url")})
    tickets.sort(key=lambda t: (not t["due"], t["due"], t["repo"], t["n"] or 0))
    return {"tickets": tickets, "prs": prs}


def unread_accounts(gh, ui):
    """what makes the issue source's answer incomplete: stale or failed reading, an account it could not read"""
    hidden = ((ui or {}).get("hide") or {}).get("owners", [])
    out = [str(gh[k]) for k in ("stale", "error") if gh.get(k)]
    return out + [f"{o['login']}: {o['error']}" for o in gh.get("owners", []) if o.get("error") and o.get("login") not in hidden]


def _local_day(stamp):
    d = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    return (d.astimezone() if d.tzinfo else d).date()


def due_today(e, today):
    """an event whose deadline is today (its last day), not ticked, and that no automation handles. A window that stays
    open after today (a VAT return from the 15th to the 24th) is not due yet."""
    try:
        if e.get("allDay"):
            start = datetime.date.fromisoformat(e["start"][:10])
            end = datetime.date.fromisoformat(e["end"][:10]) if e.get("end") else start + datetime.timedelta(days=1)
            last = max(start, end - datetime.timedelta(days=1))
        else:
            start = _local_day(e["start"])
            last = max(start, _local_day(e.get("end") or e["start"]))
    except (KeyError, ValueError, TypeError):
        return False
    if last.isoformat() != today:
        return False
    if start.isoformat() in (e.get("done") or []) or (e.get("ro") and str(e.get("title") or "").startswith("✓")):
        return False
    note = e.get("note") or ""
    if "inventory-reminder:" in note and _self_renews(e.get("title") or "", note):
        return False  # an advance reminder for something that pays or renews itself waits for no gesture
    return bool(e.get("ro")) or "inventory-reminder:" in note or not AUTOMATED.search(note)


def _self_renews(title, note):
    """an inventory reminder whose deadline renews itself (its wording: "renews on", "is left to expire on", auto-renew on)"""
    return ("renews on" in title or "is left to expire on" in title
            or bool(re.search(r"Auto-renew:\s*on\b", note, re.I)))
