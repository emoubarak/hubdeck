<div align="center">

# hubdeck

**All your self-hosted web apps in one persistent window, with an Overview of what needs your attention and a view of your agent setup.**

[![License: MIT](https://img.shields.io/badge/license-MIT-3a9bff)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3a9bff)
![Zero Dependencies](https://img.shields.io/badge/dependencies-stdlib%20only-30d158)

<p>
  <a href="#install">Quick Start</a> ·
  <a href="#features">Features</a> ·
  <a href="#use">Usage</a> ·
  <a href="#configuration">Configuration</a>
</p>

<img src="docs/overview.png" alt="Hubdeck Overview page with synthetic demo data" width="95%">

</div>

---

- **Zero reload on switch:** each app opens in a persistent iframe on first click and stays alive in the background.
- **One Overview to check:** gathers failed routines, waiting coding agents, due issues, calendar events, machines, and API spend from the sources you enable.
- **Agent setup inspector:** lists skills, hooks, plugins, MCP servers, rules, and memories across your installed coding agents.

## Install

Python 3.11 or later, no dependencies. Linux for Overview (it reads `/proc` and `systemctl --user`); the bar itself has
no Linux call.

```sh
git clone https://github.com/mahdidaemon/hubdeck && cd hubdeck
mkdir -p ~/.local/bin
ln -s "$PWD/hubdeck" ~/.local/bin/hubdeck
hubdeck serve --demo              # synthetic data, nothing on your machine is read
```

```
hubdeck on http://127.0.0.1:8530/
```

Then make it yours:

```sh
hubdeck install                   # writes the config and a systemd user unit; --enable starts it
hubdeck doctor
```

No build step: the server is Python standard library, the pages are plain JavaScript.

## Features

- Each app is an iframe of its own address, made on first click and kept, so switching never reloads it. Clicking the app
  already shown closes it and frees the memory. Ctrl+click, middle click or "Own window" opens it apart. Alt+1..9 switches.
- The hub remembers on this device the last active app, the open apps and each app's inner path/hash (reported by
  `inhub.js`), and restores them on reload; an explicit `#<app>` address wins.
- Groups: several apps behind one entry with tabs, or folded in a "More" drawer.
- On a phone the bar goes to the bottom and stays hidden behind a thin arrow strip: tap it, choose an app, it hides again. The
  pin keeps it on screen. A long press on an open app closes it (a tap does not).
- Drag to reorder. The order is written to your instance's `apps.json`, and can be committed and pushed.
- One light or dark theme, sent to every app that listens (`inhub.js` shows the receiving side).
- Overview: places up or down, failed routines, agent sessions waiting for an answer, tickets due, calendar, machines with online/offline
  state, AI spend, EMM, backups. Working now shows each running session, mission or routine with its place or app icon and a
  Running badge, and keeps idle sessions folded, including those stopped on a usage limit. Backups show each job with a status icon, an OK/Stale/Failed label and its age.
  Every source is off until configured. It does not say "All calm" while the issues, routines, CI,
  calendar, browsie or Uptime Kuma source is unread; a failure of another source only leaves its section empty.
- Harness: skills, hooks, plugins, MCP servers, rules and memories, global and per project. Names and counts only: no env
  value, hook command or server address leaves the machine's files.

## Use

List your apps in `apps.json`, next to the config, then run `hubdeck serve`:

```sh
cat > ~/.config/hubdeck/apps.json <<'JSON'
[
  {"id": "overview", "name": "Overview", "url": "/overview/"},
  {"id": "grafana", "name": "Grafana", "url": "http://localhost:3000/"}
]
JSON
hubdeck serve
```

An app shows in the hub only if it allows framing from the hub's address (`Content-Security-Policy: frame-ancestors`). One
that sends `X-Frame-Options` or `frame-ancestors 'none'` shows a blank frame, unless it declares `"external": true` in
`apps.json`: it keeps its bar entry (marked ↗) and a click opens it in a new window instead of framing it.

```json
{"id": "agent-ui", "name": "Agent UI", "url": "https://my-machine:8443/", "external": true}
```

`hubdeck --help` lists every verb.

## Configuration

`~/.config/hubdeck/config.toml`, or `config.toml` in the folder `HUBDECK_HOME`, or the file named by `HUBDECK_CONFIG`.
Secrets go in `secrets.env` of that folder (mode 600) or in the environment. All keys: [docs/instance.md](docs/instance.md).

Two features call a language model: translating ticket titles and writing Harness summaries. Both stay off until you
choose one; there is no default:

```toml
[engine]
type = "command"                  # any command line agent; the prompt goes to stdin, or to "{prompt}"
command = ["my-agent", "-p"]
# or: type = "openai", base_url = "http://127.0.0.1:8080/v1", model = "...", api_key_env = "..."
```

## Scope

- Owns the side bar that frames your apps, the Overview page and the Harness page.
- Does not proxy the framed apps, provide a login, or start, stop or fix anything on Overview.
- Writes the app order to `apps.json` (with an optional commit and push), and caches translations and Harness summaries in its data folder.
- Works with the sources you turn on, including [browsie](https://github.com/mahdidaemon/browsie) tasks, a routines page and Uptime Kuma. A source that is off is hidden and never called.

## Works with

Each one is optional; without it, its section is hidden and it is never called.

- [browsie](https://github.com/mahdidaemon/browsie) if present: its tasks on Overview.
- A routines page, a calendar, a ticket feed, Uptime Kuma, a project inventory, a web terminal: through the URLs and files of [docs/instance.md](docs/instance.md).
- Claude Code, pi and Antigravity if present: the sessions on Overview and the Harness page read their local files. These readers are the only harness-specific code (`harness/`, `overview/sessions_scan.py`).

## Data sources

Links checked 2026-12-24.

- Machines and units: local `/proc`, `systemctl --user`, `nvidia-smi`, `sensors`, `tailscale status`; other machines over `ssh`.
- CI: official GitHub API through [`gh`](https://cli.github.com/manual/).
- AI spend: official [OpenRouter key API](https://openrouter.ai/docs/features/provisioning-api-keys), with a management key; each key row shows the matching project logo from Places, or a generic icon.
- Issues, calendar, routines, quota, EMM and browser tasks: the URLs, files or commands you set, in the shapes of [docs/instance.md](docs/instance.md).
- Agent sessions and Harness: local Claude Code, pi and Antigravity files.
- Translation and summaries, if set: your model (`[engine]`) receives the text to translate or describe.

## Tests

```sh
uv run pytest -q tests
node --test tests/*.mjs
```

They cover the bar layout, the device workspace (last app, open apps, inner routes), the theme handshake, the HTTP paths,
reordering (with a temporary repository and remote), the "all sources off" state, the demo mode, the open-canvas chrome
(checklist and screenshots in [docs/open-canvas.md](docs/open-canvas.md)) and the rules that decide what needs you.
Collectors that call other services (SSH, GitHub, OpenRouter, systemd) have no automated test. There are no browser tests.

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

## License

MIT. Third-party notices: [NOTICE.md](NOTICE.md).
