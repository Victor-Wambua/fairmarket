# User journeys

## J1 Consumer: "compare in 30 seconds" (mobile)
1. Home: tap **Compare in 30 seconds** or a category chip.
2. Choose category (Mobile data / Mobile money / Bank / Send money / Electricity info).
3. Enter usage with plain-language hints; optionally pick current provider. Validation inline (e.g. GB 1 to 200).
4. Results sorted by lowest total **under stated assumptions**; top card labelled "Lowest total under these assumptions" (never "best").
5. Edit assumptions (usage, tax rate) and watch totals recalculate; open **Show the maths** per provider.
6. Read **Switching callout** (monthly saving, one-off cost, payback) and conditions and source.
7. Stale prices flagged in a warning; community reports shown in a separate dashed section and excluded from totals.
Pain points addressed: hidden fees, tax confusion, unclear freshness, fear of being sold something.

## J2 Consumer: provider page and history
Directory search/filter, provider page with price-history chart (table alternative), sources, switching notes, community reports, report button.

## J3 Contributor: report a price
Form with provider, description, price, date (not future), place, optional evidence (png/jpg/pdf up to 3 MB), consent. Success shows reference and "pending". Report appears on community page labelled not verified.

## J4 Editor: verification
Sign in with MFA, open queue (pending first), review report vs published source, choose Confirm / Ask for evidence / Not accepted (reason required except Confirm), audit entry written, status visible to reporter. Re-verify sources flagged stale with the source URL checked.

## J5 Researcher
Sign in, filter category, download CSV with provenance columns, read indicator pages with methodology, download history CSV.

## J6 Developer
Approved application, create sandbox key (name validated, secret shown once), revoke with confirm, read example request/response; verified data only.

## J7 Provider correction (right of reply)
Provider staff or anyone submits a correction request with the correct published source; editor reviews; correction note published beside the price.

## J8 Admin
View users/roles, audit log of decisions, key creation and re-verification.

## Edge journeys
Offline/low data: pages are text-first; saved assumptions survive errors. No results: empty state with next action. Accessibility: keyboard only, screen reader announces result updates (live region).
