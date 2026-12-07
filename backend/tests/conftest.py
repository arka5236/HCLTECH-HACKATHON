"""Test fixtures.

``db`` and ``api`` run against the real seeded database but inside a transaction that is rolled
back after each test, so writes never persist and tests stay isolated and repeatable. If no
database is reachable, the DB-backed tests are skipped (the offline rules/auth/masking tests still
run), so `pytest` is never red just because Postgres is down.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import engine, get_db
from app.main import app


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("select 1"))
        return True
    except Exception:
        return False


DB_AVAILABLE = _db_available()
requires_db = pytest.mark.skipif(not DB_AVAILABLE, reason="database not reachable")


@pytest.fixture
def db():
    """A session joined to an outer transaction that is rolled back after the test."""
    connection = engine.connect()
    trans = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        connection.close()


@pytest.fixture
def api(db):
    """TestClient whose get_db yields the rolled-back session (so endpoint writes are undone)."""

    def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def kb(db):
    """Ingest the knowledge base into the rolled-back test session (deterministic, isolated)."""
    from app.ai.embeddings import MockEmbedder
    from app.ai.ingest import ingest_all

    ingest_all(db, MockEmbedder())
    db.flush()
    return db
