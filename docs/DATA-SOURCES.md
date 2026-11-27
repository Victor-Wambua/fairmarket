# Data sources
| Class | Where | Status |
|---|---|---|
| Synthetic test data | Seed (`app/seed.py`): 14 fictional providers, fictional tariffs, shares, complaints | Everything shipped. Labelled "Synthetic demonstration data" in UI/API. Not real prices. |
| Verified live | Editor entry | Mechanism only; none entered. |
| Officially published | CSV importers (`price_csv`, `market_share_csv`, `remittance_corridor_csv`) | Adapters built; **not connected**; layouts are FairMarket-defined and unvalidated against any publisher's file. |
| User-submitted | Community reports | Mechanism built; only test/demo reports. |
Research findings (Phase A, 2026-11-27): Safaricom robots/tariff pages returned 403 to automated fetch; Airtel unknown; CA Kenya statistics PDFs exist (reuse licence not found); CBK robots permit, tool pages unverified; EPRA content "all rights reserved"; World Bank Remittance Prices Worldwide reported CC BY 4.0 by search results (not confirmed on the catalog page). Nothing is scraped. Legitimate first real-data candidate: remittance corridor data via the World Bank download after licence confirmation, or operator data-sharing agreements.
Every Source row stores URL, retrieval date, method, licence note, data class; every API/CSV row exposes them.
