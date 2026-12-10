"""Paket 1 tests: Admin quick-create friend, Turkish username slug + suffix, magic-link generation & magic-login flow."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.services import auth_service


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_admin(tc: TestClient) -> dict:
    res = tc.post(
        "/api/auth/setup-admin",
        json={
            "username": "mustafa",
            "display_name": "Mustafa",
            "password": "AdminPass123!",
            "invite_code": "KALORI2026",
        },
    )
    assert res.status_code == 200
    return res.json()


def test_quick_create_turkish_slug_suffix_and_explicit_credentials(raw_client: TestClient) -> None:
    adm = _setup_admin(raw_client)
    hdr_a = _auth_headers(adm["token"])

    # 1. Turkish display name -> clean ASCII username + temp_password + magic link + isolated profile
    r1 = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "Çağrı Şimşek"},
    )
    assert r1.status_code == 201, r1.text
    d1 = r1.json()
    assert d1["user"]["username"] == "cagri_simsek"
    assert d1["user"]["display_name"] == "Çağrı Şimşek"
    assert d1["user"]["is_admin"] is False
    assert isinstance(d1["temp_password"], str) and len(d1["temp_password"]) >= 8
    assert isinstance(d1["magic_token"], str) and len(d1["magic_token"]) >= 20
    assert d1["magic_path"] == f"/?giris={d1['magic_token']}"
    assert d1["expires_at"]

    # 2. Same Turkish display name -> auto-suffix _2, then _3
    r2 = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "Çağrı Şimşek"},
    )
    assert r2.status_code == 201
    assert r2.json()["user"]["username"] == "cagri_simsek_2"

    r3 = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "Çağrı Şimşek"},
    )
    assert r3.status_code == 201
    assert r3.json()["user"]["username"] == "cagri_simsek_3"

    # 3. Very short name ("Su") still generates >= 3-char valid username
    r_short = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "Su"},
    )
    assert r_short.status_code == 201
    assert len(r_short.json()["user"]["username"]) >= 3

    # 4. Explicit password -> temp_password is None & password login works
    r_exp = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={
            "display_name": "Ömer Faruk",
            "username": "omer_f",
            "password": "OmerCustomPass9!",
            "expires_hours": 48,
        },
    )
    assert r_exp.status_code == 201
    assert r_exp.json()["user"]["username"] == "omer_f"
    assert r_exp.json()["temp_password"] is None
    assert (
        raw_client.post(
            "/api/auth/login",
            json={"username": "omer_f", "password": "OmerCustomPass9!"},
        ).status_code
        == 200
    )


def test_magic_login_max_uses_expiry_and_existing_user_magic_link(raw_client: TestClient) -> None:
    adm = _setup_admin(raw_client)
    hdr_a = _auth_headers(adm["token"])

    created = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "İrem Güneş"},
    ).json()
    uid = created["user"]["id"]
    tok = created["magic_token"]

    # 1. Magic login succeeds up to max_uses=5 and grants valid 365-day session + isolated profile
    session_token = ""
    for i in range(5):
        res = raw_client.post("/api/auth/magic-login", json={"token": tok})
        assert res.status_code == 200, f"Use #{i+1} failed: {res.text}"
        body = res.json()
        assert body["user"]["id"] == uid
        assert body["user"]["username"] == "irem_gunes"
        session_token = body["token"]

    # Profile is isolated & belongs to İrem
    prof = raw_client.get("/api/profile", headers=_auth_headers(session_token)).json()
    assert prof["name"] == "İrem Güneş"

    # 2. 6th use exceeds max_uses=5 -> HTTP 401!
    res_6 = raw_client.post("/api/auth/magic-login", json={"token": tok})
    assert res_6.status_code == 401

    # 3. Invalid / random token -> HTTP 401
    assert raw_client.post("/api/auth/magic-login", json={"token": "nonexistent_invalid_token_123456"}).status_code == 401
    assert raw_client.post("/api/auth/magic-login", json={"token": "short"}).status_code == 401

    # 4. Generate fresh magic link for existing user (empty POST body -> defaults 168h, max_uses=5)
    ml_res = raw_client.post(f"/api/admin/users/{uid}/magic-link", headers=hdr_a)
    assert ml_res.status_code == 200
    ml = ml_res.json()
    assert ml["user_id"] == uid
    assert ml["username"] == "irem_gunes"
    assert ml["display_name"] == "İrem Güneş"
    assert ml["magic_path"] == f"/?giris={ml['magic_token']}"
    assert ml["expires_at"]

    # Fresh magic link works cleanly!
    res_fresh = raw_client.post("/api/auth/magic-login", json={"token": ml["magic_token"]})
    assert res_fresh.status_code == 200
    assert res_fresh.json()["user"]["id"] == uid

    # 5. Expired magic link -> HTTP 401
    past_iso = (datetime.now(timezone.utc) - timedelta(hours=1)).replace(microsecond=0).isoformat()
    with get_conn() as conn:
        conn.execute("UPDATE user_magic_links SET expires_at = ? WHERE user_id = ?", (past_iso, uid))
    assert raw_client.post("/api/auth/magic-login", json={"token": ml["magic_token"]}).status_code == 401

    # 6. Nonexistent user_id -> HTTP 404
    assert raw_client.post("/api/admin/users/99999/magic-link", headers=hdr_a).status_code == 404


def test_quick_invite_rbac_and_magic_login_rate_limit(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    adm = _setup_admin(raw_client)
    hdr_a = _auth_headers(adm["token"])

    # Create non-admin user
    friend = raw_client.post(
        "/api/admin/users/quick-create",
        headers=hdr_a,
        json={"display_name": "Deniz"},
    ).json()
    f_login = raw_client.post("/api/auth/magic-login", json={"token": friend["magic_token"]}).json()
    hdr_f = _auth_headers(f_login["token"])

    # Unauthenticated -> 401
    assert raw_client.post("/api/admin/users/quick-create", json={"display_name": "Anon"}).status_code == 401
    assert raw_client.post(f"/api/admin/users/{friend['user']['id']}/magic-link").status_code == 401

    # Non-admin -> 403
    assert (
        raw_client.post(
            "/api/admin/users/quick-create", headers=hdr_f, json={"display_name": "Yetkisiz"}
        ).status_code
        == 403
    )
    assert (
        raw_client.post(
            f"/api/admin/users/{friend['user']['id']}/magic-link", headers=hdr_f
        ).status_code
        == 403
    )

    # Rate limit on /api/auth/magic-login -> HTTP 429 on 16th attempt
    monkeypatch.delenv("KALORI_DISABLE_RATE_LIMIT", raising=False)
    auth_service.clear_rate_limits()
    for _ in range(15):
        r = raw_client.post("/api/auth/magic-login", json={"token": "invalid_magic_token_0123456789"})
        assert r.status_code == 401
    r_429 = raw_client.post("/api/auth/magic-login", json={"token": "invalid_magic_token_0123456789"})
    assert r_429.status_code == 429
    auth_service.clear_rate_limits()
