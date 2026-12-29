// node --test tests/*.mjs
import {test} from "node:test";
import assert from "node:assert/strict";
import {esc, plural, ago, left, since, at, month, shortDate, eur, gb, pct, tone} from "../overview/format.js";

test("formatters: plural and escaping", () => {
  assert.equal(plural(0, "draft"), "0 drafts");
  assert.equal(plural(1, "draft"), "1 draft");
  assert.equal(plural(2, "draft"), "2 drafts");
  assert.equal(plural(3, "mission", "missions"), "3 missions");
  assert.equal(esc('a & <b href="x">'), "a &amp; &lt;b href=&quot;x&quot;&gt;");
  assert.equal(esc(null), "");
});

test("formatters: tone thresholds leave healthy neutral", () => {
  assert.equal(tone(0), "");
  assert.equal(tone(75), "");
  assert.equal(tone(75.1), "warn");
  assert.equal(tone(90), "warn");
  assert.equal(tone(90.1), "bad");
});

test("formatters: durations, dates and money", () => {
  assert.equal(ago(12), "12s");
  assert.equal(ago(90), "2 min");
  assert.equal(ago(7200), "2 h");
  assert.equal(ago(259200), "3 days");
  assert.equal(left(0), "0s");
  assert.equal(left(59), "59s");
  assert.equal(left(60), "1 min");
  assert.equal(left(3590), "1 h");
  assert.equal(left(4620), "1 h 17 min");
  assert.equal(since(0), "never");
  assert.equal(month("2026-12"), "Dec");
  assert.equal(month("2026-12", "long"), "December");
  assert.equal(shortDate("2026-12-28T12:00:00"), "28 Dec");
  assert.equal(eur(1800, "€"), "1,800 €");
  assert.equal(eur(1400, "$"), "1,400 $");
  assert.equal(typeof at(1798479122), "string");
  assert.equal(gb(8 * 2 ** 30), "8.0");
  assert.equal(gb(20 * 2 ** 30), "20");
  assert.equal(pct(1, 4), 25);
});
