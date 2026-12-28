import os
import subprocess

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_node(source):
    result = subprocess.run(
        ["node", "--input-type=module", "--eval", source],
        cwd=ENGINE, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout


APPS = """
const APPS = [
  {id: "overview", name: "Overview", url: "/overview/"},
  {id: "notes", name: "Notes", url: "https://notes.example/"},
  {id: "services", name: "Services", url: "/s", group: "machine"},
  {id: "models", name: "Models", url: "/m", group: "machine"},
  {id: "ext", name: "Ext", url: "https://ext.example/", external: true},
];
const GROUPS = [{id: "machine", title: "Machine", kind: "tabs"}];
"""


def test_open_apps_persist_and_drop_unknown_or_external_ids():
    run_node(APPS + """
import assert from "node:assert/strict";
import {parseOpen} from "./bar.js";
assert.deepEqual(parseOpen('["notes","overview","notes"]', APPS), ["notes", "overview"]);
assert.deepEqual(parseOpen('["gone","ext","notes"]', APPS), ["notes"]);
assert.deepEqual(parseOpen("not json", APPS), []);
assert.deepEqual(parseOpen('{"open":["notes"]}', APPS), []);
assert.deepEqual(parseOpen(null, APPS), []);
""")


def test_last_active_app_restores_unless_hash_wins_or_saved_is_invalid():
    run_node(APPS + """
import assert from "node:assert/strict";
import {restoredApp} from "./bar.js";
assert.equal(restoredApp("", "notes", APPS, GROUPS), "notes");
assert.equal(restoredApp("", "services", APPS, GROUPS), "services");
assert.equal(restoredApp("", "gone", APPS, GROUPS), "overview");
assert.equal(restoredApp("", "ext", APPS, GROUPS), "overview");
assert.equal(restoredApp("", null, APPS, GROUPS), "overview");
assert.equal(restoredApp("notes", "overview", APPS, GROUPS), "notes");
assert.equal(restoredApp("machine", "notes", APPS, GROUPS), "machine");
assert.equal(restoredApp("gone", "notes", APPS, GROUPS), "overview");
assert.equal(restoredApp("ext", "notes", APPS, GROUPS), "overview");
assert.equal(restoredApp("", "notes", APPS, GROUPS, "overview"), "notes");
""")


def test_route_reported_by_an_app_is_validated_and_restored_under_its_origin():
    run_node(APPS + """
import assert from "node:assert/strict";
import {routeFrom, routeUrl, routeApp} from "./bar.js";
assert.equal(routeFrom({hub: "route", route: "/notes/42?tab=1#top"}), "/notes/42?tab=1#top");
assert.equal(routeFrom({hub: "route", path: "/notes/42", hash: "#top"}), "/notes/42#top");
assert.equal(routeFrom({hub: "route", hash: "#top"}), "#top");
assert.equal(routeFrom({hub: "route", route: "https://evil.example/x"}), null);
assert.equal(routeFrom({hub: "ready"}), null);
assert.equal(routeUrl("https://notes.example/app", "/app/42?tab=1#top"), "https://notes.example/app/42?tab=1#top");
assert.equal(routeUrl("https://notes.example/app", "#top"), "https://notes.example/app#top");
assert.equal(routeUrl("https://notes.example/app", "//evil.example/x"), "https://notes.example/app");
assert.equal(routeUrl("https://notes.example/app", "https://evil.example/x"), "https://notes.example/app");
assert.equal(routeUrl("https://notes.example/app", null), "https://notes.example/app");
const win = {};
const frames = new Map([["notes", {contentWindow: win}]]);
const event = (data, origin = "https://notes.example") => ({data, source: win, origin});
assert.deepEqual(routeApp(event({hub: "route", route: "/notes/42"}), frames, APPS), {id: "notes", route: "/notes/42"});
assert.equal(routeApp(event({hub: "route", route: "/notes/42"}, "https://evil.example"), frames, APPS), null);
assert.equal(routeApp(event({hub: "ready"}), frames, APPS), null);
""")


def test_inhub_reports_the_route_on_load_and_navigation():
    run_node("""
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import {routeApp, readyApp, recordRoute} from "./bar.js";

const INSIDE_APPS = [
  {id: "overview", name: "Overview", url: "/overview/"},
  {id: "notes", name: "Notes", url: "https://notes.example/"},
];
function memoryStore() {
  const m = new Map();
  return {get: (k) => (m.has(k) ? m.get(k) : null), set: (k, v) => { if (v == null) m.delete(k); else m.set(k, v); }};
}
function boot({hubOrigin, appOrigin}) {
  const delivered = [];
  const dropped = [];
  const handlers = {};
  const location = {origin: appOrigin, pathname: "/notes", search: "?a=1", hash: "#one"};
  const history = {
    pushState(state, title, url) { location.pathname = url; location.search = ""; location.hash = ""; return "ok"; },
    replaceState(state, title, url) { location.pathname = url; location.search = ""; location.hash = ""; return "done"; },
  };
  const root = {dataset: {}, classList: {add() {}}};
  const window = {top: {}};
  const parent = {
    postMessage(data, target) {
      if (target !== "*" && target !== hubOrigin) { dropped.push({data, target}); return; }
      delivered.push({data, target});
    },
  };
  vm.runInNewContext(fs.readFileSync("inhub.js", "utf8"), {
    window, location, history, parent,
    document: {documentElement: root},
    addEventListener(type, fn) { (handlers[type] ||= []).push(fn); },
  });
  return {delivered, dropped, handlers, location, history};
}

// the app origin differs from the hub origin: posting to location.origin would be dropped by the browser
const HUB = "http://127.0.0.1:8530";
const APP = "https://notes.example";
const ctx = boot({hubOrigin: HUB, appOrigin: APP});
const hubWindow = {};
const frames = new Map([["notes", {contentWindow: hubWindow}]]);
const store = memoryStore();
const receive = (m) => {
  const ev = {data: m.data, source: hubWindow, origin: APP};
  if (m.data.hub === "ready") { assert.equal(readyApp(ev, frames, INSIDE_APPS)?.id, "notes"); return; }
  recordRoute(store, ev, frames, INSIDE_APPS);
};
assert.equal(ctx.dropped.length, 0);
assert.ok(ctx.delivered.some((m) => m.data.hub === "ready"));
for (const m of ctx.delivered) receive(m);
const lastRoute = () => ctx.delivered.filter((m) => m.data.hub === "route").at(-1);
assert.equal(lastRoute().data.route, "/notes?a=1#one");
assert.equal(store.get("hub.route.notes"), "/notes?a=1#one");
ctx.location.hash = "#two";
ctx.handlers.hashchange[0]();
receive(ctx.delivered.at(-1));
assert.equal(lastRoute().data.route, "/notes?a=1#two");
assert.equal(store.get("hub.route.notes"), "/notes?a=1#two");
assert.equal(ctx.history.pushState(null, "", "/notes/42"), "ok");
receive(ctx.delivered.at(-1));
assert.equal(lastRoute().data.route, "/notes/42");
assert.equal(store.get("hub.route.notes"), "/notes/42");

// same-origin apps keep working too
const same = boot({hubOrigin: APP, appOrigin: APP});
assert.equal(same.dropped.length, 0);
assert.ok(same.delivered.some((m) => m.data.hub === "ready"));
assert.equal(same.delivered.filter((m) => m.data.hub === "route").at(-1).data.route, "/notes?a=1#one");
""")


def test_workspace_load_restores_current_and_open_order_and_hash_wins():
    run_node(APPS + """
import assert from "node:assert/strict";
import {loadWorkspace, touchOpen} from "./bar.js";
const memoryStore = (init = {}) => {
  const m = new Map(Object.entries(init));
  return {get: (k) => (m.has(k) ? m.get(k) : null), set: (k, v) => { if (v == null) m.delete(k); else m.set(k, v); }};
};

// refresh without hash restores the last active app and the open list order
let store = memoryStore({ "hub.current": "notes", "hub.open": '["notes","overview"]' });
let boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "notes");
assert.deepEqual(boot.open, ["notes", "overview"]);
assert.equal(store.get("hub.current"), "notes");
assert.equal(store.get("hub.open"), '["notes","overview"]');

// switching updates the saved state, and the next refresh comes back on that app first
const open = touchOpen(store, "models", boot.open);
assert.deepEqual(open, ["models", "notes", "overview"]);
store.set("hub.open", JSON.stringify(open));
store.set("hub.current", "models");
store.set("hub.route.notes", "/notes/42?tab=1#top");
boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "models");
assert.deepEqual(boot.open, ["models", "notes", "overview"]);

// an explicit valid hash wins and updates saved state
store = memoryStore({ "hub.current": "notes", "hub.open": '["notes"]' });
boot = loadWorkspace(store, APPS, GROUPS, "overview", "services");
assert.equal(boot.current, "services");
assert.equal(store.get("hub.current"), "services");
const afterHash = touchOpen(store, boot.current, boot.open);
assert.deepEqual(afterHash, ["services", "notes"]);
assert.equal(store.get("hub.open"), '["services","notes"]');
""")


def test_workspace_drops_removed_external_and_invalid_ids():
    run_node(APPS + """
import assert from "node:assert/strict";
import {loadWorkspace} from "./bar.js";
const memoryStore = (init = {}) => {
  const m = new Map(Object.entries(init));
  return {get: (k) => (m.has(k) ? m.get(k) : null), set: (k, v) => { if (v == null) m.delete(k); else m.set(k, v); }};
};

// removed and external ids are dropped from the open list
let store = memoryStore({ "hub.current": "gone", "hub.open": '["gone","ext","notes","nope"]' });
let boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "overview");
assert.deepEqual(boot.open, ["notes"]);
assert.equal(store.get("hub.current"), "overview");
assert.equal(store.get("hub.open"), '["notes"]');

// an external saved current falls back to START
store = memoryStore({ "hub.current": "ext", "hub.open": '["ext"]' });
boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "overview");
assert.deepEqual(boot.open, []);
assert.equal(store.get("hub.current"), "overview");
assert.equal(store.get("hub.open"), null);

// an invalid or external hash also falls back to START and stores it
for (const hash of ["gone", "ext", "nope"]) {
  store = memoryStore({ "hub.current": "notes", "hub.open": '["notes"]' });
  boot = loadWorkspace(store, APPS, GROUPS, "overview", hash);
  assert.equal(boot.current, "overview");
  assert.equal(store.get("hub.current"), "overview");
}
""")


def test_route_message_from_a_known_frame_is_saved_and_close_forgets_it():
    run_node(APPS + """
import assert from "node:assert/strict";
import {loadWorkspace, recordRoute, closeWorkspace, routeUrl} from "./bar.js";
const memoryStore = (init = {}) => {
  const m = new Map(Object.entries(init));
  return {get: (k) => (m.has(k) ? m.get(k) : null), set: (k, v) => { if (v == null) m.delete(k); else m.set(k, v); }};
};
const win = {};
const frames = new Map([["notes", {contentWindow: win}]]);
const store = memoryStore({ "hub.current": "notes", "hub.open": '["notes","services"]' });

// a route message from the known frame and its origin is stored; a bad origin is ignored
const good = {data: {hub: "route", route: "/notes/42?tab=1#top"}, source: win, origin: "https://notes.example"};
assert.deepEqual(recordRoute(store, good, frames, APPS), {id: "notes", route: "/notes/42?tab=1#top"});
assert.equal(store.get("hub.route.notes"), "/notes/42?tab=1#top");
const bad = {...good, origin: "https://evil.example"};
assert.equal(recordRoute(store, bad, frames, APPS), null);
assert.equal(store.get("hub.route.notes"), "/notes/42?tab=1#top");

// reload restores the app at its saved route
let boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "notes");
assert.deepEqual(boot.open, ["notes", "services"]);
assert.equal(routeUrl("https://notes.example/app", store.get(`hub.route.${boot.current}`)), "https://notes.example/notes/42?tab=1#top");

// closing an app clears its route and open/current state immediately, so it does not come back on refresh
const next = closeWorkspace(store, ["notes"], boot.open);
assert.deepEqual(next, ["services"]);
assert.equal(store.get("hub.route.notes"), null);
assert.equal(store.get("hub.open"), '["services"]');
assert.equal(store.get("hub.current"), "services");
boot = loadWorkspace(store, APPS, GROUPS, "overview", "");
assert.equal(boot.current, "services");
assert.deepEqual(boot.open, ["services"]);
assert.equal(store.get("hub.route.notes"), null);
assert.equal(routeUrl("https://notes.example/app", store.get("hub.route.notes")), "https://notes.example/app");

// closing the last open app removes hub.open and clears hub.current
const rest = closeWorkspace(store, ["services"], boot.open);
assert.deepEqual(rest, []);
assert.equal(store.get("hub.open"), null);
assert.equal(store.get("hub.current"), null);
assert.equal(store.get("hub.route.services"), null);
""")


def test_hub_wires_workspace_state_into_the_page():
    source = open(os.path.join(ENGINE, "hub.js"), encoding="utf-8").read()
    for piece in ("loadWorkspace(store, APPS, GROUPS, START, location.hash.slice(1))",
                  "touchOpen(store, a.id, recent)", "closeWorkspace(store, gone, recent)",
                  "recordRoute(store, e, frames, APPS)",
                  "routeUrl(a.url, store.get(`hub.route.${a.id}`))"):
        assert piece in source
