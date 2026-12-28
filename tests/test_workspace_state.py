"""Device workspace persistence: last app, open apps, inner routes and the inhub handshake (run in node)."""
import json
import subprocess
import textwrap
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
BAR = json.dumps((ENGINE / "bar.js").as_uri())
INHUB = json.dumps(str(ENGINE / "inhub.js"))


def node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", textwrap.dedent(script)], cwd=ENGINE, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr


def test_restores_saved_app_and_open_list_and_persists_changes():
    node(f"""
        import assert from "node:assert/strict";
        import {{loadWorkspace, saveWorkspace, parseOpen, touchOpen}} from {BAR};
        const APPS = [{{id: "overview", name: "Overview", url: "/overview/"}}, {{id: "notes", name: "Notes", url: "https://notes.example/"}},
          {{id: "harness", name: "Harness", url: "/h"}}, {{id: "ext", name: "Ext", url: "https://ext.example/", external: true}}];
        const GROUPS = [];
        const saved = new Map([["hub.current", "harness"], ["hub.open", JSON.stringify(["notes", "harness", "notes", "gone", "ext"])]]);
        const store = {{get: (k) => saved.get(k) ?? null, set: (k, v) => v == null ? saved.delete(k) : saved.set(k, v)}};
        const ws = loadWorkspace(store, APPS, GROUPS, "", "overview");
        assert.deepEqual(ws, {{open: ["notes", "harness"], current: "harness"}});
        const open = touchOpen(ws.open, ws.current);
        saveWorkspace(store, open, ws.current);
        assert.deepEqual(JSON.parse(saved.get("hub.open")), ["harness", "notes"]);
        assert.equal(saved.get("hub.current"), "harness");
        assert.deepEqual(loadWorkspace(store, APPS, GROUPS, "", "overview"), {{open: ["harness", "notes"], current: "harness"}});
        assert.deepEqual(parseOpen("not json", APPS), []);
        assert.deepEqual(parseOpen(JSON.stringify({{a: 1}}), APPS), []);
    """)


def test_invalid_or_external_ids_fall_back_and_explicit_hash_wins():
    node(f"""
        import assert from "node:assert/strict";
        import {{loadWorkspace, restoreApp}} from {BAR};
        const APPS = [{{id: "overview", name: "Overview", url: "/overview/"}}, {{id: "notes", name: "Notes", url: "https://notes.example/"}},
          {{id: "harness", name: "Harness", url: "/h"}}, {{id: "services", name: "Services", url: "/s", group: "machine"}},
          {{id: "ext", name: "Ext", url: "https://ext.example/", external: true}}];
        const GROUPS = [{{id: "machine", title: "Machine", kind: "tabs"}}];
        const withSaved = (current) => ({{get: (k) => k === "hub.current" ? current : null, set() {{}}}});
        assert.equal(loadWorkspace(withSaved("notes"), APPS, GROUPS, "", "overview").current, "notes");
        assert.equal(loadWorkspace(withSaved("removed"), APPS, GROUPS, "", "overview").current, "overview");
        assert.equal(loadWorkspace(withSaved("ext"), APPS, GROUPS, "", "overview").current, "overview");
        assert.equal(restoreApp("", "removed", APPS, GROUPS, "harness"), "harness");
        // explicit hash wins over saved state and is honoured, including a tabs group
        assert.equal(loadWorkspace(withSaved("notes"), APPS, GROUPS, "harness", "overview").current, "harness");
        assert.equal(loadWorkspace(withSaved("notes"), APPS, GROUPS, "machine", "overview").current, "machine");
        // an unknown explicit hash falls back to the configured start, not to old saved state
        assert.equal(loadWorkspace(withSaved("notes"), APPS, GROUPS, "removed", "overview").current, "overview");
    """)


def test_closing_apps_clears_saved_state_immediately():
    node(f"""
        import assert from "node:assert/strict";
        import {{loadWorkspace, closeWorkspace}} from {BAR};
        const APPS = [{{id: "overview", name: "Overview", url: "/overview/"}}, {{id: "harness", name: "Harness", url: "/h"}}];
        const saved = new Map([
          ["hub.current", "overview"],
          ["hub.open", JSON.stringify(["overview", "harness"])],
          ["hub.route.overview", "/overview/#today"],
          ["hub.route.harness", "/h#jobs"],
        ]);
        const store = {{get: (k) => saved.get(k) ?? null, set: (k, v) => v == null ? saved.delete(k) : saved.set(k, v)}};
        const left = closeWorkspace(store, ["overview", "harness"], ["overview"]);
        assert.deepEqual(left, ["harness"]);
        assert.equal(saved.has("hub.route.overview"), false);
        assert.equal(saved.get("hub.route.harness"), "/h#jobs");
        assert.deepEqual(JSON.parse(saved.get("hub.open")), ["harness"]);
        assert.equal(saved.get("hub.current"), "harness");
        assert.deepEqual(closeWorkspace(store, ["harness"], ["harness"]), []);
        assert.equal(saved.has("hub.open"), false);
        assert.equal(saved.has("hub.current"), false);
        assert.equal(saved.has("hub.route.harness"), false);
        assert.deepEqual(loadWorkspace(store, APPS, [], "", "overview"), {{open: [], current: "overview"}});
    """)


