# Design review against requirements

Reviewed against `specs/07-fairmarket.md` and STUDIO.md Phase A.

| Requirement | Design coverage | Status |
|---|---|---|
| A Provider directory (services, coverage, website, sources, last verification) | Directory + provider page | Covered |
| B Equivalent-product comparison: base, extra fees, taxes, contract, eligibility, limits, switching, source+date | Calculators with line items; conditions and source panel | Covered for 4 categories (synthetic). Contract duration modelled only as text |
| C Price history | Provider chart + table; researcher compare chart; history CSV | Covered (single headline metric per provider) |
| D Consumer contributions, labelled, verification | Report form, community list, editor queue, audit | Covered |
| E Indicators with methodology, no allegations | 5 indicator pages with method and NOT panel; neutral language | Covered; entry barriers and complaints are illustrative |
| F Recommendations with assumptions | Sorted totals, editable assumptions, switching callout, no "best" | Covered |
| G Research dashboard, downloads, source-linked reports | CSV with provenance, reports list | Covered; report generation (PDF) not designed |
| H API for approved developers | Key portal, rate limits, sample | Covered; OpenAPI document and approval workflow screens not designed |
| Outdated prices marked | 60-day stale badge, warning, registry | Covered |
| Mobile-first, low data | Tab bar, 3-step flow, no images | Covered |
| Location-based prices (design direction) | Not designed (coverage text only) | **Gap** |
| Evidence-backed reporting | Evidence upload rules + queue review | Covered (upload is simulated) |

## Honest gaps and risks
1. **OECD chapter and the 90% USSD figure unverified**: the page could not be fetched. Do not publish the figure until read.
2. Real operator tariffs are not accessible automatically (Safaricom blocks automated fetch; terms unread). Manual curation will be labour-heavy: keep category scope small; stale monitoring is the key operational metric.
3. Legal review needed on comparison wording, provider right of reply, and Data Protection Act registration; Consumer Protection Act 2012 and Competition Act 2010 not researched.
4. Methodology references (HHI bands, dispersion, switching) recalled, not fetched; verify before citing.
5. Accessibility: no screen-reader session yet; Swahili copy and localisation not designed.
6. Calculators use simplified models (single bundle type, no promotions, no time-of-use); electricity compares bands, not providers. Real tariffs may need richer models.
7. Location-based prices, notifications and PDF reports are sketched only (wireframes), not in the prototype.
8. Hi-fi images are renders of the prototype, not separate comps.

## Open questions (non-blocking unless noted)
- Which first category to launch with real data? (Remittance via an official dataset is the most legitimately accessible.)
- Will the founder approach operators for data-sharing agreements?
- Who is the legal reviewer for Phase B go-live?
