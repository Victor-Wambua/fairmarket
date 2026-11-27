# Architecture
Modular monolith. `app/calc` (pure, no I/O: engine, indicators, money), `app/models.py` + Alembic (portable schema), `app/services.py` (domain), `app/routers/*` (public, auth, staff, research, developer, admin, api), `app/templates` + `app/static` (server-rendered UI, design tokens from `design/design-tokens.css`, ~40 lines of vanilla JS), `app/importers.py` (adapters).
**Data flow.** Editors create Provider/Product/Source/Tariff (versioned, retained). Creating a tariff appends headline PriceObservations (append-only: ORM guard plus DB triggers). The engine computes totals from the latest tariff per product, in integer minor units, and stamps results with method version + sha256 of canonical inputs. Community reports live in their own table and are never read by the engine or the API.
**Sessions.** Random token cookie, hash stored server-side, so sessions can be revoked. CSRF token = HMAC(secret, anonymous browser id), checked on every unsafe form request (form field or `X-CSRF-Token`). API uses bearer keys, no cookies.
**Audit.** Hash-chained `audit_log`; admin page verifies the chain.
**Deviations from the recommended stack:** none material. Editor tariff entry uses validated JSON parameters (pydantic per category) rather than bespoke forms; segno added for TOTP QR; argon2 for passwords.
**Schema portability.** No vendor types; SQLite triggers and PostgreSQL trigger functions are both in migration 0001 (PostgreSQL path not run here).
**Not done:** multi-process rate limiting (in-memory limiter), background jobs, email.
