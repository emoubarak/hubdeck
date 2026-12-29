"""Overview Machines: every machine shows its identity and an online/offline state with icon and label (run in node)."""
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


def test_machines_render_identity_and_online_offline_state_with_icon_and_label():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, gb, pct, tone}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("const I = {{");
        const end = src.indexOf("function ai(", start);
        assert.ok(start >= 0 && end > start);
        const ui = {{ main_machine: "desktop", machine_icons: {{ pixel: "phone", galaxy: "monitor" }} }};
        const S = {{ ui, machines: [] }};
        const el = {{ hidden: false }};
        let html = "";
        const cells = (n, f) => Array.from({{ length: n }}, (_, i) => f(i)).join("");
        const {{machines}} = new Function("S", "$", "put", "cells", "esc", "gb", "pct", "tone",
            src.slice(start, end) + "\\nreturn {{bigMachine, machines}};")(S, () => el, (_el, out) => {{ html = out; }}, cells, esc, gb, pct, tone);

        machines({{ ui, machines: [
            {{ id: "desktop", name: "Surface", online: true, cpu: 20, ram_used: 8 * 2 ** 30, ram_total: 16 * 2 ** 30, disk: 40 }},
            {{ id: "hp", name: "HP", online: true }},
            {{ id: "hetzner", name: "hetzner", online: true }},
            {{ id: "pixel", name: "Pixel 8 Pro", online: false }},
            {{ id: "galaxy", name: "Galaxy A16", online: true }},
        ] }});

        for (const name of ["Surface", "HP", "hetzner", "Pixel 8 Pro", "Galaxy A16"]) {{
            assert.ok(html.includes(">" + name + "</"), "missing machine " + name);
        }}
        // Machine identity icons stay visible (configured icon, not only the name).
        assert.ok(html.includes('<rect x="6" y="2" width="12" height="20" rx="2.5"/>'));
        assert.ok(html.includes('<rect x="3" y="4" width="18" height="12" rx="2"/>'));

        // Every machine, main included, carries a state badge with an icon and a visible word.
        const states = [...html.matchAll(/<span class="mstate (online|offline)">(<svg[^>]*>.*?<\\/svg>)<span>([^<]+)<\\/span><\\/span>/g)];
        assert.equal(states.length, 5, html);
        assert.equal(states.filter((m) => m[1] === "online").length, 4);
        assert.equal(states.filter((m) => m[1] === "offline").length, 1);
        for (const m of states) assert.equal(m[3], m[1]);
        const offlineIcon = states.find((m) => m[1] === "offline")[2];
        const onlineIcon = states.find((m) => m[1] === "online")[2];
        assert.notEqual(offlineIcon, onlineIcon, "online and offline icons must differ, not only their color");

        const css = fs.readFileSync({CSS}, "utf8");
        // Offline differs in shape too (dashed badge), and the row keeps full identity opacity.
        assert.match(css, /\\.mstate\\.offline\\s*\\{{[^}}]*border-style:\\s*dashed/);
        assert.doesNotMatch(css, /\\.other\\.off\\s*\\{{[^}}]*opacity/);
    """)
