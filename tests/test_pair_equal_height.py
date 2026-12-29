"""Overview AI usage and Money panels share one stretched grid row so both sections match height (run in node)."""
import json
import subprocess
import textwrap
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
CSS = json.dumps(str(ENGINE / "overview" / "overview.css"))
HTML = json.dumps(str(ENGINE / "overview" / "index.html"))


def node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", textwrap.dedent(script)], cwd=ENGINE, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr


def test_ai_usage_and_money_panels_stretch_to_equal_height():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        const css = fs.readFileSync({CSS}, "utf8");
        const html = fs.readFileSync({HTML}, "utf8");
        const rule = (sel, source = css) => {{
            const escaped = sel.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
            const m = source.match(new RegExp("(?:^|\\n)\\\\s*" + escaped + "\\\\s*\\\\{{([^}}]*)\\\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        const pair = rule(".pair");
        assert.match(pair, /display\\s*:\\s*grid/);
        assert.match(pair, /grid-template-columns\\s*:\\s*minmax\\(0,\\s*1fr\\)\\s+minmax\\(0,\\s*1fr\\)/);
        // A stretched grid row makes both panel boxes fill the tallest section, whatever each one contains.
        assert.match(pair, /align-items\\s*:\\s*stretch/);
        assert.doesNotMatch(pair, /align-items\\s*:\\s*(start|end|center)/);
        // The two sections are direct children of that row and the panels do not cap or clip their stretched height.
        assert.match(html, /<div class="pair">\\s*<section id="ai" class="panel"><\\/section>\\s*<section id="money" class="panel"><\\/section>\\s*<\\/div>/);
        const panel = rule(".panel");
        assert.doesNotMatch(panel, /(^|;)\\s*height\\s*:/);
        assert.doesNotMatch(panel, /overflow\\s*:\\s*(hidden|clip)/);
        assert.doesNotMatch(css, /\\.pair\\s*>\\s*\\.panel\\s*\\{{[^}}]*(align-self|height)/);
        // Mobile stacks the same two panels in one column without fixed heights that could clip them.
        const mobile = css.match(/@media \\(max-width: 900px\\)\\s*\\{{([\\s\\S]*?)\\n\\}}/);
        assert.ok(mobile, "missing mobile breakpoint");
        assert.match(mobile[1], /\\.pair,\\s*\\.mgrid\\s*\\{{[^}}]*grid-template-columns\\s*:\\s*minmax\\(0,\\s*1fr\\)/);
        assert.match(mobile[1], /\\.pair\\s*\\{{[^}}]*gap\\s*:\\s*0/);
    """)
