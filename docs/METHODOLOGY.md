# Methodology (method version `fm-calc/1.0.0`)
All money is integer minor units. Percentages are basis points. Rounding: half up, once per line (`mul_div_round`). Same inputs give the same outputs and the same `inputs_hash` (sha256 of canonical JSON of: method version, usage, as-of date, stale threshold, each tariff id/version/params-hash/last-checked/one-off cost). Ties are broken by provider name.

## Totals (per month)
- **Data bundles:** for each bundle, n = ceil(GB / bundle GB); cost = n x price; choose the minimum (ties: fewer bundles). Plus excise = tax_bp x cost only if the source lists prices without tax.
- **Mobile money:** sends x fee(band containing typical send amount) + withdrawals x fee(band) + sessions x USSD fee, plus excise on that sum unless fees include tax. Amount above the top band uses the last band and says so.
- **Bank account:** monthly fee + own-ATM + other-ATM + transfers + SMS (if chosen). Interest, minimum balances and credit are excluded.
- **Remittance (per month, in sending currency):** times x fee + times x (margin_bp x amount). Recipient estimate = (amount - fee) x reference rate x (1 - margin). Rate is a user-editable reference, not a quote.
- **Electricity:** fixed + banded kWh rates. Information only.
- **Insurance:** published premium band covering the sum insured + levy bp, annual; monthly equivalent = annual / 12.
- **Horizon view:** monthly x months + one-off switching cost.
## Switching / recommendations
saving = current monthly - alternative monthly (alternatives only if saving > 0). one-off = alternative switching cost + current early-termination fee if "months left on contract" > 0. payback = ceil(one-off / saving) months (0 if no one-off). Alternatives sorted by payback, then saving. Totals ignore quality and coverage; the UI says so. Optional "exclude stale" filter.
## Staleness
age = as-of date - latest of (source retrieval, latest re-verification). Stale if age > threshold (default 60 days, admin-configurable 7-365).
## Indicators
- **HHI** = sum of squared shares in percentage points (= sum bp^2 / 10,000). If shares sum below 100%: listed-only value is a lower bound; remainder held by one firm gives the upper bound. No band labels (decision 3).
- **Price dispersion** = population standard deviation / mean of monthly totals at default usage (>=2 providers).
- **Switching-cost index (0-100, editorial)** = 40 x min(1, one-off / (3 x monthly)) + 30 x min(months,24)/24 + 15 (if transfer not free) + 15 (if visit required).
- **Complaints per 100k** = complaints x 100,000 / customers (same period and source needed).
- **Availability, entry barriers:** shown as published with source; not scored.
- **Confidence:** insufficient (<2 points), illustrative (any synthetic input), editorial index medium/low, else high (>=4 fresh points), medium (>=3, few stale), low.
## Limits
Simplified models (no promotions, time-of-use, bundles mixing sizes); equivalence groups are editor-defined; indicators need published data and a defined market; none is evidence of wrongdoing.
