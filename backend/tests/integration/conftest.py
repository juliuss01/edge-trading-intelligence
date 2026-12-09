"""Integration-test fixtures: a real PostgreSQL database named <your db>_test.

The test database is created if missing and migrated from scratch each test session.
Your normal database is never touched. If PostgreSQL is not running, these tests
are skipped locally; CI sets EDGE_REQUIRE_DB=1 so they fail instead.
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from edge.core.config import get_settings
from edge.database.session import get_session
from edge.main import app

BACKEND = Path(__file__).resolve().parents[2]
DATA_TABLES = "market_bars, import_runs, broker_symbols, data_sources"


@pytest.fixture(scope="session")
def engine():
    url = make_url(get_settings().database_url)
    url = url.set(database=f"{url.database}_test")
    admin = create_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 3},
    )
    try:
        with admin.connect() as conn:
            exists = conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}
            )
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError as exc:
        if os.environ.get("EDGE_REQUIRE_DB"):
            raise
        pytest.skip(f"PostgreSQL not reachable ({exc.orig.__class__.__name__}); start it first")
    finally:
        admin.dispose()

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    cfg.set_main_option(
        "sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%")
    )
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    eng = create_engine(url)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine):
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {DATA_TABLES} RESTART IDENTITY CASCADE"))
    s = Session(engine, expire_on_commit=False)
    yield s
    s.close()


@pytest.fixture
def client(engine, session):
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _override():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_session] = _override
    yield TestClient(app)
    app.dependency_overrides.clear()
