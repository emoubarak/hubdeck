"""Overview AI usage: OpenRouter key rows show a project logo, with a generic fallback (run in node)."""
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


def test_ai_usage_key_rows_have_project_logo_and_generic_fallback():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, tone}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const iconsStart = src.indexOf("const I = {{");
        const iconsEnd = src.indexOf("const tile =", iconsStart);
        assert.ok(iconsStart >= 0 && iconsEnd > iconsStart, "I icon table declaration");
        const start = src.indexOf("/* ---------- 5. machines");
        const end = src.indexOf("function money(", start);
        assert.ok(start >= 0 && end > start);
        const el = {{ hidden: false }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{ ui: {{ sources: ["openrouter"] }}, loading: [], places: [
            {{ id: "shop", name: "Demo shop", icon: "store" }},
            {{ id: "content", name: "Content" }},
            {{ id: "brand", name: "Brand" }},
        ] }};
        const has = (k) => S.ui.sources.includes(k);
        const code = src.slice(iconsStart, iconsEnd) + "\\n" + src.slice(start, end);
        const {{ai}} = new Function("S", "has", "$", "put", "esc", "tone",
            code + "\\nreturn {{ai}};")(S, has, $, put, esc, tone);

        ai({{ openrouter: {{ month: 9, keys: [
            {{ name: "shop", month: 4, limit: 10 }},
            {{ name: "content", month: 3, limit: 5 }},
            {{ name: "unknown-project", month: 1, limit: null }},
            {{ name: "brand", month: 0.5, limit: 2 }},
            {{ name: "a-very-long-openrouter-key-name-that-should-truncate", month: 0.4, limit: null }},
        ] }} }});
        const rows = html.match(/<div class="fr">.*?(?=<div class="fr">|<\\/div><\\/div>)/g) || [];
        assert.equal((html.match(/class="fr"/g) || []).length, 5, "one row per key");
        assert.equal((html.match(/class="frlogo"/g) || []).length, 5, "every key row gets a logo slot");
        // Configured project icon: built-in SVG logo before the key name.
        assert.match(html, /class="frlogo"[^>]*><svg[^>]*class="ic"[^>]*><path d="M4 9V4h16v5/);
        assert.ok(html.indexOf('class="frlogo"') < html.indexOf("shop</span>"));
        // Project without a configured icon resolves to icons/<id>.png, with a fallback on error.
        assert.match(html, /<img src="\\.\\.\\/icons\\/content\\.png" alt="" onerror="[^"]*data:image\\/svg\\+xml/);
        // Matching by project id or project name both work.
        assert.match(html, /<img src="\\.\\.\\/icons\\/brand\\.png" alt="" onerror="[^"]*data:image\\/svg\\+xml/);
        // Unknown key: generic SVG fallback, never a broken image or an empty slot.
        assert.doesNotMatch(html, /icons\\/unknown-project\\.png/);
        assert.match(html, /class="frlogo"[^>]*><svg[^>]*class="ic"[^>]*><path d="M21 8a2 2 0/);
        // Long names keep their own truncating element next to the icon.
        assert.match(html, /<span class="frlabel">a-very-long-openrouter-key-name-that-should-truncate<\\/span>/);

        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const m = css.match(new RegExp("\\\\" + sel + "\\\\s*\\\\{{([^}}]*)\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        const logo = rule(".frlogo");
        assert.match(logo, /width\\s*:\\s*16px/);
        assert.match(logo, /height\\s*:\\s*16px/);
        assert.match(logo, /flex\\s*:\\s*none/);
        assert.match(logo, /align-items|place-items/);
        const label = rule(".frlabel");
        assert.match(label, /min-width\\s*:\\s*0/);
        assert.match(label, /overflow\\s*:\\s*hidden/);
        assert.match(label, /text-overflow\\s*:\\s*ellipsis/);
        assert.match(label, /white-space\\s*:\\s*nowrap/);
    """)
