"""Overview AI usage: OpenRouter keys share aligned columns and no Claude week ring is rendered (run in node)."""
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


def test_ai_usage_aligns_openrouter_keys_and_drops_claude_week():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, tone}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("/* ---------- 5. machines");
        const end = src.indexOf("function money(", start);
        assert.ok(start >= 0 && end > start);
        const el = {{ hidden: false }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{ ui: {{ sources: ["quota", "openrouter"] }}, loading: [] }};
        const has = (k) => S.ui.sources.includes(k);
        const {{ai}} = new Function("S", "has", "$", "put", "esc", "tone",
            src.slice(start, end) + "\\nreturn {{ai}};")(S, has, $, put, esc, tone);

        ai({{
            quota: {{ week: 42, resets: "2027-01-03T08:00:00" }},
            openrouter: {{ month: 6.4, keys: [
                {{ name: "a-very-long-openrouter-key-name-that-should-truncate", month: 4.1, limit: 10 }},
                {{ name: "scripts", month: 2.3, limit: 5 }},
            ] }},
        }});
        assert.ok(!html.includes("Claude week"), "Claude week label must not render");
        assert.ok(!html.includes("resets "), "Claude week resets text must not render");
        assert.ok(!/class="ring/.test(html), "Claude week ring must not render");
        assert.ok(html.includes("OpenRouter"));
        assert.equal((html.match(/class="fr"/g) || []).length, 2);
        assert.ok(!html.includes("aiw solo"), "single full-width AI usage block, no empty Claude slot");

        ai({{ openrouter: {{ month: 0, keys: [{{ name: "solo", month: 0, limit: null }}] }} }});
        assert.ok(!html.includes("Claude week"));
        assert.ok(html.includes("solo"));
        assert.ok(!/class="ring/.test(html));

        S.ui.sources = ["quota"];
        el.hidden = false;
        html = "";
        ai({{ quota: {{ week: 80, resets: "2027-01-03T08:00:00" }} }});
        assert.ok(el.hidden, "quota alone no longer opens AI usage");
        assert.ok(!html.includes("Claude week"));

        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const m = css.match(new RegExp("\\\\" + sel + "\\\\s*\\\\{{([^}}]*)\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        // Key rows share one grid so name, meter and value columns line up across keys.
        assert.match(rule(".frs"), /grid-template-columns\\s*:\\s*minmax\\(0,\\s*1fr\\)\\s+minmax\\([^)]*\\)\\s+auto/);
        assert.match(rule(".fr"), /display\\s*:\\s*(contents|subgrid)/);
        assert.doesNotMatch(rule(".fr"), /grid-template-columns/);
        // Long names truncate instead of widening the name column.
        const name = rule(".frname");
        assert.match(name, /min-width\\s*:\\s*0/);
        assert.match(name, /overflow\\s*:\\s*hidden/);
        assert.match(name, /text-overflow\\s*:\\s*ellipsis/);
        assert.match(name, /white-space\\s*:\\s*nowrap/);
        assert.match(rule(".frval"), /text-align\\s*:\\s*right/);
    """)
