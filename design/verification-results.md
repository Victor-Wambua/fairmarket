# Verification results

Run: `node tools/clickthrough.mjs` (Playwright, cached Chromium, desktop 1280x800 and mobile 390x800) against the prototype served on port 4420.

**98/98 checks passed. Console errors: 0.**

| Check | Result |
|---|---|
| mobile: home shows synthetic banner | pass |
| mobile: usage validation error | pass |
| mobile: results sorted, lowest first | pass |
| mobile: lowest-total label, not "best" | pass |
| mobile: stale badge shown | pass |
| mobile: switching callout | pass |
| mobile: maths table visible | pass |
| mobile: assumption edit recalculates | pass |
| mobile: results invalid input error | pass |
| mobile: momo results | pass |
| mobile: bank results | pass |
| mobile: remit results | pass |
| mobile: power maths | pass |
| mobile: provider empty state | pass |
| mobile: provider filter | pass |
| mobile: provider history chart | pass |
| mobile: history table | pass |
| mobile: report validation | pass |
| mobile: report success | pass |
| mobile: community labelled | pass |
| mobile: HHI 4534 | pass |
| mobile: does-not-show panel | pass |
| mobile: disp has NOT panel | pass |
| mobile: sw has NOT panel | pass |
| mobile: entry has NOT panel | pass |
| mobile: comp has NOT panel | pass |
| mobile: correction validation | pass |
| mobile: staff route redirects to login | pass |
| mobile: login email error | pass |
| mobile: login wrong pw | pass |
| mobile: mfa bad | pass |
| mobile: editor lands on queue | pass |
| mobile: review requires decision | pass |
| mobile: reject needs reason | pass |
| mobile: decision persists in queue | pass |
| mobile: rejected filter shows item | pass |
| mobile: reverify validation | pass |
| mobile: reverified clears stale | pass |
| mobile: RBAC: editor denied research | pass |
| mobile: CSV download has provenance | pass |
| mobile: key name validation | pass |
| mobile: key secret shown once | pass |
| mobile: revoke key | pass |
| mobile: dark theme applies | pass |
| mobile: states page | pass |
| mobile: no h-scroll  | pass |
| mobile: no h-scroll compare/data/results | pass |
| mobile: no h-scroll provider/kamau | pass |
| mobile: no h-scroll indicator/disp | pass |
| desktop: home shows synthetic banner | pass |
| desktop: usage validation error | pass |
| desktop: results sorted, lowest first | pass |
| desktop: lowest-total label, not "best" | pass |
| desktop: stale badge shown | pass |
| desktop: switching callout | pass |
| desktop: maths table visible | pass |
| desktop: assumption edit recalculates | pass |
| desktop: results invalid input error | pass |
| desktop: momo results | pass |
| desktop: bank results | pass |
| desktop: remit results | pass |
| desktop: power maths | pass |
| desktop: provider empty state | pass |
| desktop: provider filter | pass |
| desktop: provider history chart | pass |
| desktop: history table | pass |
| desktop: report validation | pass |
| desktop: report success | pass |
| desktop: community labelled | pass |
| desktop: HHI 4534 | pass |
| desktop: does-not-show panel | pass |
| desktop: disp has NOT panel | pass |
| desktop: sw has NOT panel | pass |
| desktop: entry has NOT panel | pass |
| desktop: comp has NOT panel | pass |
| desktop: correction validation | pass |
| desktop: staff route redirects to login | pass |
| desktop: login email error | pass |
| desktop: login wrong pw | pass |
| desktop: mfa bad | pass |
| desktop: editor lands on queue | pass |
| desktop: review requires decision | pass |
| desktop: reject needs reason | pass |
| desktop: decision persists in queue | pass |
| desktop: rejected filter shows item | pass |
| desktop: reverify validation | pass |
| desktop: reverified clears stale | pass |
| desktop: RBAC: editor denied research | pass |
| desktop: CSV download has provenance | pass |
| desktop: key name validation | pass |
| desktop: key secret shown once | pass |
| desktop: revoke key | pass |
| desktop: dark theme applies | pass |
| desktop: states page | pass |
| desktop: no h-scroll  | pass |
| desktop: no h-scroll compare/data/results | pass |
| desktop: no h-scroll provider/kamau | pass |
| desktop: no h-scroll indicator/disp | pass |

Contrast: see contrast-results.md.
