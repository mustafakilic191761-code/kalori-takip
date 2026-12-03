"""Pytest fixtures: isolated temporary SQLite database via KALORI_DB_PATH and FastAPI TestClient."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_file = tmp_path / "test_kalori.db"
    monkeypatch.setenv("KALORI_DB_PATH", str(db_file))

    from app.db import init_db
    from app.main import app

    init_db()
    with TestClient(app) as tc:
        yield tc
