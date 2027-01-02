"""Alembic runs this file to change the tables. Each file in versions/ is one change."""

from alembic import context
from sqlalchemy import create_engine

from brainseg.cases import records  # noqa: F401 (Alembic compares our tables with the database's)
from brainseg.database import Record, address

engine = create_engine(context.config.attributes.get("url") or address())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Record.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
