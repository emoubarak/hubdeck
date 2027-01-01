# Instance

The engine reads two folders, outside its own repository or in its gitignored `instance/` folder:

| Folder | Default | Holds |
|---|---|---|
| `HUBDECK_HOME` | `~/.config/hubdeck` | `config.toml`, `secrets.env`, `apps.json`, `icons/` |
| `HUBDECK_DATA` | `~/.local/share/hubdeck` | `titles.json`, `harness.db` |

`HUBDECK_CONFIG` names another config file and wins over the one in `HUBDECK_HOME`. `secrets.env` holds `KEY=value`
lines (mode 600); a variable already set wins.

Environment: `HOST`, `PORT`, `HUBDECK_FRAME_SRC`, `HARNESS_DB`, `CLAUDE_CONFIG_DIR`, `PI_CODING_AGENT_DIR`, `HUBDECK_DEMO=1`
(or `--demo`). Paths accept `~` and `$VARS`; relative ones start at `HUBDECK_HOME`. Restart after editing `config.toml`.

## apps.json

A list, in bar order: `id`, `name`, `url` (absolute or relative to the hub), optional `group`, `icon` (another id) and
`focus` (give the frame the keyboard). `icons/<id>.png` (96 px) comes from the instance, else from the engine, else a
letter tile. `icons-src/build.py` draws a matching icon family. This file is rewritten by a reorder.

An app that forbids framing (it sends `Content-Security-Policy: frame-ancestors 'none'` or `X-Frame-Options`, so it would
show a blank frame) declares `"external": true`. It still sits in the bar, marked ↗; clicking it (or its tab, or
Alt+number) opens it in a new window instead of framing it, and it is never the app opened on load. Framed apps are
unchanged.

## config.toml

```toml
[server]
host = "127.0.0.1"
port = 8530
# frame_src = "'self' https:"        # default: itself, any https origin, the http origins of apps.json

[hub]
start = "overview"                   # app opened when the address names none and this device has no saved last app

[[groups]]
id = "machine"
title = "Machine"
kind = "tabs"                        # one bar entry with tabs; "drawer" = a heading in More
icon = "services"

[reorder]
commit = false                       # commit apps.json in the instance's git repository
push = false                         # commit and push (rebases only on a clean tree)
message = "Hub: sidebar order changed"

[static]                             # front-end-only apps served by the hub itself
"/tuner/" = "~/src/tuner/web"

[redirects]
"/old/" = "/overview/"
```

## Model

`[engine]` is the model behind ticket title translation and `hubdeck summaries fill`. There is no default.

```toml
[engine]
type = "command"                     # the prompt goes to stdin, unless an argument is "{prompt}"
command = ["my-agent", "-p"]
# type = "openai"                    # any OpenAI-compatible endpoint
# base_url = "http://127.0.0.1:8080/v1"
# model = "..."
# api_key_env = "MY_API_KEY"         # the name of the variable, never the key
```

## Overview sources

Each table turns a source on; without it, nothing is called and the section is hidden.

| Table | Keys | Expected data |
|---|---|---|
| `[overview]` | `fallback_place`, `districts` | |
| `[[overview.places]]` | `id`, `name`, `district`, `url`, `icon` (name, see below), `units`, `ports`, `kuma` (words of monitor names), `repos` (path fragments), `routines` (unit prefixes), `inv` (project ids) | |
| `overview.units` | `prefix` of your routine units | `systemctl --user` |
| `overview.routines` | `url`, `link` | `{taches: [{id, nom, description, quand_texte, pause}], brouillons: [{tache, nom, statut}]}` |
| `overview.content` | `url` (`/api/waiting` of content-board), `link` | `{count, items: [{kind, project, title}]}` |
| `overview.hermes` | `jobs` (file), `place` | Hermes `cron/jobs.json` |
| `overview.sessions` | `roots` (transcript folders), `repos_dir`, `hosts = {name = "ssh target"}` | Claude Code JSONL |
| `overview.terminals` | `url`, `agents`, `repos_dir` | `{sessions: [{id, agent, repo, name, state, t, host}]}` |
| `overview.machines` | `local` (this machine's id), `names = {tailnet label = "Name"}`, `icons` | `/proc`, `nvidia-smi`, `sensors`, `tailscale status` |
| `overview.kuma` | `db` (Uptime Kuma's SQLite, read only), `local_hosts` | |
| `overview.inventory` | `url`, `auto_district` (adds live business projects), `icons` | `{projects: [{id, name, status, section, summary, links, repo_list}]}` |
| `overview.issues` | `url`, `prefs_url`, `status_labels = ["in progress", "to review"]` (default `status:in-progress`, `status:to-review`), `due_words` (default `Due`) | `{owners: [{login, repos: [{full, issues: [{n, title, url, body, labels}], prs: [{n, title, url, ci}]}]}]}`; a ticket is due from a `Due: YYYY-MM-DD` line |
| `overview.tickets` | `cache` (file), `labels = {label = "Name"}` | `{tree: <same owners shape>}` |
| `overview.ci` | `repos`, `branches` | `gh api` (repos default to the tickets cache) |
| `overview.agenda` | `url` (gets `from`, `to`), `link` | `{events: [{title, start, end, allDay, done, note, ro}]}` |
| `overview.quota` | `url` | `{limits: [{kind: "weekly_all", percent, resets_at}]}` |
| `overview.browsie` | `url` (`/api/tasks`), `link` | browsie |
| `overview.openrouter` | `key_env`, `key_file` | a management key |
| `overview.money` | one of `command` (run in `HUBDECK_HOME`), `file`, `url`; `currency`, `source` | `{invoices: {year, issued, net_eur}, cash_in: {as_of, months: [{month, eur}]}, cash_out: {as_of, months: [{month, eur}]}}`; `cash_out` holds the expenses and is optional (when absent, the EMM chart shows income alone) |
| `overview.backups` | `units = {unit = "Label"}`, `journal_unit`, `journal_pattern` (groups `repo`, `state`, `at`), `max_hours` | journal lines; state `ok` is good |
| `overview.translate` | `keep_names`, `command` | titles go to `[engine]`, or to `command` when set (prompt and JSON list as its last arguments); the answer is `{original: english}` |

A place `icon` is one of the built-in names (`server`, `laptop`, `phone`, `monitor`, `globe`, `bot`, `clock`, `shield`, `house`,
`store`, `pen`, `building`, `folder`, `box`, `user`, `coin`, `cart`, `wrench`, `book`, `music`, `film`, `camera`, `code`, `database`,
`mail`, `settings`, `map`, `activity`, `inbox`, `terminal`, `heart`, `star`). Without a name, the page uses `icons/<id>.png`
from the instance or engine, else a letter tile. `[overview.inventory] icons = { project-id = "name" }` uses the same names.

## Harness page

```toml
[harness]                            # the page is off without this table
languages = ["en"]                   # ["en", "fr"] shows the language switch
repos_dir = "~/repos"                # <owner>/<repo> under it
third_party_owners = []              # folders of clones, listed apart
# claude_dir, pi_dir, inventory_dir (<owner>--<repo>.json with "summary"), catalogue (hand-written summaries, JSON)
# skill_hits = "path.py"             # module with file_hits(path) and LINKS, to count skill uses
# peer_transcripts = ["~/sync/*/projects"]
# summarize = ["my-llm", "--json"]   # optional: overrides [engine] for `hubdeck summaries fill`
# extensions = { name = ["English", "French"] }
```
