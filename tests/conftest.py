"""Shared fixtures: an isolated SQLite file and a seeded test client."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is importable even when pytest is invoked as a bare
# `pytest` (which only prepends the tests directory to sys.path).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config, db  # noqa: E402


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    """Point the whole app at a throwaway SQLite file."""
    path = tmp_path / "readscore-test.db"
    monkeypatch.setattr(config, "DATABASE_PATH", path)
    db.reset_cache()
    yield path
    db.reset_cache()


@pytest.fixture()
def seeded(db_path):
    """Create + seed the database (the same code path the boot uses)."""
    from app import seed

    return seed.seed()


@pytest.fixture()
def client(db_path):
    """TestClient with lifespan enabled, so the boot-time seed runs."""
    from app.main import create_app

    app = create_app(with_ui=False)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_client(client):
    """A client already signed in as the demo account."""
    response = client.post(
        "/api/auth/login",
        json={"username": "cenius@cenius.ai", "password": "cenius"},
    )
    assert response.status_code == 200, response.text
    return client
