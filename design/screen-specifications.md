# Screen specifications

Each spec: purpose, content, interactions, states, validation. Route is the prototype hash. All screens carry the "Simulated" banner in the prototype.

| Route | Screen | Key content | Interactions and rules |
|---|---|---|---|
| `#/` | Home | Hero, 4 category cards, trust explainer, report + indicators cards | CTA to compare |
| `#/compare` | Choose | 5 chips (electricity info only) | Stepper 1/3 |
| `#/compare/{k}` | Usage | Inputs per category; optional current provider | Number validation with min/max message; submit blocked while invalid |
| `#/compare/{k}/results` | Results | Assumptions panel (editable, incl. tax %), stale warning, ranked cards, community section | Live recalculation; `aria-live`; first card "Lowest total under these assumptions"; maths table; switching callout with payback; sources |
| `#/compare/power` | Electricity | kWh input, banded maths | Information only; no switching |
| `#/providers` | Directory | Search + category, cards with badges | Empty state with clear filters; result count announced |
| `#/provider/{id}` | Provider | About, history chart + table, sources (url, retrieved, method, class), switching, community, report CTA | Correction link; 404 state |
| `#/report` | Report form | Provider, description (min 10), price, date (not future), place, evidence (png/jpg/pdf <= 3 MB), consent, honeypot | Inline errors, focus first error; success card with ref FM-R-n and pending status |
| `#/community` | Community list | Dashed cards, status badge, reason if rejected | Always labelled |
| `#/indicators`, `#/indicator/{k}` | Indicators | Value, data table with freshness, maths, method, NOT panel | HHI computed live from shares; CV from calculator |
| `#/methodology` | How it works | Sources, labels, calculation, fairness, data | Static |
| `#/correction` | Correction | Provider, what is wrong + source | Validation; success toast |
| `#/login` | Staff sign in | Email, password, TOTP step | Email format, password length, mismatch error, bad-code error |
| `#/s/queue` | Verification queue | KPIs, search, status filter, table, review dialog | Decision required; reason required unless confirm; persists; audit log |
| `#/s/sources` | Source registry | Per-provider source, method, retrieved, stale, re-verify dialog, adapters (not connected) | URL validated; clears stale |
| `#/s/research` | Research | Category filter, CSV downloads (provenance columns), history chart, reports | Real file downloads from synthetic data |
| `#/s/api` | API keys | Approval notice, keys table, create/revoke dialogs, sample request/response | Name 3+ chars; secret shown once; revoke confirm |
| `#/s/admin` | Users and audit | Users, roles, MFA state, session audit | Admin only |
| `#/states` | States | Loading, empty, error, success, stale, community | Reference |

Calculation rules (prototype, reproducible): data = cheapest single bundle type covering usage, repeated as needed, plus excise if the source price excludes it; mobile money = sends x band fee + withdrawals x band fee + USSD sessions x fee, plus excise on fees; bank = monthly + ATM + transfer + SMS; remittance = n x (fee + margin x amount), recipient amount at a synthetic reference rate. Money is integer minor units. All parameters are synthetic.
