from alembic import context
from app import models  # noqa: F401
from app.config import settings
from app.db import Base, make_engine

target_metadata = Base.metadata


def run() -> None:
    url = context.get_x_argument(as_dictionary=True).get("url") or settings.database_url
    eng = make_engine(url)
    with eng.connect() as con:
        context.configure(
            connection=con, target_metadata=target_metadata, render_as_batch=url.startswith("sqlite")
        )
        with context.begin_transaction():
            context.run_migrations()


run()
