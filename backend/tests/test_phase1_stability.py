"""Phase 1 stability tests: PostgreSQL ConnectionPool + 1-time OperationalError retry, close_db_pool, global 500 handler & rate-limit bucket pruning."""

from __future__ import annotations

from collections import deque
import time
from typing import Any

import psycopg
import psycopg_pool
import pytest
from fastapi.testclient import TestClient

from app import db as db_mod
from app.services import auth_service


class _FakeCursor:
    def __init__(self, rows: list[dict[str, Any]] | None = None) -> None:
        self._rows = rows or []
        self.rowcount = len(self._rows)

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


class _FakePGConn:
    def __init__(self, fail_on_calls: set[int] | None = None, name: str = "conn") -> None:
        self.name = name
        self.fail_on_calls = fail_on_calls or set()
        self.calls = 0
        self.closed = False
        self.committed = 0
        self.rolled_back = 0

    def execute(self, sql: str, params: Any = None) -> _FakeCursor:
        self.calls += 1
        if self.calls in self.fail_on_calls:
            raise psycopg.OperationalError(f"Simulated connection drop on {self.name} call #{self.calls}")
        return _FakeCursor([{"ok": 1}])

    def commit(self) -> None:
        self.committed += 1

    def rollback(self) -> None:
        self.rolled_back += 1

    def close(self) -> None:
        self.closed = True


class _FakePGPool:
    def __init__(self, conns: list[_FakePGConn | Exception]) -> None:
        self._queue = list(conns)
        self.returned: list[_FakePGConn] = []
        self.closed = False

    def getconn(self, timeout: float = 15.0) -> _FakePGConn:
        item = self._queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def putconn(self, conn: _FakePGConn) -> None:
        self.returned.append(conn)

    def close(self) -> None:
        self.closed = True


def test_pg_pool_operational_error_retry_and_close_db_pool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Verify psycopg_pool package is importable and provides ConnectionPool
    assert hasattr(psycopg_pool, "ConnectionPool")

    # 1. OperationalError on first query (clean tx) -> discards broken conn, retries ONCE on fresh conn & succeeds!
    broken_conn = _FakePGConn(fail_on_calls={1}, name="broken-1")
    healthy_conn = _FakePGConn(fail_on_calls=set(), name="healthy-2")
    pool = _FakePGPool([healthy_conn])

    db_conn = db_mod.DBConnection(broken_conn, "postgres", pool=pool)
    row = db_conn.execute("SELECT 1").fetchone()
    assert row is not None and row["ok"] == 1
    assert broken_conn.closed is True
    assert broken_conn in pool.returned
    assert healthy_conn.calls == 1
    db_conn.commit()
    db_conn.close()
    assert healthy_conn in pool.returned
    assert healthy_conn.closed is False

    # 2. OperationalError mid-transaction (_tx_dirty=True) -> MUST NOT blindly replay; marks _broken=True & raises!
    mid_drop = _FakePGConn(fail_on_calls={2}, name="mid-drop")
    pool2 = _FakePGPool([_FakePGConn(name="unused")])
    db_conn2 = db_mod.DBConnection(mid_drop, "postgres", pool=pool2)
    assert db_conn2.execute("SELECT 1").fetchone()["ok"] == 1  # sets _tx_dirty=True
    with pytest.raises(psycopg.OperationalError):
        db_conn2.execute("SELECT 2")
    assert db_conn2._broken is True
    db_conn2.close()
    assert mid_drop.closed is True
    assert mid_drop in pool2.returned
    assert len(pool2._queue) == 1  # Fresh conn was NOT acquired/replayed mid-tx

    # 3. _acquire_pg_raw_conn retries ONCE if pool.getconn hits OperationalError (e.g. Neon wake-up)
    woke_conn = _FakePGConn(name="woke")
    pool3 = _FakePGPool([psycopg.OperationalError("Neon waking up"), woke_conn])
    acquired = db_mod._acquire_pg_raw_conn(pool3)
    assert acquired is woke_conn

    # 4. close_db_pool() cleanly closes singleton pool and clears module globals
    fake_singleton = _FakePGPool([])
    monkeypatch.setattr(db_mod, "_PG_POOL", fake_singleton)
    monkeypatch.setattr(db_mod, "_PG_POOL_URL", "postgresql://example/db")
    db_mod.close_db_pool()
    assert fake_singleton.closed is True
    assert db_mod._PG_POOL is None
    assert db_mod._PG_POOL_URL == ""


