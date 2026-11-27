# FairMarket — Product brief and research confirmation

Founder: Victor Wambua, Nairobi. Product 7 of 10. Phase A (design only). All demo data is **synthetic**: fictional providers (Kamau Mobile, PesaPoa, Msingi Bank, SendKwa, etc.) with invented tariffs. No real company's price is shown.

## 1. Problem and users
Consumers and small businesses in Kenya find it hard to see what a service really costs per month once fees, tax and usage are added, and how recently a price was checked. Researchers and regulators want sourced, reproducible comparison data.

| User | Need | Primary surface |
|---|---|---|
| Consumer (mobile, low data) | "What would I pay each month, and is it up to date?" | Compare flow, provider pages |
| Contributor | Report a price I was charged, with evidence | Report form |
| Editor | Verify reports, keep sources fresh | Verification queue, source registry |
| Researcher | Sourced downloads, history, indicators | Research dashboard |
| Developer | Verified data via API | API key portal |
| Admin | Users, roles, audit | Admin |

Initial industries: mobile data, mobile-money fees, bank charges, remittance (UK to Kenya corridor in the demo), electricity (information only: one regulated supplier). Insurance deferred until publicly comparable products are confirmed.

## 2. Research confirmation (what was actually read)

### 2.1 OECD Kenya peer review, USSD case, "90% reduction"
- The URL in the founder spec (`oecd.org/.../kenya_b64599e7/full-report/market-studies_34667c5e.html`) **could not be fetched**: HTTP 403 from the fetch tool, and a Cloudflare "Just a moment" challenge from curl. A second URL form (`.../kenya_8725ce19-en/full-report/market-studies_34667c5e`) also returned 403. **The OECD chapter text was therefore not read.**
- Search results confirm the review exists (OECD Peer Reviews of Competition Law and Policy: Kenya; discussed at the Global Forum on Competition on 2 December 2025; recommendations approved by written procedure on 16 February 2026). One listing shows a September 2026 date versus the March 2026 URL path: publication date unclear.
- Independent sources about the underlying case (read via search summaries and one fetched page):
  - CCRED blog (fetched, dated 12 April 2017): the Competition Authority of Kenya (CAK) required mobile money providers to disclose all USSD fees before a transaction; USSD sessions cost Sh2–5, occasionally up to Sh10; Safaricom was "expected" to cut to Sh1 per session under a signed CAK agreement, affecting banks and others competing with M-Pesa. The blog does not confirm implementation.
  - Press summaries (Business Daily, Standard, Techweez, via search snippets, not opened): 2016 CAK market inquiry found high and discriminatory USSD fees and a margin squeeze for competitors; Safaricom denies this; 2017 agreement to reduce the fee. One summary states the post-agreement fee as KES 2 per three-minute session, **which conflicts with the CCRED figure of Sh1**.
  - CGAP (fetched, 4 April 2018): CAK required fee disclosure on handsets in 2016; no USSD percentage reduction stated.
- **Mismatch report:** the "90% reduction in USSD fees for competitors" is **not verified**. Arithmetic: Sh10 to Sh1 would be 90%, but Sh2–5 to Sh1 is 50–80%, and a Sh2 end-state would be different again. Competing claims on the end-state fee exist. Until the OECD text is read directly, FairMarket content must not state "90%". Phase B task: obtain the OECD chapter through a browser/PDF download and quote it exactly.
- Design consequence: indicator copy describes the 2016–2017 case neutrally ("a regulator required fee disclosure") and makes no allegation.

### 2.2 What pricing data is public and legitimately accessible
Checked on 2026-11-27 with ordinary page fetches (no circumvention of any block). "Terms unread" means the terms page was not reachable.

