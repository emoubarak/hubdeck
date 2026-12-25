// node --test tests/*.mjs
import {test} from "node:test";
import assert from "node:assert/strict";
import {layout, flatten, startApp, readyApp, originOf, isExternal} from "../bar.js";
import {verdict} from "../overview/verdict.js";

const GROUPS = [{id: "machine", title: "Machine", kind: "tabs", icon: "services"}, {id: "music", title: "Music", kind: "drawer"}, {id: "tools", title: "Tools", kind: "drawer"}];
const APPS = [{id: "overview", name: "Overview", url: "/overview/"}, {id: "notes", name: "Notes", url: "https://notes.example/"},
  {id: "services", name: "Services", url: "/s", group: "machine"}, {id: "models", name: "Models", url: "/m", group: "machine"},
  {id: "tuner", name: "Tuner", url: "/t", group: "music"}, {id: "harness", name: "Harness", url: "/h", group: "tools"}];

test("a tabs group is one entry of the bar, a drawer group goes to More", () => {
  const {bar, more} = layout(APPS, GROUPS);
  assert.deepEqual(bar.map((e) => e.name), ["Overview", "Notes", "Machine"]);
  assert.deepEqual(bar.at(-1).apps.map((a) => a.id), ["services", "models"]);
  assert.deepEqual(more.map((g) => [g.title, g.apps.map((a) => a.id)]), [["Music", ["tuner"]], ["Tools", ["harness"]]]);
});

test("a saved order keeps every app, and a tabs group moves as one", () => {
  const plan = layout(APPS, GROUPS);
  const next = flatten(["machine", "overview", "notes"], {music: ["tuner"]}, plan);
  assert.deepEqual(next, ["services", "models", "overview", "notes", "tuner", "harness"]);
});

test("without groups the list is a plain bar", () => {
  const plan = layout(APPS);
  assert.equal(plan.bar.length, APPS.length);
  assert.deepEqual(plan.more, []);
});

test("an external app opens apart, never as the start app", () => {
  const EXT = [{id: "ext", name: "Ext", url: "https://ext.example/", external: true}, {id: "plain", name: "Plain", url: "/p"}];
  assert.equal(isExternal(EXT[0]), true);
  assert.equal(isExternal(EXT[1]), false);
  assert.equal(isExternal({external: "true"}), false);
  assert.equal(isExternal(null), false);
  assert.equal(startApp("", EXT), "plain");            // first app is external: skipped
  assert.equal(startApp("ext", EXT), "plain");          // the address names it, still not on load
  assert.equal(startApp("", EXT, [], "ext"), "plain");  // configured start is external: skipped
  assert.equal(startApp("plain", EXT), "plain");
  assert.equal(startApp("", [EXT[0]]), "ext");          // nothing framable: the app itself
  const onlyExtGroup = [{id: "x", name: "X", url: "/x", group: "g", external: true}, {id: "y", name: "Y", url: "/y"}];
  assert.equal(startApp("g", onlyExtGroup, [{id: "g", title: "G", kind: "tabs"}]), "y");
});

test("the start app opens unless the address names one", () => {
  assert.equal(startApp("", APPS, GROUPS), "overview");
  assert.equal(startApp("", APPS, GROUPS, "notes"), "notes");
  assert.equal(startApp("harness", APPS, GROUPS), "harness");
  assert.equal(startApp("machine", APPS, GROUPS), "machine");
  assert.equal(startApp("nope", APPS, GROUPS), "overview");
  assert.equal(startApp("", [{id: "a"}]), "a");
});

test("only a known frame, from its app's origin, gets the theme", () => {
  const win = {}, frames = new Map([["notes", {contentWindow: win}]]);
  const ev = (o = {}) => ({data: {hub: "ready"}, source: win, origin: originOf("https://notes.example/x"), ...o});
  assert.equal(readyApp(ev(), frames, APPS).id, "notes");
  assert.equal(readyApp(ev({origin: "https://evil.example"}), frames, APPS), null);
  assert.equal(readyApp(ev({source: {}}), frames, APPS), null);
  assert.equal(readyApp(ev({data: {hub: "theme"}}), frames, APPS), null);
});

test("All calm only when nothing needs you and every source was read", () => {
  const v = (o) => verdict({needs: 0, down: 0, unread: [], reading: [], ...o});
  assert.equal(v({}).say, "All calm, nothing needs you");
  assert.equal(v({needs: 1}).say, "1 thing needs you");
  assert.equal(v({sources: 0}).say, "No data source configured");
  assert.equal(v({sources: 0, down: 1, needs: 1}).weather, "storm");
  for (const o of [{unread: ["Routines"]}, {reading: ["CI"]}, {needs: 2, unread: ["CI"]}]) {
    assert.doesNotMatch(v(o).say, /All calm/);
    assert.equal(v(o).weather, "cloudy");
  }
});
