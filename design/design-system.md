# Design system

Tokens: `design-tokens.css` (source), `design-tokens.json` (generated). Light default; dark by OS preference or the Theme menu (persisted in localStorage, with try/catch). Contrast verified: `contrast-results.md` (0 failures across 34 pairs x 2 themes).

## Identity
- **Logo concept:** price tag outline in marigold, hole as a dot, two level bars (balance/equals) inside. Wordmark "FairMarket" in the serif head face.
- **Voice:** plain, neutral, no superlatives, no accusation.

## Colour (light / dark)
Paper #FBF7EF / #0F1A22; surface #FFFFFF / #17252F; ink #16232F / #F1EDE4; brand teal #0B5D56 / #5CCDBF; marigold tag #F0B429 (fill only, ink text).
Evidence states (never colour alone; always icon + words):
| State | Colour | Cue |
|---|---|---|
| Verified | green on tint | solid pill, check mark, date |
| Stale | amber on tint | warning sign + "N days ago" |
| Community-reported | violet on tint | **dashed** border + diamond, "not verified" |
| Synthetic | marigold pill | "Synthetic demonstration data" |
| Info / Danger | blue / red on tint | left-border callouts |

## Typography
Headings Georgia/Iowan/Palatino stack (system, no download). Body system-ui. Money and numbers in ui-monospace with tabular figures so columns align. Scale: 16px body, 1.05/1.3/1.75 rem headings (2.2rem h1 on desktop).

## Spacing, shape, targets
4-8-12-16-24-32-48 scale; radii 6/12/20; minimum tap target 44px; focus ring 3px solid #1D5A96 (light) / #8EC2F5 (dark) with 2px offset.

## Components
Button (primary, secondary, tag, danger, small), chip (pressed state), badge set, price card (total, badges, maths, switching callout, conditions), assumptions form (number fields with hint + inline error), stepper, details/accordion ("Show the maths"), callouts (info/warn/NOT), data table with horizontal scroll, dialog (native `<dialog>`), menu, toast + live region, skeleton, empty state, tab bar, sidebar.
Charts: SVG line chart, 4 series colours that differ by hue **and dash pattern**, change dots, direct legend, table alternative inside `details`. Bars for shares. Chart colours verified at 3:1 on surface.

## Icons
Inline 2px-stroke line icons (scale, list, chart, flag, book); no icon font, no images on core flows (low data).

## Motion
Skeleton shimmer only; disabled under `prefers-reduced-motion`.
