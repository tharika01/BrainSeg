from collections.abc import Iterator
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from brainseg.database import URL, Database, migrations


@pytest.fixture(scope="session")
def empty_database() -> Iterator[Database]:
    """Make a Postgres database for this test run only, and remove it afterwards."""
    name = f"test_{uuid4().hex}"
    server = create_engine(URL, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = make_url(URL).set(database=name).render_as_string(hide_password=False)
    command.upgrade(migrations(url), "head")
    made = Database(url)
    yield made
    made.engine.dispose()
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    server.dispose()


@pytest.fixture
def db(empty_database: Database) -> Database:
    """Return a real Postgres database with no cases in it."""
    with empty_database.transaction("The test database can't be used") as session:
        session.execute(text("TRUNCATE cases CASCADE"))
    return empty_database
