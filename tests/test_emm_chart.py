"""Overview EMM section: renamed from Money and monthly chart with expenses and income (run in node)."""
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


def test_emm_heading_and_two_series_chart():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, plural, month, shortDate, eur}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("function money(");
        const end = src.indexOf("/* ---------- folded:", start);
        assert.ok(start >= 0 && end > start);
        const el = {{ hidden: false }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{ ui: {{ sources: ["money"] }}, loading: [] }};
        const has = (k) => S.ui.sources.includes(k);
        const svg = (name) => `<svg class="ic" data-icon="${{name}}"></svg>`;
        const body = `let currency = "$";
          const cashText = (n) => eur(n, currency);
          ${{src.slice(start, end)}}
          return {{money}};`;
        const {{money}} = new Function("S", "has", "$", "put", "svg", "esc", "plural", "month", "shortDate", "eur", body)(
            S, has, $, put, svg, esc, plural, month, shortDate, eur);

        // Renamed everywhere in the section: heading, loading and error states.
        S.loading = ["money"];
        money({{}});
        assert.match(html, /Reading EMM/);
        assert.doesNotMatch(html, /money/i);
        S.loading = [];
        money({{}});
        assert.match(html, /Could not read the EMM source/);
        assert.doesNotMatch(html, /money/i);
        assert.ok(!el.hidden);

        const data = {{
            money: {{
                currency: "€",
                source: "bank",
                invoices: {{ year: "2026", issued: 9, net_eur: 12400 }},
                cash_in: {{ as_of: "2026-12-29", months: [{{ month: "2026-11", eur: 2100 }}, {{ month: "2026-12", eur: 1400 }}] }},
                cash_out: {{ as_of: "2026-12-29", months: [{{ month: "2026-11", eur: 800 }}, {{ month: "2026-12", eur: 500 }}] }},
            }},
        }};
        money(data);
        assert.ok(html.includes("<h2>EMM</h2>"));
        assert.doesNotMatch(html, /money/i);
        assert.match(html, /class="mlegend"[^>]*aria-label="Chart legend"/);
        assert.ok(html.includes("Income"));
        assert.ok(html.includes("Expenses"));
        assert.match(html, /class="mkey in"/);
        assert.match(html, /class="mkey out"/);
        assert.match(html, /aria-label="EMM income and expenses per month"/);

        // Both series are drawn for each month, with explicit labels and titles.
        assert.equal((html.match(/data-series="in"/g) || []).length, 2);
        assert.equal((html.match(/data-series="out"/g) || []).length, 2);
        assert.equal((html.match(/class="mcol"/g) || []).length, 2);
        assert.match(html, /data-month="2026-11" aria-label="Nov: income 2,100 €, expenses 800 €"/);
        assert.match(html, /data-month="2026-12" aria-label="Dec: income 1,400 €, expenses 500 € so far"/);
        assert.match(html, /title="Nov income: 2,100 €"/);
        assert.match(html, /title="Nov expenses: 800 €"/);
        assert.match(html, /title="Dec income: 1,400 € so far"/);
        assert.match(html, /title="Dec expenses: 500 € so far"/);
        assert.match(html, /class="mbar out"/);
        assert.match(html, /class="mbar out now"/);

        // The two series are distinguishable by pattern, not only color.
        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const escaped = sel.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
            const m = css.match(new RegExp("(?:^|\\n)\\\\s*" + escaped + "\\\\s*\\\\{{([^}}]*)\\\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        assert.match(rule(".mbar.out"), /repeating-linear-gradient/);
        assert.match(rule(".mkey.out"), /repeating-linear-gradient/);
        assert.doesNotMatch(rule(".mbar.in.now"), /repeating-linear-gradient/);
        assert.match(rule(".mlegend"), /flex-wrap\\s*:\\s*wrap/);
    """)


def test_backward_compatible_income_only_and_many_months():
    node(f"""
        import assert from "node:assert/strict";
        import fs from "node:fs";
        import {{esc, plural, month, shortDate, eur}} from {FORMAT};
        const src = fs.readFileSync({OVERVIEW}, "utf8");
        const start = src.indexOf("function money(");
        const end = src.indexOf("/* ---------- folded:", start);
        const el = {{ hidden: false }};
        let html = "";
        const put = (_el, out) => {{ html = out; }};
        const $ = () => el;
        const S = {{ ui: {{ sources: ["money"] }}, loading: [] }};
        const has = (k) => S.ui.sources.includes(k);
        const svg = (name) => `<svg class="ic" data-icon="${{name}}"></svg>`;
        const body = `let currency = "$";
          const cashText = (n) => eur(n, currency);
          ${{src.slice(start, end)}}
          return {{money}};`;
        const {{money}} = new Function("S", "has", "$", "put", "svg", "esc", "plural", "month", "shortDate", "eur", body)(
            S, has, $, put, svg, esc, plural, month, shortDate, eur);

        // Without cash_out the income chart still renders alone.
        money({{ money: {{ currency: "$", cash_in: {{ as_of: "2026-12-10", months: [{{ month: "2026-12", eur: 1400 }}] }} }} }});
        assert.ok(html.includes("<h2>EMM</h2>"));
        assert.ok(html.includes("Income"));
        assert.ok(!html.includes("Expenses"));
        assert.equal((html.match(/data-series="in"/g) || []).length, 1);
        assert.equal((html.match(/data-series="out"/g) || []).length, 0);
        assert.match(html, /aria-label="EMM income per month"/);

        // Empty cash_out months is treated as absent too.
        money({{ money: {{ currency: "$", cash_in: {{ months: [{{ month: "2026-12", eur: 1400 }}] }}, cash_out: {{ months: [] }} }} }});
        assert.ok(!html.includes("Expenses"));
        assert.equal((html.match(/data-series="out"/g) || []).length, 0);

        // Many months and both series: every month gets both bars, in chronological order.
        const ins = [], outs = [];
        for (let i = 0; i < 18; i++) {{
            const d = new Date(Date.UTC(2025, 6 + i, 15));
            const ym = `${{d.getUTCFullYear()}}-${{String(d.getUTCMonth() + 1).padStart(2, "0")}}`;
            ins.push({{ month: ym, eur: 1000 + i * 10 }});
            outs.push({{ month: ym, eur: 500 + i * 5 }});
        }}
        money({{ money: {{ currency: "€", cash_in: {{ as_of: "2026-12-29", months: ins.reverse() }}, cash_out: {{ as_of: "2026-12-29", months: outs }} }} }});
        assert.equal((html.match(/class="mcol"/g) || []).length, 18);
        assert.equal((html.match(/data-series="in"/g) || []).length, 18);
        assert.equal((html.match(/data-series="out"/g) || []).length, 18);
        const months = [...html.matchAll(/data-month="([^"]+)"/g)].map((m) => m[1]);
        assert.deepEqual(months, [...months].sort());
        assert.equal(months[0], "2025-07");
        assert.equal(months.at(-1), "2026-12");

        // The stats card follows the sorted income months, not the input order.
        assert.match(html, /<span class="k">This month, so far<\\/span><b>1,170 €<\\/b><span class="s">Nov: 1,160 €<\\/span>/);

        // Many months scroll horizontally instead of squeezing bars; columns keep room for labels.
        const css = fs.readFileSync({CSS}, "utf8");
        const rule = (sel) => {{
            const escaped = sel.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
            const m = css.match(new RegExp("(?:^|\\n)\\\\s*" + escaped + "\\\\s*\\\\{{([^}}]*)\\\\}}"));
            assert.ok(m, "missing CSS rule " + sel);
            return m[1];
        }};
        assert.match(rule(".mchartwrap"), /overflow-x\\s*:\\s*auto/);
        const cols = rule(".mchart").match(/grid-auto-columns\\s*:\\s*minmax\\((\\d+)px,\\s*1fr\\)/);
        assert.ok(cols, "chart columns should keep a minimum width");
        assert.ok(Number(cols[1]) >= 72, "two bars with labels need room per month");
        assert.match(css, /@media \\(max-width: 600px\\)/);
    """)


def test_money_adapter_documents_optional_expenses_series():
    doc = (ENGINE / "docs" / "instance.md").read_text()
    row = next(line for line in doc.splitlines() if line.startswith("| `overview.money` |"))
    assert "cash_in" in row
    assert "cash_out" in row
    assert "expenses" in row
    assert "optional" in row
