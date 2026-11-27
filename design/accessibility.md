# Accessibility (target WCAG 2.2 AA; not a compliance claim)

Measures in the prototype: skip link; landmarks (header, nav with labels, main, footer); one h1 per route; labels bound to inputs; hints via `aria-describedby`; inline errors with `role=alert` and focus moved to the first invalid field; native `<dialog>` (focus trap and Esc); menu closes on Esc and returns focus; `aria-live` regions for result updates and toasts; `aria-current` on nav; `aria-pressed` on chips; charts have `role=img`, labels and a table alternative; status never colour-only (icons + words; dashed vs solid borders; dash patterns on lines); 44px targets; visible 3px focus ring; reduced-motion respected; text scales (rem).

## Contrast (computed)
`tools/contrast.mjs` computes WCAG relative-luminance ratios for 34 pairs in each theme. **0 failures**; full table in `contrast-results.md`. Examples: ink on paper light 14+:1; verified pill, stale pill, community pill, danger and info tints all >= 4.5:1; focus ring and chart colours >= 3:1 on surfaces.

## Not yet done
Real screen-reader testing (VoiceOver/NVDA) has not been performed; automated axe-style audit not run; Swahili text and RTL not designed; zoom to 400% only checked by layout reasoning (no h-scroll at 390px).
