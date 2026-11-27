# Known limitations
- All data are synthetic; no real tariff has been entered or verified. No live integration exists.
- **Unverified item:** the OECD Kenya peer-review claim of a "90% USSD fee reduction" could not be verified (source blocked) and is deliberately not used anywhere.
- HHI bands not shown because no authority's thresholds were verified. Switching index weights are an editorial choice.
- Simplified price models; electricity is information only; insurance is a generic rate-table model with fictional insurers.
- Location-based prices, notifications and PDF generation are not built (printable HTML report only; browser "save as PDF").
- Editor tariff entry is validated JSON, not a guided form. Swahili/localisation absent. No screen-reader testing performed (automated keyboard and structure checks only).
- Single-process in-memory rate limiting; no email, password reset, or evidence retention job.
- Docker/compose/Postgres path and CI workflow not executed here. Not production ready; legal review (comparison wording, Consumer Protection Act, Competition Act, Data Protection Act registration) outstanding.
- Mobile checks are automated at 390 px width in headless Chromium only; no real-device testing.
