# Hubdeck

One window with a side bar that holds your self-hosted and local web apps, for people who run several of them on their own
machine and are tired of one tab or one installed app per tool. It adds two pages of its own: Overview (what needs you now)
and Harness (your Claude Code setup). Python standard library and plain JavaScript, no build step.

![Overview page in the hub, with synthetic demo data](docs/overview.png)

## Features

- Each app is an iframe of its own address, made on first click and kept, so switching never reloads it. Clicking the app
  already shown closes it and frees the memory. Ctrl+click, middle click or "Own window" opens it apart. Alt+1..9 switches.
- Groups: several apps behind one entry with tabs, or folded in a "More" drawer. On a phone the bar goes to the bottom.
- Drag to reorder. The order is written to your instance's `apps.json`, and can be committed and pushed.
- One light or dark theme, sent to every app that listens (`inhub.js` shows the receiving side).
- Overview: places up or down, failed routines, agent sessions waiting for an answer, tickets due, calendar, machines,
  AI spend, money, backups. Every source is off until configured. It does not say "All calm" while the issues, routines, CI,
  calendar, browser-agents or Uptime Kuma source is unread; a failure of another source only leaves its section empty.
- Harness: skills, hooks, plugins, MCP servers, rules and memories, global and per project. Names and counts only: no env
  value, hook command or server address leaves the machine's files.

## Requirements

- Python 3.11 or later. Node 22 to run the JavaScript tests.
- Linux for Overview (it reads `/proc` and `systemctl --user`). The bar itself has no Linux call.

## Try it

```sh
git clone https://github.com/emoubarak/hubdeck && cd hubdeck
python3 server.py --demo          # http://127.0.0.1:8530/ with synthetic data, nothing on your machine is read
```

## Use it

```sh
mkdir -p ~/.config/hubdeck
cat > ~/.config/hubdeck/apps.json <<'JSON'
[
  {"id": "overview", "name": "Overview", "url": "/overview/"},
  {"id": "grafana", "name": "Grafana", "url": "http://localhost:3000/"}
]
JSON
python3 server.py
```

An app shows in the hub only if it allows framing from the hub's address (`Content-Security-Policy: frame-ancestors`). One
that sends `X-Frame-Options` or `frame-ancestors 'none'` shows a blank frame. All keys: [docs/instance.md](docs/instance.md).

## Scope

- Owns the side bar that frames your apps, the Overview page and the Harness page.
- Does not proxy the framed apps, provide a login, or start, stop or fix anything on Overview.
- Writes the app order to `apps.json` (with an optional commit and push), and caches translations and Harness summaries in its data folder.
- Works with the sources you turn on, including [browser-agents](https://github.com/emoubarak/browser-agents) tasks, a routines page and Uptime Kuma. A source that is off is hidden and never called.

## Data sources

Links checked 2026-12-24.

- Machines and units: local `/proc`, `systemctl --user`, `nvidia-smi`, `sensors`, `tailscale status`; other machines over `ssh`.
- CI: official GitHub API through [`gh`](https://cli.github.com/manual/).
- AI spend: official [OpenRouter key API](https://openrouter.ai/docs/features/provisioning-api-keys), with a management key.
- Issues, calendar, routines, quota, money and browser tasks: the URLs, files or commands you set, in the shapes of [docs/instance.md](docs/instance.md).
- Agent sessions and Harness: local Claude Code, pi and Antigravity files.
- Translation and summaries, if set: your command receives the text to translate or describe.

## Tests

```sh
pip install pytest
python3 -m pytest -q tests
node --test tests/*.mjs
```

They cover the bar layout, the theme handshake, the HTTP paths, reordering (with a temporary repository and remote), the
"all sources off" state, the demo mode and the rules that decide what needs you. Collectors that call other services
(SSH, GitHub, OpenRouter, systemd) have no automated test. There are no browser tests.

## Design

- Engine and instance are separate: your apps, addresses, icons and sources live in `~/.config/hubdeck`, so updating the
  engine never touches them.
- Iframes rather than a proxy: each app keeps its own origin, logins and settings. The cost is that an app must allow framing.
- No framework and no dependency: the server is `http.server`, the pages are ES modules.
- Slow sources refresh in background threads; a request returns the last known value at once.
- The server has no login. Bind it to 127.0.0.1 or a private network; a reorder is accepted only from the hub's own page.

## Known limits

- The Overview sources expect specific JSON shapes (docs/instance.md). They were written for one setup, so most users will
  turn on a few of them and write small adapters for the rest.
- The harness page is in English with a French switch.
- The Harness page reads Claude Code's on-disk layout, which can change between versions.

MIT licence. Third-party notices: [NOTICE.md](NOTICE.md).
