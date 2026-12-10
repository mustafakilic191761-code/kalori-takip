"""Pytest fixtures: isolated temporary SQLite database via KALORI_DB_PATH and authenticated/raw FastAPI TestClients."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

_ENV_VARS_TO_ISOLATE = (
    "DATABASE_URL",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "GROQ_MODEL",
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "AI_PROVIDER",
    "GEMINI_MODEL",
    "INVITE_CODE",
    "DAILY_AI_LIMIT",
    "APP_SECRET",
    "RENDER",
    "RAILWAY_ENVIRONMENT",
    "FLY_APP_NAME",
)


@pytest.fixture()
def raw_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Unauthenticated TestClient backed by a fresh isolated SQLite DB."""
    # Import config/db/main first so module-level load_dotenv_if_present() runs before monkeypatch clears env vars
    from app.db import init_db
    from app.main import app
    from app.services.auth_service import clear_rate_limits

    db_file = tmp_path / "test_kalori.db"
    for var in _ENV_VARS_TO_ISOLATE:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KALORI_DB_PATH", str(db_file))
    monkeypatch.setenv("KALORI_DISABLE_RATE_LIMIT", "1")
    monkeypatch.setenv("KALORI_DISABLE_SCHEDULER", "1")

    clear_rate_limits()
    init_db()
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def client(raw_client: TestClient) -> Iterator[TestClient]:
    """Authenticated Admin TestClient (Mustafa) for single-user & admin functional tests."""
    res = raw_client.post(
        "/api/auth/setup-admin",
        json={
            "username": "mustafa",
            "display_name": "Mustafa",
            "password": "TestPassword123!",
            "invite_code": "KALORI2026",
        },
    )
    assert res.status_code == 200, f"Admin setup failed: {res.status_code} {res.text}"
    token = res.json()["token"]
    raw_client.headers.update({"Authorization": f"Bearer {token}"})
    yield raw_client
