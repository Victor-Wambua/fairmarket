# Acceptance report (pilot build; NOT production ready; all data synthetic)
Evidence: 159 pytest tests (pass), 8 Playwright e2e (pass), ruff/mypy/bandit clean, pip-audit no known vulnerabilities, coverage 92.0% overall / 92.4% critical modules (`docs/COVERAGE.md`). Not executed: Docker build, Postgres, CI run (workflow written only).
## Product acceptance list
| Item | Status | Evidence |
|---|---|---|
| Provider records maintained | Met | Directory, editor create/verify, last-verification dates, stale flags (test_stale..., test_curated_entry...) |
| Prices source-linked | Met | Source required (URL+date) on entry/import; shown in UI/CSV/API |
| Equivalent products compared fairly | Partially met | Equivalence groups, 6 categories, assumptions shown; simplified models; synthetic data only |
| Calculations reproducible | Met | Hand-computed golden tests; inputs hash + method version; reproducibility tests; reports re-check hash |
| History retained | Met | Append-only observations (ORM + DB triggers), tariff versions, history queries/API/CSV |
| Outdated prices marked | Met | Configurable threshold; badges, warnings, API `stale`; boundary tests |
| User submissions distinguished from verified | Met | Separate table/labels; separation tests (hash unchanged, not in API) |
| Alternatives identifiable | Met | Ranked totals and switching payback (golden tests) |
| Indicator methodologies published | Met | /methodology, per-indicator maths + NOT panels + confidence; HHI bands deliberately omitted |
| Downloadable reports | Met | CSV/JSON with provenance; printable source-linked report (PDF via browser print) |
| A-H functionality | A,B,C,D,E,F,G,H Met; insurance/location prices partially (generic insurance model; location not built) |
## Universal list
| Item | Status | Evidence |
|---|---|---|
| Critical journeys work | Met | 4 e2e journeys incl. compare->edit assumptions, contribute->verify, researcher download, developer API |
| Data persists | Met | DB-backed; tests across requests/clients |
| Business logic tested | Met | golden/repro/stale/separation tests |
| Authn + authz | Met | MFA, lockout, authz matrix |
| Critical data protected | Partially met | Hashing, private evidence, EXIF strip; no field encryption at rest, no retention job |
| Error handling | Met | Validation errors, 4xx pages, API errors |
| Reports from actual data | Met | Research reports from DB (synthetic data) |
| APIs documented | Met | OpenAPI /docs, API.md |
| Tests executed | Met | counts above |
| No unresolved critical security issues | Met (scans) / not pen-tested | SECURITY.md lists gaps |
| Deployable to staging | Partially met | Dockerfile/compose/health/backup notes written, not built or run |
| Docs complete | Met | docs/ |
| Known limitations disclosed | Met | KNOWN-LIMITATIONS.md |
| Pilot plan exists | Met | PILOT.md |
| Business + impact metrics defined | Met (defined, none claimed) | PILOT.md |
Quality gates not fully met: screen-reader testing, real-device mobile, legal review, real data.
