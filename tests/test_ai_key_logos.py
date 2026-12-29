"""Overview AI usage: each OpenRouter key row shows its project logo, or a generic icon when no place matches (run in node)."""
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


def test_ai_key_rows_show_project_logo_with_fallback():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, tone}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("const I = {{");
        const end = src.indexOf("function money(", start);
        assert.ok(start >= 0 && end > start);
        const el = {{ hidden: false }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{
            ui: {{ sources: ["openrouter"] }},
            loading: [],
            places: [
                {{ id: "shop", name: "Shop", icon: "store" }},
                {{ id: "content", name: "Content" }},
                {{ id: "brand", name: "Demo shop" }},
            ],
        }};
        const has = (k) => S.ui.sources.includes(k);
        const {{ai}} = new Function("S", "has", "$", "put", "esc", "tone",
            src.slice(start, end) + "\\nreturn {{ai}};")(S, has, $, put, esc, tone);

        ai({{ openrouter: {{ month: 6.4, keys: [
            {{ name: "shop", month: 1, limit: 10 }},
            {{ name: "content", month: 1, limit: 10 }},
            {{ name: "Demo shop", month: 1, limit: 10 }},
            {{ name: "no-such-project-with-a-long-name", month: 1, limit: 10 }},
        ] }} }});

        const rows = html.split('class="fr"').slice(1);
        assert.equal(rows.length, 4);
        for (const [i, row] of rows.entries()) {{
            const logo = row.indexOf('<span class="frlogo"');
            assert.ok(logo >= 0, "row " + i + " has a logo");
        }}
        for (const row of rows) {{
            const logo = row.match(/<span class="frlogo"[^>]*>(.*?)<\\/span>/);
            assert.ok(logo, "logo markup");
            assert.ok(row.indexOf('<span class="frlogo"') < row.indexOf('</span>', row.indexOf('class="frlogo"') + 1) + 1);
        }}

        // Configured place icon wins (id match).
        assert.match(rows[0], /<span class="frlogo"[^>]*><svg class="ic"[^>]*>.*M4 9V4h16v5.*<\\/svg><\\/span>shop<\\/span>/);
        assert.doesNotMatch(rows[0], /<img src="\\.\\.\\/icons\\/shop\\.png"/);

        // A place without a configured icon uses icons/<id>.png with a letter-tile fallback.
        assert.match(rows[1], /<span class="frlogo"[^>]*><img src="\\.\\.\\/icons\\/content\\.png"[^>]*onerror="[^"]*data:image\\/svg\\+xml/);
        assert.match(rows[1], /<\\/span>content<\\/span>/);

        // A key matching only place.name (not place.id) resolves that place's logo.
        assert.match(rows[2], /<span class="frlogo"[^>]*><img src="\\.\\.\\/icons\\/brand\\.png"/);
        assert.match(rows[2], /<\\/span>Demo shop<\\/span>/);

        // No matching place: generic fallback icon, never a broken image.
        assert.match(rows[3], /<span class="frlogo"[^>]*><svg class="ic"[^>]*>.*M21 8a2 2 0 0 0-1-1\\.7.*<\\/svg><\\/span>no-such-project-with-a-long-name<\\/span>/);
        assert.doesNotMatch(rows[3], /<img/);

        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const m = css.match(new RegExp("\\\\" + sel + "\\\\s*\\\\{{([^}}]*)\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        // Logo is small and inline before the name; .frname stays a block text box so backup rows still ellipsize.
        const name = rule(".frname");
        assert.match(name, /overflow\\s*:\\s*hidden/);
        assert.match(name, /text-overflow\\s*:\\s*ellipsis/);
        assert.match(name, /white-space\\s*:\\s*nowrap/);
        assert.doesNotMatch(name, /display\\s*:\\s*(inline-)?flex/);
        const logo = rule(".frlogo");
        assert.match(logo, /width\\s*:\\s*16px/);
        assert.match(logo, /height\\s*:\\s*16px/);
        assert.match(logo, /display\\s*:\\s*(inline-flex|inline-block)/);
    """)
