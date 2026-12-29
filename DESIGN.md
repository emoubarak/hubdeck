---
name: hubdeck Overview and Harness
mode: operate
colors:
  bg-rail: { light: "#f4f4f5", dark: "#050505" }
  bg-canvas: { light: "#ffffff", dark: "#09090b" }
  bg-surface: { light: "#f8f8fa", dark: "#121215" }
  bg-recessed: { light: "#f2f2f4", dark: "#0e0e11" }
  bg-control: { light: "rgba(9,9,11,0.06)", dark: "#1b1b1f" }
  border-hairline: { light: "rgba(9,9,11,0.08)", dark: "rgba(255,255,255,0.08)" }
  border-strong: { light: "rgba(9,9,11,0.15)", dark: "rgba(255,255,255,0.15)" }
  text-primary: { light: "#09090b", dark: "#fafafa" }
  text-secondary: { light: "#52525b", dark: "#a1a1aa" }
  text-faint: { light: "#63636e", dark: "#82828c" }
  action-primary: { light: "#09090b", dark: "#fafafa" }
  action-primary-ink: { light: "#fafafa", dark: "#09090b" }
  ok: { light: "#15803d", dark: "#22c55e" }
  warn: { light: "#b45309", dark: "#f59e0b" }
  danger: { light: "#dc2626", dark: "#ef4444" }
typography:
  body: "'Geist', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif"
  mono: "'Geist Mono', ui-monospace, 'SF Mono', Menlo, monospace"
  weights: [400, 500, 600]
  scale: "title 24/600, section 13.5/600, body 14/400, row title 14/500, mono meta 12/400-500"
spacing: [4, 8, 10, 12, 16, 20, 24, 28, 32]
radii:
  control: "8px"
  surface: "12px"
  modal: "14px"
  chip: "6px"
icons: "inline Lucide-style SVG, 1.6px stroke, 16/18px, currentColor (monochrome rail)"
---

# Design System: hubdeck Overview and Harness

## North Star
A calm status sheet: neutral surfaces, flat rows separated by hairlines, one status line that tells the truth, and color only
where a real state lives. The signature moments are the drawn main machine and real place icons.

## Chrome vs Moments
- **Chrome (95 %)**: one neutral ramp per theme (light canvas `#f5f5f6`, surface `#ffffff`; dark canvas `#141414`, surface `#1a1a1a`),
  borders 6.5-13 % opacity, no shadow on dark, flat rows inside one surface, neutral action controls. No gradient sky, no halo.
- **Signature**: main machine hardware illustration with neutral cells and threshold colors, place icons from the instance
  (SVG name or `icons/<id>.png`), one working dot that pulses only while a live session runs, calendar category dots from event color.

## Token Intent (when to use / never)
- `action-primary` / `.btn`: neutral control for Retry, dialog links and setup link; never an accent-filled primary in this read-only page.
- `accent`: links, focus ring, today marker, active nav in the hub. Never a wash on cards or rows.
- `ok` / `warn` / `danger`: real state only (running, healthy meter under threshold, failed, overdue, unwatched is neutral dashed).
  Usage meters stay neutral under 75 %, turn `warn` above 75 % and `danger` above 90 %.
- `EMM chart`: neutral bars, income solid and expenses hatched, current month the darker neutral step; revenue is not an "ok" state.
- `mono`: session ids, commands, routine names and code only; never on labels.

## Controls & Components
- Panels: one surface, 1 px hairline, radius 14; rows are full-width buttons or links inside the panel, min-height 48-56 px, no nested cards.
- Buttons: neutral control 32 px (44 touch), radius 8. Dialog close is a 44 px icon button with an SVG X.
- Folds: native `<details>` with a chevron and neutral count/meta; accordion state survives polls.
- Icons: one inline SVG set, stroke 1.6, sizes 14/16/22; place icon accepts a built-in name, else falls back to `icons/<id>.png` or a letter tile. OpenRouter key rows reuse the matching place icon (id or name) or a generic box icon.
- No `<select>`, no file input, no dates on this page.

## States
- Loading: skeleton lines in neutral blocks; status says Checking. Error: status line with warning icon, plain reason and Retry button;
  previous data stays visible when it was already loaded. Stale (> 7 min): says the state is out of date instead of All calm.
- Empty: calm copy, Day 1 explains config.toml and links the setup guide. Long text wraps (titles, tickets, summaries, labels).

## References Measured (2026-12-28)
- `openbot-hub/openbot` `packages/brand/src/tokens.css`: canvas `#141414` / `#1a1a1a`, action `#f0f0f0` ink `#141414`, borders
  `rgba(255,255,255,.035)` / `.045`, text `#ffffff` / `#dcdcdc` / `#979797`, zero shadow.
- `shadcn-ui/ui` `apps/v4/app/globals.css`: token-only palette, `--muted-foreground` for metadata, single `--primary` pair.
- agentdesk `DESIGN.md` (same pass, 2026-12-28): shared neutral ramp, muted/faint calibrated to 4.5:1 in both themes.

## Non-negotiable Don'ts
- Zero raw color or font-family outside the token blocks (`:root`, `[data-theme]`, dark media block).
- Zero Unicode glyph or emoji as a UI icon; zero native `<select>` or visible file input.
- Zero uppercase + tracked eyebrows, zero weight 800/900, zero em-dash in UI copy, no "A · B · C" chains as design.
- Zero card-in-card, zero colored left stripe, zero gradient sky, zero looping animation on static elements.
- Muted and faint text stay at least 4.5:1 on canvas and surface in both themes; nothing below 12 px.

## Harness page
- Same neutral ramp, isolated in `harness/harness.css` so the Overview and hub pages keep their own tokens.
- `sidebar` neutral selected nav row (`--sel`), no accent fill; category color lives on the small icon tile only (symbol), never as a header wash; cards are flat surfaces with hairlines and zero shadows.
- Counts are quiet metadata; usage counts on rows are muted, no accent pill; settings and status use quiet tokens (`ok`/`okb`, `warn`/`warnb`, `idle`/`idleb`).
- Icons are one inline SVG set with 1.6 px stroke; text stays EN/FR, all labels sentence case, no middle-dot chains or em-dashes; touch targets are 44 px and category cards fold on phones with a real button role and keyboard toggle.
- Verified: harness.css tokens calculate to ≥ 4.5:1 for muted text on canvas/sidebar/card in both themes, zero raw colour outside tokens, zero icon glyphs, zero text below 12 px.

## Harness accents (2026-12-29)
- Category icons keep their `--c-*` colour on a soft tinted tile (14% mix on `--zone`); counts stay quiet metadata and surfaces stay neutral without shadows.
