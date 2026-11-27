"""ASGI entrypoint: migrates the database, optionally seeds synthetic demo data, then serves.

uvicorn app.asgi:app --port 4420
"""

from pathlib import Path

from app.config import settings
from app.main import create_app, migrate

if settings.database_url.startswith("sqlite:///"):
    Path(settings.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
migrate()
app = create_app()
if settings.seed_demo:
    from app.seed import seed

    with app.state.session_factory() as _db:
        seed(_db, demo_users=settings.env != "staging")
