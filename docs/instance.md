# Instance

The engine reads two folders, outside its own repository:

| Folder | Default | Holds |
|---|---|---|
| `HUBDECK_HOME` | `~/.config/hubdeck` | `config.toml`, `apps.json`, `icons/` |
| `HUBDECK_DATA` | `~/.local/share/hubdeck` | `titles.json`, `harness.db` |

Environment: `HOST`, `PORT`, `HUBDECK_FRAME_SRC`, `HARNESS_DB`, `CLAUDE_CONFIG_DIR`, `PI_CODING_AGENT_DIR`, `HUBDECK_DEMO=1`
(or `--demo`). Paths accept `~` and `$VARS`; relative ones start at `HUBDECK_HOME`. Restart after editing `config.toml`.

## apps.json

A list, in bar order: `id`, `name`, `url` (absolute or relative to the hub), optional `group`, `icon` (another id) and
`focus` (give the frame the keyboard). `icons/<id>.png` (96 px) comes from the instance, else from the engine, else a
letter tile. `icons-src/build.py` draws a matching icon family. This file is rewritten by a reorder.

## config.toml

```toml
[server]
host = "127.0.0.1"
port = 8530
# frame_src = "'self' https:"        # default: itself, any https origin, the http origins of apps.json

[hub]
start = "overview"                   # app opened when the address names none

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

## Overview sources

Each table turns a source on; without it, nothing is called and the section is hidden.

| Table | Keys | Expected data |
|---|---|---|
| `[overview]` | `fallback_place`, `districts` | |
| `[[overview.places]]` | `id`, `name`, `district`, `url`, `icon` (emoji), `units`, `ports`, `kuma` (words of monitor names), `repos` (path fragments), `routines` (unit prefixes), `inv` (project ids) | |
| `overview.units` | `prefix` of your routine units | `systemctl --user` |
| `overview.routines` | `url`, `link` | `{taches: [{id, nom, description, quand_texte, pause}], brouillons: [{tache, nom, statut}]}` |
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
| `overview.browser_agents` | `url` (`/api/tasks`), `link` | browser-agents |
| `overview.openrouter` | `key_env`, `key_file` | a management key |
| `overview.money` | one of `command` (run in `HUBDECK_HOME`), `file`, `url`; `currency`, `source` | `{invoices: {year, issued, net_eur}, cash_in: {as_of, months: [{month, eur}]}}` |
| `overview.backups` | `units = {unit = "Label"}`, `journal_unit`, `journal_pattern` (groups `repo`, `state`, `at`), `max_hours` | journal lines; state `ok` is good |
| `overview.translate` | `command`, `keep_names` | the command gets a prompt and a JSON list as last arguments and prints `{original: english}` |

## Harness page

```toml
[harness]                            # the page is off without this table
languages = ["en"]                   # ["en", "fr"] shows the language switch
repos_dir = "~/repos"                # <owner>/<repo> under it
third_party_owners = []              # folders of clones, listed apart
# claude_dir, pi_dir, inventory_dir (<owner>--<repo>.json with "summary"), catalogue (hand-written summaries, JSON)
# skill_hits = "path.py"             # module with file_hits(path) and LINKS, to count skill uses
# peer_transcripts = ["~/sync/*/projects"]
# summarize = ["my-llm", "--json"]   # used by: python3 harness/db.py fill
# extensions = { name = ["English", "French"] }
```
