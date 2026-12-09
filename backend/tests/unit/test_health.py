import pytest
from fastapi.testclient import TestClient

from edge.api.health import database_checker
from edge.main import app


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok_when_database_reachable(client):
    app.dependency_overrides[database_checker] = lambda: lambda: True
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "version": "0.1.0"}


def test_health_degraded_when_database_unreachable(client):
    app.dependency_overrides[database_checker] = lambda: lambda: False
    r = client.get("/api/v1/health")
    assert r.status_code == 503
    assert r.json()["database"] == "unavailable"
    assert r.json()["status"] == "degraded"


def test_check_database_returns_false_instead_of_raising(monkeypatch):
    """A wrong database URL must produce False, not crash the API."""
    from edge.core import config
    from edge.database import session

    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@127.0.0.1:1/none")
    config.get_settings.cache_clear()
    session.get_engine.cache_clear()
    try:
        assert session.check_database() is False
    finally:
        config.get_settings.cache_clear()
        session.get_engine.cache_clear()