def test_global_unhandled_exception_handler_and_http_exception_preserved(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from app.main import app

    # 1. HTTPException & RequestValidationError continue to work normally
    assert raw_client.get("/api/does-not-exist").status_code == 404
    assert raw_client.get("/api/profile").status_code == 401
    assert raw_client.post("/api/auth/login", json={}).status_code == 422

    # 2. Unhandled Exception returns clean HTTP 500 JSON (no traceback leaked) and logs via logger.exception
    monkeypatch.setattr(
        "app.routers.auth.get_auth_status",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Simulated unexpected crash")),
    )
    with caplog.at_level("ERROR", logger="app.main"):
        with TestClient(app, raise_server_exceptions=False) as tc:
            res = tc.get("/api/auth/status")
    assert res.status_code == 500
    body = res.json()
    assert body == {"detail": "Sunucu içi beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."}
    assert "Simulated unexpected crash" not in res.text
    assert any("Unhandled server error" in rec.getMessage() for rec in caplog.records)


def test_rate_limit_stale_bucket_pruning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KALORI_DISABLE_RATE_LIMIT", raising=False)
    auth_service.clear_rate_limits()

    now_ts = time.monotonic()
    stale_ts = now_ts - 600.0  # Older than 300s window

    # 1. Time-based periodic pruning removes expired IP buckets and keeps active ones
    with auth_service._RATE_LIMIT_LOCK:
        auth_service._RATE_LIMIT_BUCKETS[("login", "198.51.100.1")] = deque([stale_ts])
        auth_service._RATE_LIMIT_BUCKETS[("register", "198.51.100.2")] = deque([stale_ts, stale_ts + 1.0])
        auth_service._RATE_LIMIT_BUCKETS[("login", "198.51.100.3")] = deque([now_ts - 10.0])
        auth_service._RATE_LIMIT_LAST_PRUNE = 0.0

    auth_service.check_auth_rate_limit("203.0.113.99", "login", max_attempts=15, window_sec=300)

    with auth_service._RATE_LIMIT_LOCK:
        assert ("login", "198.51.100.1") not in auth_service._RATE_LIMIT_BUCKETS
        assert ("register", "198.51.100.2") not in auth_service._RATE_LIMIT_BUCKETS
        assert ("login", "198.51.100.3") in auth_service._RATE_LIMIT_BUCKETS
        assert ("login", "203.0.113.99") in auth_service._RATE_LIMIT_BUCKETS

    # 2. Threshold-based pruning triggers even within prune interval when bucket count >= threshold
    monkeypatch.setattr(auth_service, "_RATE_LIMIT_PRUNE_THRESHOLD", 3)
    with auth_service._RATE_LIMIT_LOCK:
        auth_service._RATE_LIMIT_BUCKETS[("login", "198.51.100.50")] = deque([stale_ts])
        auth_service._RATE_LIMIT_LAST_PRUNE = now_ts  # Inside interval, so only threshold can trigger prune

    auth_service.check_auth_rate_limit("203.0.113.100", "login", max_attempts=15, window_sec=300)

    with auth_service._RATE_LIMIT_LOCK:
        assert ("login", "198.51.100.50") not in auth_service._RATE_LIMIT_BUCKETS
        assert ("login", "203.0.113.100") in auth_service._RATE_LIMIT_BUCKETS

    auth_service.clear_rate_limits()
