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
- Mobile data tables scroll horizontally inside their wrapper; left as is.
- The e2e login helper still uses wall-clock TOTP offsets (+1 step), which is inherently boundary-tolerant but not frozen.
- Staff screens (queue, sources, admin) and the API were not reviewed in depth.
- `design/prototype/` not changed; its results screen still shows the collapsed breakdown (drift).

Before/after images: `docs/screenshots/ux-review/`.
