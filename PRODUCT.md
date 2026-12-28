# Product: hubdeck Overview

## Surface & Mode
- Platform: web page, standalone or inside the hub iframe (`in-hub`), desktop 1440, mobile 390, touch 448.
- Mode: Operate (daily status page: decide what needs a gesture, see what runs, check health).

## Users & Job
- Primary user: a self-hosted developer running apps, routines, coding agents and backups on one or several machines.
- Core job: in one glance know what needs a decision, what is running now and whether anything is down, then open the place,
  session or routine for details.
- Day-1 experience: with no source configured, one calm status line says so and links the setup guide; with sources but nothing
  pending, the page says all calm and the lists stay quiet instead of showing broken panels.

## Mental Model (<= 4 objects)
1. Needs you: blocked sessions, failed routines or places, due tickets and failing CI, one click to details or the source.
2. Working now: live agent sessions, Browsie missions and running routines; idle sessions folded in one line.
3. Health and plan: places by district (folded), next 7 days, machines, AI usage and money.
4. History: backups, tickets to decide and archived projects, folded at the bottom.

## Real Volume & Constraints (measured 2026-12-28 on a live instance)
- 19 places across 3 districts (1 warn, 1 unwatched), 39 routines, 40 watched sites, 6 machines, 38 CI results, 293 open tickets
  (3 to decide), 5 agenda events, 10 OpenRouter keys, 6 months of cash-in, 6 archived projects.
- One read-only endpoint (`state.json`, polled every 10 s while visible); links and the detail dialog open local or external views.
- Zero build step: plain ES module, Python stdlib server; every source is optional, off means hidden and never called.

## Primary View vs Folded
- Primary: status line, Needs you, Working now, Places and Next 7 days (native disclosure, open state kept), Machines, AI usage, Money.
- Folded: Backups, Tickets to decide, Archived (hidden when empty).
- Preserved from v1: every source, detail dialog field, link, idle session row, collapsed section and hub theme handshake.
