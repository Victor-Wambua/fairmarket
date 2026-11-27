# Prototype

Self-contained vanilla HTML/CSS/JS in `prototype/` (no CDN, no network calls). Everything is simulated and labelled "Simulated — design prototype" with "Synthetic demonstration data".

## Open it
```
cd fairmarket
node tools/serve.mjs design 4420     # then open http://localhost:4420/prototype/
```
or open `design/prototype/index.html` directly in a browser.

## Try
- Consumer: Compare, Mobile data, enter 12 GB, current provider Kamau Mobile, see results, edit assumptions, Show the maths.
- Report a price (validation, evidence rules).
- Staff sign in (`#/login`): `editor@fairmarket.example.test`, `research@...`, `dev@...`, `admin@...`; password `correct-horse`; code `123456` (prototype values only).
- Editor: review a report, reject with reason, re-verify a stale source. Researcher: download CSV. Developer: create and revoke a key.

## Files
`index.html`, `styles.css`, `tokens.css` (copy of design tokens), `data.js` (synthetic fixtures + calculators), `app.js` (router, views, validation).

## Verification
`tools/clickthrough.mjs`: 98 checks (49 per viewport) in headless Chromium at 390 and 1280 wide: flow, validation, calculation changes, RBAC denial, downloads, dialogs, theme, no horizontal scroll; 0 console errors. Results: `verification-results.md`. Screenshots: `hifi/img` (80 renders) and `screenshots/`.
