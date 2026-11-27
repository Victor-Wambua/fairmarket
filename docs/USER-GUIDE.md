# User guide
**Consumer:** Compare -> pick a category -> enter usage -> read results. Change any assumption and totals update. "Show the maths" lists every line. Stale and community items are labelled. Pick your current provider to see savings, one-off cost and payback. **Report a price:** register, sign in, fill the form (PNG/JPEG evidence up to 3 MB, remove personal details). Track status under Account.
**Editor:** sign in with password + authenticator code. Queue: open a report, check evidence against the published tariff, choose a decision and write how you checked (published). Sources: re-verify by retyping the source URL you opened. Providers/tariffs: add with source URL + date; tariff parameters are JSON in minor units (examples on the page). Imports: check file, then commit. Corrections: accept with a note or decline.
**Researcher:** Research dashboard: filter, download comparison/history as CSV or JSON (provenance + inputs hash columns), generate a printable source-linked report; it says if data changed since.
**Developer:** `/developer` -> apply -> wait for approval -> create scoped key (shown once) -> see API.md.
**Admin:** `/admin`: roles, deactivate, reset MFA, approve API applications, stale threshold, audit log + chain check.
Demo accounts (only with `FM_SEED_DEMO=1`): `<role>@fairmarket.example.test`, password and TOTP secret in `app/seed.py` (local demo only).
