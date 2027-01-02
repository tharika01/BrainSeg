from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from brainseg.api.main import app
from brainseg.api.scans.sample import SamplePatient, sample_patient
from brainseg.database.connection import Database, address, database
from brainseg.database.migrate import migrations
from brainseg.file_store.store import FileStore, file_store


@pytest.fixture(scope="session")
def empty_database() -> Iterator[Database]:
    """Make a Postgres database for this test run only, and remove it afterwards."""
    name = f"test_{uuid4().hex}"
    server = create_engine(address(), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = address().set(database=name)
    command.upgrade(migrations(url), "head")
    made = Database(url)
    yield made
    made.engine.dispose()
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    server.dispose()


@pytest.fixture
def db(empty_database: Database) -> Database:
    """Return a real Postgres database with no cases in it, no models in use and no workers."""
    with empty_database.transaction("The test database can't be used") as session:
        session.execute(text("TRUNCATE cases, release_in_use, worker_reports CASCADE"))
    return empty_database


@pytest.fixture
def files(tmp_path: Path) -> FileStore:
    """Return an empty file store that lasts for one test."""
    return FileStore(tmp_path / "files")


@pytest.fixture
def sample(tmp_path: Path) -> SamplePatient:
    """Return where the sample's scans would be. They aren't there until a test adds them."""
    return SamplePatient(tmp_path / "sample")


@pytest.fixture
def api(db: Database, files: FileStore, sample: SamplePatient) -> Iterator[TestClient]:
    """Return the real API, using the test database and file store."""
    app.dependency_overrides[database] = lambda: db
    app.dependency_overrides[file_store] = lambda: files
    app.dependency_overrides[sample_patient] = lambda: sample
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
