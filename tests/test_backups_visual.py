"""Overview backups: status items with icons and labels instead of meter bars (run in node)."""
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


def test_backups_use_status_items_not_meter_bars():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, plural}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("const I = {{");
        const end = src.indexOf("function tickets(", start);
        assert.ok(start >= 0 && end > start);
        const el = {{ hidden: false, open: false, dataset: {{}} }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const fold = (_el, out) => put(_el, out);
        const {{backups}} = new Function("$", "put", "fold", "esc", "plural", "Date",
            src.slice(start, end) + "\\nreturn {{backups}};")((s) => el, put, fold, esc, plural, Date);

        const now = Date.now() / 1000;
        const iso = (secondsAgo) => new Date((now - secondsAgo) * 1000).toISOString();
        backups({{
            backups: {{
                max_hours: 26,
                snapshots: [{{ repo: "restic-shop", ok: true, at: iso(3600) }}],
                jobs: [
                    {{ name: "backup", label: "Nightly backup", ok: true, last: now - 6 * 3600 }},
                    {{ name: "old", label: "Old backup", ok: true, last: now - 30 * 3600 }},
                    {{ name: "broken", label: "Broken backup", ok: false, last: now - 2 * 3600 }},
                ],
            }},
        }});

        // No meter bars and no "full bar" legend remain.
        assert.doesNotMatch(html, /class="meter"/);
        assert.ok(!html.includes("Full bar"));
        assert.ok(!html.includes("backup-note"));

        // Section summary still counts problems.
        assert.ok(html.includes('<span class="fmeta">2 problems</span>'));

        // Items render as a list of status rows, each with an icon, a text label and an age.
        const names = ["Snapshot shop", "Nightly backup", "Old backup", "Broken backup"];
        const states = ["ok", "ok", "warn", "bad"];
        const labels = ["OK", "OK", "Stale", "Failed"];
        const ages = ["1 h ago", "6 h ago", "30 h ago", "2 h ago"];
        const rows = [...html.matchAll(/<li class="bk ([^"]+)">([\\s\\S]*?)<\\/li>/g)];
        assert.equal(rows.length, 4, html);
        for (let i = 0; i < rows.length; i++) {{
            const [_, cls, body] = rows[i];
            assert.equal(cls, states[i]);
            assert.match(body, /<span class="bktile [^"]+" aria-hidden="true"><svg class="ic"/, "icon cue " + i);
            assert.ok(body.includes('<span class="bkname"'), "name " + i);
            assert.ok(body.includes(">" + names[i] + "</span>"), "name text " + names[i]);
            assert.ok(body.includes('<span class="bkstate ' + states[i] + '">' + labels[i] + "</span>"), "state label " + labels[i]);
            assert.ok(body.includes('<span class="bkage">' + ages[i] + "</span>"), "age " + ages[i]);
        }}

        // All healthy: summary reads OK, never "0 problems".
        backups({{ backups: {{ max_hours: 26, snapshots: [], jobs: [{{ name: "backup", label: "Nightly backup", ok: true, last: now - 3600 }}] }} }});
        assert.ok(html.includes('<span class="fmeta">OK</span>'));

        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const m = css.match(new RegExp("\\\\" + sel + "\\\\s*\\\\{{([^}}]*)\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        const list = rule(".backuplist");
        assert.match(list, /display\\s*:\\s*grid/);
        assert.match(list, /repeat\\(auto-fill,\\s*minmax\\(/);
        assert.match(rule(".bk"), /min-width\\s*:\\s*0/);
        assert.doesNotMatch(css, /\\.backup-note/);
        const mobile = css.slice(css.indexOf("@media (max-width: 600px)"));
        assert.match(mobile, /\\.backuplist\\s*\\{{[^}}]*grid-template-columns\\s*:\\s*minmax\\(0,\\s*1fr\\)/);
    """)