def test_inner_route_is_resolved_inside_the_app_and_checked_on_message():
    node(f"""
        import assert from "node:assert/strict";
        import {{routeUrl, routeApp}} from {BAR};
        const APPS = [{{id: "overview", name: "Overview", url: "/overview/"}}, {{id: "notes", name: "Notes", url: "https://notes.example/app/"}}];
        assert.equal(routeUrl(APPS[0], "/overview/#today"), "http://localhost/overview/#today");
        assert.equal(routeUrl(APPS[1], "/app/#note-4"), "https://notes.example/app/#note-4");
        assert.equal(routeUrl(APPS[1], "#note-4"), "https://notes.example/app/#note-4");
        for (const bad of ["https://evil.example/x", "//evil.example/x", "javascript:alert(1)", "relative", "/\\\\evil.example/x", "", null]) {{
          assert.equal(routeUrl(APPS[1], bad), null);
        }}
        const win = {{}};
        const frames = new Map([["notes", {{contentWindow: win}}]]);
        const ev = (o = {{}}) => ({{data: {{hub: "route", route: "/app/#note-4"}}, source: win, origin: "https://notes.example", ...o}});
        assert.equal(routeApp(ev(), frames, APPS).id, "notes");
        assert.equal(routeApp(ev({{origin: "https://evil.example"}}), frames, APPS), null);
        assert.equal(routeApp(ev({{source: {{}}}}), frames, APPS), null);
        assert.equal(routeApp(ev({{data: {{hub: "ready"}}}}), frames, APPS), null);
        assert.equal(routeApp(ev({{data: {{hub: "route", route: "//evil.example/x"}}}}), frames, APPS), null);
    """)


def test_inhub_reports_ready_and_route_to_the_parent_and_follows_changes():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import vm from "node:vm";
        const code = fs.readFileSync({INHUB}, "utf8");
        const listeners = {{}};
        const posted = [];
        const root = {{classList: {{added: [], add(name) {{ this.added.push(name); }}}}, dataset: {{}}}};
        const location = {{origin: "https://app.example", pathname: "/app/", search: "?tab=2", hash: "#one"}};
        const parent = {{postMessage(msg, target) {{ posted.push([msg, target]); }}}};
        const window = {{top: {{}}}};
        vm.runInNewContext(code, {{
          window, document: {{documentElement: root}}, location, parent,
          addEventListener: (type, fn) => {{ (listeners[type] ??= []).push(fn); }},
        }});
        assert.deepEqual(root.classList.added, ["in-hub"]);
        const json = (v) => JSON.parse(JSON.stringify(v));
        assert.deepEqual(json(posted), [
          [{{hub: "ready"}}, "*"],
          [{{hub: "route", route: "/app/?tab=2#one"}}, "*"],
        ]);
        assert.equal(typeof listeners.hashchange?.[0], "function");
        location.hash = "#two";
        listeners.hashchange[0]({{}});
        assert.deepEqual(json(posted.at(-1)), [{{hub: "route", route: "/app/?tab=2#two"}}, "*"]);
        location.hash = "#three";
        listeners.popstate[0]({{}});
        assert.deepEqual(json(posted.at(-1)), [{{hub: "route", route: "/app/?tab=2#three"}}, "*"]);
        listeners.message[0]({{origin: "https://app.example", data: {{hub: "theme", theme: "dark"}}}});
        assert.equal(root.dataset.theme, "dark");
        listeners.message[0]({{origin: "https://evil.example", data: {{hub: "theme", theme: "light"}}}});
        assert.equal(root.dataset.theme, "dark");
    """)


def test_inhub_posts_history_changes_and_a_stored_route_is_restored_after_refresh():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import vm from "node:vm";
        import {{routeUrl}} from {BAR};
        const code = fs.readFileSync({INHUB}, "utf8");
        const posted = [];
        const location = {{origin: "https://app.example", pathname: "/app/", search: "", hash: ""}};
        const parent = {{postMessage(msg, target) {{ posted.push([msg, target]); }}}};
        const calls = [];
        const setLoc = (url) => {{
          const hashAt = url.indexOf("#");
          const hash = hashAt >= 0 ? url.slice(hashAt) : "";
          const before = hashAt >= 0 ? url.slice(0, hashAt) : url;
          const searchAt = before.indexOf("?");
          location.pathname = searchAt >= 0 ? before.slice(0, searchAt) : before;
          location.search = searchAt >= 0 ? before.slice(searchAt) : "";
          location.hash = hash;
        }};
        const history = {{
          pushState(state, title, url) {{ calls.push(["pushState", this, state, title, url]); setLoc(url); return "pushed"; }},
          replaceState(state, title, url) {{ calls.push(["replaceState", this, state, title, url]); setLoc(url); return "replaced"; }},
        }};
        const window = {{top: {{}}}};
        vm.runInNewContext(code, {{
          window, document: {{documentElement: {{classList: {{add() {{}}}}, dataset: {{}}}}}}, location, parent, history,
          addEventListener: () => {{}},
        }});
        assert.equal(posted.length, 2);
        assert.equal(history.pushState(null, "", "/app/board?view=week#today"), "pushed");
        assert.equal(calls[0][1], history);
        assert.deepEqual(JSON.parse(JSON.stringify(posted.at(-1)[0])), {{hub: "route", route: "/app/board?view=week#today"}});
        assert.equal(history.replaceState(null, "", "/app/other?x=1"), "replaced");
        assert.equal(calls[1][1], history);
        assert.deepEqual(JSON.parse(JSON.stringify(posted.at(-1)[0])), {{hub: "route", route: "/app/other?x=1"}});
        // the hub saved that route; after a refresh the app opens at the same place instead of its root
        const saved = new Map([["hub.route.notes", posted.at(-1)[0].route]]);
        const apps = [{{id: "notes", name: "Notes", url: "https://app.example/app/"}}];
        assert.equal(routeUrl(apps[0], saved.get("hub.route.notes")), "https://app.example/app/other?x=1");
    """)
