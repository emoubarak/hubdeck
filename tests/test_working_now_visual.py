"""Overview Working now: running rows carry visual tiles and a live status cue, groups stay separate, idle stays folded (run in node)."""
import json
import subprocess
import textwrap
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
OVERVIEW = json.dumps(str(ENGINE / "overview" / "overview.js"))
FORMAT = json.dumps((ENGINE / "overview" / "format.js").as_uri())
CSS = json.dumps(str(ENGINE / "overview" / "overview.css"))


def node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", textwrap.dedent(script)], cwd=ENGINE, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr


def test_working_now_groups_visual_tiles_live_cue_and_folded_idle():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, plural, ago, since, at, month, shortDate, eur, gb, pct, tone}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("const I = {{");
        const end = src.indexOf("function places(", start);
        assert.ok(start >= 0 && end > start);
        globalThis.document = {{ querySelector: () => null }};
        const el = {{ dataset: {{}} }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{
            ui: {{ links: {{ agents: "" }}, main_machine: "desktop", machine_icons: {{ phone: "phone" }} }},
            machines: [{{ id: "desktop", name: "Surface" }}, {{ id: "laptop", name: "Laptop" }}],
            places: [
                {{ id: "shop", name: "Demo shop", icon: "store" }},
                {{ id: "blog", name: "Demo blog", icon: "pen" }},
            ],
        }};
        const link = (k) => S.ui.links[k] || "";
        const {{now}} = new Function("S", "$", "put", "link", "esc", "plural", "ago", "since", "at", "month", "shortDate", "eur", "gb", "pct", "tone",
            src.slice(start, end) + "\\nreturn {{now}};")(S, $, put, link, esc, plural, ago, since, at, month, shortDate, eur, gb, pct, tone);

        now({{
            sessions: [
                {{ id: "s1", title: "Add export", title_en: "Add export", state: "working", machine: "desktop", place: "shop", idle_s: 10 }},
                {{ id: "s2", title: "Fix blog", title_en: "Fix blog", state: "working", machine: "laptop", place: "blog", idle_s: 20 }},
                {{ id: "s3", title: "Pick theme", title_en: "Pick theme", state: "idle", machine: "desktop", place: "blog", idle_s: 500 }},
            ],
            agents: {{ running: [{{ goal: "Check prices", goal_en: "Check prices", profile: "recherche", sites: ["shop.example"], url: null }}] }},
            routines: [{{ name: "r1", title: "News digest", place: "blog", running: true }}],
        }});

        // Four separate groups: one per machine, Browsie, Routines.
        const activeHtml = html.slice(0, html.indexOf('<details class="idle">'));
        const parts = activeHtml.split('<div class="group">').slice(1);
        assert.equal(parts.length, 4);
        for (const [i, name] of [[0, "Surface"], [1, "Laptop"], [2, "Browsie"], [3, "Routines"]]) {{
            assert.match(parts[i], new RegExp('<div class="ghead"><span class="tile mini gicon[^"]*"[^>]*><svg class="ic"'));
            assert.ok(parts[i].includes(">" + name + "</span>"), "group " + name + " header");
            assert.ok(parts[i].includes('<ul class="rows-list">'));
        }}

        // Each running row has a visual tile and an explicit live cue with text, not just a dot.
        const runRows = parts.flatMap((p) => p.match(/<li>.*?<\\/li>/g) || []);
        assert.equal(runRows.length, 4);
        let activeTiles = 0;
        for (const row of runRows) {{
            assert.match(row, /<span class="tile mini now-tile[^"]*"[^>]*>/, "running row tile");
            activeTiles++;
            assert.match(row, /<span class="run-tag"><span class="live-dot" aria-hidden="true"><\\/span><span>Running<\\/span><\\/span>/);
        }}
        assert.equal(activeTiles, 4);

        // Tiles show the place icon or the Browsie app icon.
        assert.ok(parts[0].includes("M4 9V4h16v5"), "shop place icon");
        assert.ok(parts[1].includes("M12 20h9"), "blog place icon");
        assert.match(parts[2], /<img src="\\.\\.\\/icons\\/browsie\\.png"/);
        assert.ok(parts[3].includes("M12 20h9"), "routine place icon");

        // Idle sessions stay folded, readable and keep their place visual.
        const idleAt = html.indexOf('<details class="idle">');
        assert.ok(idleAt > 0);
        const idle = html.slice(idleAt);
        assert.ok(idle.includes("1 idle session"));
        assert.ok(idle.includes('data-act="session:s3"'));
        assert.ok(idle.includes("Pick theme"));
        assert.match(idle, /<span class="tile[^"]*xs"[^>]*><svg class="ic"/);
        assert.ok(idle.includes("Demo blog"));
        assert.ok(idle.includes("Surface"));
        assert.ok(idle.includes("ago"));

        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const idx = css.indexOf(sel + " {{");
            assert.ok(idx >= 0, "missing CSS rule " + sel);
            const start = css.indexOf("{{", idx) + 1;
            return css.slice(start, css.indexOf("}}", start));
        }};
        assert.match(rule(".group + .group"), /border-top\\s*:/);
        assert.match(rule(".tile.now-tile"), /width\\s*:\\s*40px/);
        assert.match(rule(".ghead .tile.gicon"), /width\\s*:\\s*28px/);
        assert.match(rule(".run-tag"), /color\\s*:\\s*var\\(--ok\\)/);
        assert.match(rule(".tile.xs"), /width\\s*:\\s*26px/);

        // Effective cascade for .ghead > .tile.gicon > .ic must resolve to 15px,
        // not be overridden by the later generic .tile.mini .ic rule.
        const clean = css.replace(/\\/\\*[\\s\\S]*?\\*\\//g, "");
        const rules = [];
        const re = /([^{{}}]+)\\{{([^{{}}]*)\\}}/g;
        let m;
        while ((m = re.exec(clean))) {{
            for (const sel of m[1].split(",")) {{
                rules.push({{ sel: sel.trim(), body: m[2], order: m.index }});
            }}
        }}
        const allowed = new Set(["ghead", "tile", "mini", "gicon", "ic"]);
        const matchesGiconIc = (sel) => {{
            const classes = [...sel.matchAll(/\\.([A-Za-z0-9_-]+)/g)].map((x) => x[1]);
            if (!classes.includes("ic")) return false;
            return classes.every((c) => allowed.has(c));
        }};
        const spec = (sel) => (sel.match(/[.#\\[]|:(?!:)/g) || []).length;
        const decl = (body, prop) => {{
            const dm = body.match(new RegExp("(?:^|;)\\\\s*" + prop + "\\\\s*:\\\\s*([^;]+)"));
            return dm ? dm[1].trim() : null;
        }};
        const candidates = rules.filter((r) => matchesGiconIc(r.sel)).map((r) => ({{
            sel: r.sel,
            spec: spec(r.sel),
            order: r.order,
            width: decl(r.body, "width"),
            height: decl(r.body, "height"),
        }}));
        assert.ok(candidates.length >= 2, "expected both gicon and tile.mini rules to match");
        candidates.sort((a, b) => a.spec - b.spec || a.order - b.order);
        const winner = candidates[candidates.length - 1];
        assert.equal(winner.width, "15px", "effective .ghead .tile.gicon .ic width was " + winner.width + " from " + winner.sel);
        assert.equal(winner.height, "15px", "effective .ghead .tile.gicon .ic height was " + winner.height + " from " + winner.sel);
    """)
