# Information architecture

## Sitemap
```
Public
  Home
  Compare
    Choose category -> Usage (per category) -> Results (+ assumptions, maths, switching)
    Electricity (information only)
  Providers (directory) -> Provider (about, history, sources, switching, community)
  Indicators -> HHI | Price dispersion | Switching-cost index | Entry barriers | Complaints
  Report a price (form) -> Community reports
  How it works (methodology) | Request a correction
  Staff sign in (password + TOTP)
Staff (role gated)
  Editor:      Verification queue | Source registry
  Researcher:  Research dashboard | Indicators
  Developer:   API keys
  Admin:       all of the above + Users and audit
Utility: Design states (prototype only), Theme menu
```
Diagram: `ia-sitemap.svg`.

## Navigation per role
| Role | Mobile | Desktop |
|---|---|---|
| Anonymous consumer | Bottom tabs: Compare, Providers, Indicators, Report; header: Theme, Staff sign in; footer: methodology, corrections | Top nav of 5 links |
| Editor | Chip row under header | Left sidebar: Verification queue, Source registry |
| Researcher | Chip row | Sidebar: Research dashboard, Indicators |
| Developer | Chip row | Sidebar: API keys |
| Admin | Chip row | Sidebar with all staff pages |

## Permissions (design intent)
Public read of verified data and community reports. Staff pages need login + TOTP. Editors cannot see API keys; developers cannot see the queue; researchers cannot verify. The prototype enforces this with a "No access" page.

## Content model (for Phase B)
Provider, Product, Tariff (with `source_id`, `effective_from`, `retrieved_at`, `data_class`), Source, Report (user-submitted), Verification decision, Indicator definition + computed value, Dataset export, API key, Audit event. Every tariff row carries data classification: verified live | verified historical | user-submitted | officially published | synthetic test data | mock integration.