| Source | What was found | Automated reading | Licence / terms |
|---|---|---|---|
| Safaricom (M-Pesa tariffs, data) | robots.txt and tariff page both returned 403 to automated fetch | Blocked in practice | Terms not read |
| Airtel Kenya | robots.txt connection failed | Unknown | Not read |
| Communications Authority (CA) Kenya | robots.txt fetched (Drupal default; disallows system paths). Quarterly Sector Statistics PDFs for FY2025/26 Q1–Q3 appear in search results at ca.go.ke (secondary coverage gives market shares; not verified against PDFs) | Allowed by robots for content pages | Reuse licence not found; treat as "cite with attribution, confirm with CA" |
| CBK | robots.txt fetched (only /wp-admin disallowed). My guessed bank-charges URL was 404. News says CBK runs a bank-by-bank lending-rate tool (March 2025) and KBA runs a cost-of-credit portal; both **unverified** (not opened) | robots permits | Not read |
| EPRA (electricity) | Home page fetched; tariff overview, registers and a retail tariff calculator pages exist. Footer: "© Copyright 2026 Energy and Petroleum Regulatory Authority. All Rights Reserved."; privacy statement; no separate terms of use | robots (Drupal default) permits | All rights reserved: request permission or link out and cite |
| World Bank Remittance Prices Worldwide | Site returned 403 to fetch. Search results: Data Catalog lists CC BY 4.0, Excel download (2011 to Q1 2025 at snippet time), attribution wording required, underlying data from FXC Intelligence, no endorsement implied | Use the download, not scraping | CC BY 4.0 reported by search results; confirm on the catalog page |
| Insurance | Not researched | n/a | n/a |

**Conclusion for the data model:** default to **manual, curated entry** with `source_url`, `retrieved_at`, `method=manual`, reviewer and a screenshot/PDF snapshot reference. Provide an **adapter interface** (design only) for official datasets (World Bank RPW Excel, CA statistics PDFs, regulator schedules). No scraping of operator sites. Contact operators for a data-sharing arrangement later. Nothing here is a compliance opinion.

### 2.3 Competitor and peer scan (verified vs not)
- Verified by fetch: none of the below could be opened directly as products.
- From search results only: Jijini Markets (described in an old Business Daily article as Kenya's first price-comparison site covering bank accounts, insurance, mortgages; current status unknown); media comparisons of data bundles (TechCabal, Techweez); CBK lending-rate comparison and KBA cost-of-credit portal (news reports); CAK-mandated on-handset fee disclosure for mobile money.
- Not checked: WorldRemit/Wise comparison tools, MyBroadband-style sites, Cheki-type sites.
- Gap FairMarket targets: one place with equivalent-product comparison, **assumptions visible and editable**, freshness labels, price history, and community evidence kept separate. Differentiators are methodology transparency and fairness to providers (correction route), not a "best" ranking.

### 2.4 Methodology references and limits
Recalled from general knowledge, **not fetched in this phase** (verify in Phase B before citing): HHI (sum of squared shares; threshold bands differ by agency and have changed over time, e.g. US merger guidelines revisions); coefficient of variation for price dispersion; switching-cost literature (e.g. Klemperer) and OECD/CMA consumer-switching work.
Limits stated in the product: HHI needs published shares and a defined market; high concentration is not evidence of wrongdoing; dispersion can reflect quality or coverage; switching indices are editorial scores; complaints per 100k depend on complaint channels. Every indicator page carries a "What this does NOT show" panel.

### 2.5 Legal notes (not legal advice; no compliance claims)
- **Defamation / trader disparagement / misleading comparison:** show only sourced facts with dates; no superlatives ("best", "worst", "rip-off"); provider right of correction with a published note; keep community reports visibly separate; takedown and review procedure; counsel review before launch.
- **Accuracy duty:** stale marker after 60 days, source and retrieval date on every price, assumptions shown, editor sign-off.
- **Competition Act 2010 context:** FairMarket publishes indicators only, makes no allegations, and never labels conduct as anticompetitive. The Act's consumer-protection provisions and the Consumer Protection Act 2012 were **not researched** in this phase; counsel to confirm.
- **Data Protection Act 2019:** user submissions contain personal data (evidence images may show names, numbers). Per search results (secondary), s.18 requires registration with the Data Commissioner subject to thresholds and the 2021 registration regulations took effect 14 July 2022. Design controls: data minimisation, redaction guidance, evidence retention limit, no real names shown, consent notice, deletion route. Registration status is an open business task.

## 3. Positioning and commercial model
Free consumer comparison; premium analytics; research subscriptions; enterprise market intelligence; data API subscriptions (verified data only).

## 4. Design identity
"Price tag + ledger": warm paper background, deep teal ink-and-brand, marigold price-tag accent, serif headings with monospaced tabular figures for money. Three evidence states have their own visual language: solid green check (verified), amber warning (stale), purple dashed border (community-reported). Logo concept: a price tag whose hole is a dot and whose label is a balance (two bars). Mobile-first: bottom tab bar, one-thumb three-step flow, no images on core screens (low data).

## 5. Success measures (for pilot design)
Time to first result under 30 seconds on mobile; share of prices not stale; verification turnaround; report acceptance rate; editor-checked coverage per category.
