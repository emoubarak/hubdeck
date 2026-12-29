"""Overview Places icons: every place renders an icon and a broken logo falls back to a letter tile (run in node)."""
import json
import subprocess
import textwrap
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
OVERVIEW = json.dumps(str(ENGINE / "overview" / "overview.js"))
FORMAT = json.dumps((ENGINE / "overview" / "format.js").as_uri())


def node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", textwrap.dedent(script)], cwd=ENGINE, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr


def test_places_always_render_an_icon_and_fall_back_to_a_letter_tile():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("const I = {{");
        const end = src.indexOf("const tile =", start);
        assert.ok(start >= 0 && end > start);
        const {{placeIcon}} = new Function("esc", src.slice(start, end) + "\\nreturn {{placeIcon}};")(esc);

        const builtin = placeIcon({{id: "shop", name: "Shop", icon: "store"}});
        assert.match(builtin, /^<svg[^>]*class="ic"/);

        const withLogo = placeIcon({{id: "content", name: "Content"}});
        assert.match(withLogo, /<img src="\\.\\.\\/icons\\/content\\.png"/);
        assert.match(withLogo, /onerror="[^"]*data:image\\/svg\\+xml/);

        const textOnly = placeIcon({{name: "New place"}});
        assert.match(textOnly, /<img src="data:image\\/svg\\+xml,[^"]*" alt="">/);
        assert.doesNotMatch(textOnly, />New place</);
        assert.match(placeIcon(null), /^<svg[^>]*class="ic"/);
    """)
