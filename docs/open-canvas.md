# Open-canvas chrome review

Review of the persistent chrome against the open-canvas checklist: drop horizontal divider bars around headers,
toolbars and bottom bars where spacing or a soft canvas change already separates them; keep status lines inline and
lightweight.

## Per-view checklist

| View / file | Decision | What changed | Composer and working indicator |
| --- | --- | --- | --- |
| `index.html` | not applicable | Shell markup only. The rail, tools and tabs chrome lives in `hub.css`; no divider markup or inline styles here. | not applicable: no textarea or live working state on the hub shell. |
| `hub.css` | apply | Removed `border-top` from `.tools` and the phone `.rail`; removed `border-bottom` from `.tabs`. Spacing and the rail/canvas surface change keep the groups readable. | not applicable: the hub has no text composer or boxed working banner. |
| `ui.css` | partial (not applicable for unused components) | Shared base tokens and controls used by the hub and Harness pages. The uninstantiated `.health` and modal-header rules were left untouched because no hubdeck view renders them; `.follow` is not mounted either. | not applicable in hubdeck views: no `textarea`, `.follow` composer or `.health` block is instantiated. The shared `.follow` composer was not intended as part of this change. |
| `harness/` | apply | Removed horizontal dividers from `.foot`, `.cat`, `.cat header` and the phone `.scopes`; replaced the boxed `.warn` banner with a borderless inline warning with a `--warn` dot. | not applicable: Harness has no text composer or live working indicator; the only status is the quiet sidebar `read` line. |
| `overview/` | apply | Removed horizontal dividers from `.status`, `.panel.list > h2`, `.fold[open] > summary` and `.mstats`; phone `.status` no longer uses boxed-card padding. | not applicable: no text composer; the existing `.live-dot` is already a small dot beside the row text, not a card. |

The acceptance item for a compact/floating text composer (ghost picker, single-row desktop) and a lightweight
working indicator does not apply to these hubdeck views: there is no textarea or `.follow` composer instantiated by
`index.html`, `harness/` or `overview/`, and the Overview live rows use the existing inline `.live-dot` only.

## Screenshots and contrast check

Screenshots are 1440 px and 390 px wide, light and dark, from the demo instance with the new chrome:

| View | Light | Dark |
| --- | --- | --- |
| Hub rail and tabs, 1440 | `open-canvas/hub-1440-light.png` | `open-canvas/hub-1440-dark.png` |
| Hub rail and tabs, 390 | `open-canvas/hub-390-light.png` | `open-canvas/hub-390-dark.png` |
| Harness sidebar and warning, 1440 | `open-canvas/harness-1440-light.png` | `open-canvas/harness-1440-dark.png` |
| Harness sidebar and warning, 390 | `open-canvas/harness-390-light.png` | `open-canvas/harness-390-dark.png` |
| Overview status and sections, 1440 | `open-canvas/overview-1440-light.png` | `open-canvas/overview-1440-dark.png` |
| Overview status and sections, 390 | `open-canvas/overview-390-light.png` | `open-canvas/overview-390-dark.png` |

Checked borderless contrast against the canvas from the token values:

- Rail/sidebar surface against canvas stays a quiet step (1.06:1 light, 1.02:1 dark), without a divider line. Text on
  that surface keeps contrast: muted 7.09:1 light / 7.95:1 dark, primary 18.25:1 light / 19.53:1 dark.
- Harness warning text and `--warn` dot on canvas: 7.10:1 light / 9.26:1 dark for the dot, primary text 19.39:1
  light / 19.06:1 dark.
- Overview status and section text on canvas: muted 7.53:1 light / 7.76:1 dark, faint 5.78:1 light / 5.23:1 dark,
  live dot 4.89:1 light / 8.73:1 dark.

`docs/overview.png` was regenerated with the updated Overview chrome. Touch rules under `@media (pointer: coarse)`
(44 px targets, 16 px inputs) remain unchanged, as do reduced-motion rules.
