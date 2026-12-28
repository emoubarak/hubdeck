# Product: hubdeck Overview and Harness

## Surface & Mode
- Platform: web pages (Overview and Harness), standalone or inside the hub iframe (`in-hub`), desktop 1440, mobile 390, touch 448.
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

## Harness page
- Job: read what the coding agents (Claude Code, pi) have installed — skills, hooks, plugins, MCP servers, agents, commands, rules, memories — search everything, and jump into a project.
- Mental model: Global, pi (when present), All projects / one project; one row per item, a click unfolds the full description; usage counts stay quiet metadata; EN/FR toggle and search live in the sidebar.
- Volume (demo): 3 skills, 1 hook, 1 MCP, 1 agent, 1 rule, 1 CLAUDE.md, 1 project; real instances can hold hundreds of rows, grouped into one card per category, two columns on narrow screens and three on wide screens.
- Folded / mobile: category cards collapse to one line on phones ("Show"/"Hide" or "Voir"/"Replier"); uses counts are metadata, not badges.
- States: skeleton while reading, error with Retry, off state when the [harness] table is missing, search empty with Clear the search, long names wrap.
