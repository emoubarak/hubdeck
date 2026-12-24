---
name: hubdeck
description: Run and configure hubdeck, a side bar that holds self-hosted and local web apps in one window, with an Overview page and a Harness page. Use to install it, add an app to the bar, turn an Overview source on, or find why a page is empty.
license: MIT
---

# hubdeck

`hubdeck --help` is the reference. All keys: `docs/instance.md`.

| Need | Command |
|---|---|
| Try it with synthetic data | `hubdeck serve --demo` |
| Write a starting config and a systemd user unit | `hubdeck install`, add `--enable` to start it |
| Which file is read, and what it holds | `hubdeck config --path`, `hubdeck config` |
| Why a page is empty or a source missing | `hubdeck doctor --json` |
| Is the service running | `hubdeck status --json` |
| Harness summaries (needs a model) | `hubdeck summaries missing`, `hubdeck summaries fill` |

Add an app by editing `apps.json` next to the config (one app per line), then restart. The server has no login: keep it
on 127.0.0.1 or a private network.
