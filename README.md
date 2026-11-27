# FairMarket
Consumer price-transparency and competition-indicator platform (Kenya first). Pilot build, not production ready; all demo data is SYNTHETIC.
Run: `uv sync && FM_SEED_DEMO=1 uv run uvicorn app.asgi:app --port 4420` then http://localhost:4420 (API docs at /docs).
Tests: `uv run pytest tests --cov=app`; e2e: `uv run pytest e2e` (needs the Chromium path in `CHROME`, default is the Playwright cache). Lint: `uv run ruff check . && uv run mypy app tests && uv run bandit -r app -c pyproject.toml`.
Docs: `docs/` (ARCHITECTURE, METHODOLOGY, DATA-SOURCES, SECURITY, API, DEPLOYMENT, PILOT, USER-GUIDE, KNOWN-LIMITATIONS, DECISIONS, COVERAGE, DESIGN-FIDELITY, ACCEPTANCE-REPORT). Design package: `design/`.
