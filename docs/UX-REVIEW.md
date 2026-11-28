# UX review

## Method
Ran the app locally with the synthetic seed data (as-of 2026-11-27). Captured every public screen plus the researcher dashboard and a generated report at 1280x800 and 375x812, light and dark, with headless Chromium via Playwright (72 screenshots before, 72 after). Reviewed against the design system, accessibility, copy clarity, stale/synthetic labelling and print output. Focus: the 3-step compare wizard, report readability and print, indicator wording, data labelling.

## Findings
| Sev | Screen | Problem | Fix | Status |
|---|---|---|---|---|
| High | Printed pages | The synthetic-data banner was hidden in print, so a printed or PDF report lost its honesty notice | Banner now prints (bordered, black on white); external link URLs print after link text | Fixed |
| High | Compare results | Total-cost breakdown was collapsed behind "Show the maths" | Breakdown table (base, fees, tax, total, one-off, horizon total) always visible; formulas stay in "Show the formulas" | Fixed |
| High | Compare results | Stale price could be the "lowest total" with only a small badge | Warning inside the card: age in days, limit, "check before relying" | Fixed |
| Medium | Compare step 2 | Grey placeholders looked like defaults but nothing said what an empty box does | Hint: empty box uses the grey example value; results page shows what was used | Fixed |
| Medium | Indicators (HHI) | Share bars rendered as black blobs (missing fill rule outside chart wrapper) | Fill rule applies to the bars | Fixed |
| Medium | Indicators (HHI) | No plain-language reading of the number | Added a one-line description that avoids judgement | Fixed |
| Medium | Research report | Raw keys (`data_bundle`, `tax_bp=1500`), microsecond timestamp, bare "yes" for stale, no synthetic/stale note in body | Category name, labelled assumptions in display units, minute timestamp, stale column explained, data-status notice | Fixed |
| Low | Header nav (signed in) | Nav items wrapped onto two lines | No-wrap on nav links | Fixed |
| Low | Stepper | Progress bars had no accessible text | role=img with step label | Fixed |

## Competition indicators
Existing wording already avoids allegations ("What this does NOT show", no concentration bands). Kept unchanged.

## Test fix
`test_totp_replay_rejected` failed intermittently: the test computed a code for the previous 30 s step, and when the wall clock crossed a step boundary before verification the code fell outside the accepted window. The unit-test server clock is now frozen mid-step, so TOTP tests no longer depend on wall time.

## Not reviewed or not fixed
- Screen readers and real devices (not available here).
- Mobile data tables scroll horizontally inside their wrapper; left as is. (Fixed in round 2.)
- The e2e login helper still uses wall-clock TOTP offsets. (Fixed in round 2.)
- Staff screens (queue, sources, admin) and the API were not reviewed in depth. (Reviewed in round 2.)
- `design/prototype/` not changed; its results screen still shows the collapsed breakdown (drift). (Synced in round 2.)

Before/after images: `docs/screenshots/ux-review/`.

## Round 2

### Method
Added `e2e/test_a11y.py` (axe-core 4.x as a dev-only dependency under `tools/`, installed with `npm ci --prefix tools`; no runtime dependency). It scans every reachable screen for anonymous, consumer, editor, researcher, developer and admin users at 375px and 1280px, light and dark, and fails on serious or critical violations. Also: keyboard-only walkthroughs, print emulation, a performance budget and a mobile table/header check. The e2e server now runs with a test-controlled TOTP clock (`e2e/_server.py`), so MFA logins no longer depend on wall time.

### Accessibility (axe-core)
| | Serious/critical findings (screen x viewport x theme x role) |
|---|---|
| Before | 43 (0 critical). Rules: color-contrast (synthetic badge in dark mode, API docs), label-content-name-mismatch (home category cards), aria-prohibited-attr (step 1 progress bar), html-has-lang and nested-interactive (API docs), scrollable-region-focusable (tables, code blocks) |
| After | 0 |

The "before" count was taken on the round-1 build over the screens then in the sweep; staff detail screens (queue item, source re-verify, saved report) were added to the sweep afterwards and were clean on first scan.

### Findings and fixes
| Sev | Screen | Problem | Fix | Status |
|---|---|---|---|---|
| High | Staff screens on phones | The staff sidebar was hidden below 760px, so editors, researchers and admins had no way to move between staff tools; the page said "Use the menu" | Sidebar shows as a wrapped row of 44px links above the page | Fixed |
| High | Header, signed in, phones | Theme, Staff, Account and Sign out ran off the screen; Sign out was unreachable | Header wraps onto a second row | Fixed |
| High | /docs | The default Swagger page loads scripts from a CDN that the site's content security policy blocks, so the page was blank; it was also not keyboard-usable | Replaced by a server-rendered API reference built from the OpenAPI schema (endpoints, parameters, auth note, pilot notice); no third-party scripts. /openapi.json is unchanged | Fixed |
| Medium | All data tables on phones | Horizontal scrolling | Tables become stacked label/value cards under 760px (labels come from the column headers; semantics on wider screens unchanged); the empty state spans the card | Fixed |
| Medium | Any table or code block that still scrolls | Not reachable by keyboard | Scrollers get tabindex, region role and a name | Fixed |
| Medium | Synthetic badge, dark mode | Light text on yellow failed contrast | Dark text on the yellow badge in both themes | Fixed |
| Medium | Printed pages | Collapsed sections (price observations) were missing on paper; wide tables were clipped; hero printed as a coloured block | Collapsed sections open for printing and close afterwards; scroll wrappers expand; hero prints plain; header rows repeat | Fixed |
| Low | Home category cards | aria-label differed from visible text | Removed the override | Fixed |
| Low | Compare step 1 | Progress bar had an unsupported aria-label | role=img like steps 2 and 3 | Fixed |

### Keyboard-only walkthroughs (e2e, Tab / Shift+Tab / Enter / Space only)
Skip link becomes visible, activates and moves the next Tab into main content; theme toggle works with Enter and Space; compare journey (choose, fill, results, edit an assumption with live recalculation, focus kept) with every focused element required to show a visible indicator, and Tab/Shift+Tab reaching the footer and back (no trap); sign-in error and report form; staff source list to re-verify form. There are no modals or sheets in this product, so no focus-trap case exists.

### Print
Emulated print on a report, comparison results, provider, both indicators, methodology, data sources and API reference: no horizontal overflow, navigation hidden, synthetic-data banner printed, scroll clipping removed, white background. Asserted in e2e.

### Contrast
`tools/contrast.mjs` (token pairs, light and dark): 0 failures; app tokens match the design tokens. axe's rendered-colour check reports 0 contrast violations on every swept screen.

### Performance (Playwright, first load, localhost)
Heaviest pages: /docs 29.6 KB, / 26.6 KB, /providers/pwani 10.7 KB; 6 requests each; layout shift 0 on all eight measured pages at both widths. Budget asserted in e2e (<= 8 requests, <= 150 KB, CLS < 0.02). Nothing needed fixing. Uncompressed localhost transfer; real-network figures are not measured.

### Prototype
`design/prototype/` now shows the cost breakdown open with a stale-price warning inside the card, stacked table cards on phones, a wrapping header and print-safe tables. Still labelled "Simulated - design prototype".

### Still open
- Screen-reader testing (VoiceOver, NVDA) and real low-end device or real-network throttled testing were not possible here.
- Stacked-card tables rely on CSS display changes; some screen readers drop table semantics for such tables. Needs a real screen-reader pass.
- No Swahili or other-language strings exist in this product, so no language review applies.
