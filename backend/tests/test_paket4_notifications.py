"""Paket 4 tests: VAPID auto-generation & persistence, push subscribe/unsubscribe, reminders CRUD, post-meal timer, dispatcher & isolation."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
from typing import Any

import pywebpush
import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.services.push_service import dispatch_due_reminders


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_vapid_generation_persistence_and_subscription_crud(client: TestClient) -> None:
    # 1. Auto-generate VAPID keys and return 65-byte uncompressed P-256 public key in b64url format
    r1 = client.get("/api/notifications/vapid-public-key")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["enabled"] is True
    pub = d1["public_key"]
    pad = "=" * (-len(pub) % 4)
    raw_pub = base64.urlsafe_b64decode(pub + pad)
    assert len(raw_pub) == 65 and raw_pub[0] == 0x04

    # 2. Second call returns the exact same persisted public key
    r2 = client.get("/api/notifications/vapid-public-key")
    assert r2.status_code == 200
    assert r2.json()["public_key"] == pub

    # 3. Subscribe & unsubscribe
    sub = client.post(
        "/api/notifications/subscribe",
        json={
            "endpoint": "https://fcm.googleapis.com/fcm/send/test-sub-1",
            "keys": {"p256dh": "BTestP256dhKeyValue1234567890", "auth": "TestAuthSecret99"},
            "user_agent": "iPhone Safari",
        },
    )
    assert sub.status_code == 200
    assert sub.json()["ok"] is True
    assert sub.json()["subscriptions"] == 1

    unsub = client.delete(
        "/api/notifications/subscribe",
        params={"endpoint": "https://fcm.googleapis.com/fcm/send/test-sub-1"},
    )
    assert unsub.status_code == 200
    assert unsub.json()["subscriptions"] == 0


def test_reminders_crud_post_meal_dispatch_lockscreen_and_410_cleanup(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Register 2 push endpoints (one healthy, one returning 410 Gone)
    client.post(
        "/api/notifications/subscribe",
        json={
            "endpoint": "https://push.example/healthy-1",
            "keys": {"p256dh": "BHealthyKey1234567890", "auth": "HealthyAuth123"},
        },
    )
    client.post(
        "/api/notifications/subscribe",
        json={
            "endpoint": "https://push.example/dead-410",
            "keys": {"p256dh": "BDeadKey1234567890", "auth": "DeadAuth123"},
        },
    )

    # Add an untaken active supplement so lockscreen summary includes it
    client.post(
        "/api/supplements/my",
        json={"name": "Hardline Kreatin", "dose": "5g", "timing_rule": "herhangi_ogun"},
    )

    # 1. Reminder CRUD: recurring supplement + summary_lockscreen
    r_supp = client.post(
        "/api/notifications/reminders",
        json={
            "title": "Öğle Kreatin",
            "body": "5g kreatin + bol su!",
            "reminder_type": "supplement",
            "schedule_time": "13:30",
            "days_mask": "1,2,3,4,5,6,7",
        },
    )
    assert r_supp.status_code == 201
    supp_rid = r_supp.json()["id"]

    r_lock = client.post(
        "/api/notifications/reminders",
        json={
            "title": "Günlük Özet",
            "body": "Placeholder",
            "reminder_type": "summary_lockscreen",
            "schedule_time": "20:30",
            "days_mask": "1,2,3,4,5,6,7",
        },
    )
    assert r_lock.status_code == 201
    lock_rid = r_lock.json()["id"]

    # Patch & list
    upd = client.patch(f"/api/notifications/reminders/{supp_rid}", json={"title": "Öğle Kreatin Vakti"})
    assert upd.status_code == 200 and upd.json()["title"] == "Öğle Kreatin Vakti"
    assert len(client.get("/api/notifications/reminders").json()) == 2

    # 2. Schedule post-meal one-shot reminder
    pm = client.post(
        "/api/notifications/schedule-post-meal",
        json={
            "delay_minutes": 15,
            "title": "Öğün Sonrası D3+K2",
            "body": "Yağlı öğünün üstüne D3+K2 almayı unutma!",
            "reminder_type": "supplement",
        },
    )
    assert pm.status_code == 201
    pm_data = pm.json()
    assert pm_data["one_shot_at"] != ""

    # 3. Mock pywebpush.webpush: healthy succeeds, dead-410 raises WebPushException(410)
    sent_payloads: list[dict[str, Any]] = []
    captured_claims: list[dict[str, Any]] = []

    def fake_webpush(subscription_info: dict, data: str, **kwargs: Any) -> None:
        if "vapid_claims" in kwargs:
            captured_claims.append(dict(kwargs["vapid_claims"]))
        if "dead-410" in subscription_info["endpoint"]:
            raise pywebpush.WebPushException(
                "Gone", response=SimpleNamespace(status_code=410)
            )
        sent_payloads.append(json.loads(data))

    monkeypatch.setattr(pywebpush, "webpush", fake_webpush)
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:admin@kaloritakip.local")

    # Test /api/notifications/test -> sends to healthy, fails & prunes dead-410, and never uses .local VAPID sub!
    t_res = client.post("/api/notifications/test")
    assert t_res.status_code == 200
    assert t_res.json()["sent"] == 1
    assert t_res.json()["failed"] == 1
    assert len(captured_claims) >= 1
    sub_val = str(captured_claims[0].get("sub") or "")
    assert ".local" not in sub_val.lower()
    assert sub_val.startswith("https://")
    with get_conn() as conn:
        rem_subs = conn.execute("SELECT endpoint FROM push_subscriptions").fetchall()
    assert len(rem_subs) == 1 and rem_subs[0]["endpoint"] == "https://push.example/healthy-1"

    # 4. Dispatch at 20:32 Turkey time (17:32 UTC) -> triggers summary_lockscreen with live kcal/protein/supplements!
    sent_payloads.clear()
    now_2032_tr_in_utc = datetime(2026, 7, 25, 17, 32, 0, tzinfo=timezone.utc)
    with get_conn() as conn:
        d_res = dispatch_due_reminders(conn, now_utc=now_2032_tr_in_utc)
    assert d_res["dispatched"] == 1
    assert d_res["sent"] == 1
    assert len(sent_payloads) == 1
    assert "kcal" in sent_payloads[0]["body"].lower()
    assert "protein" in sent_payloads[0]["body"].lower()
    assert "Hardline Kreatin" in sent_payloads[0]["body"]

    # Calling again same day does NOT duplicate recurring reminder!
    with get_conn() as conn:
        d_res2 = dispatch_due_reminders(conn, now_utc=now_2032_tr_in_utc + timedelta(minutes=2))
    assert d_res2["dispatched"] == 0

    # 5. Dispatch after one-shot fire time -> fires once & auto-disables!
    fire_dt = datetime.fromisoformat(pm_data["one_shot_at"]) + timedelta(seconds=30)
    with get_conn() as conn:
        d_pm = dispatch_due_reminders(conn, now_utc=fire_dt)
    assert d_pm["dispatched"] >= 1
    assert any("D3+K2" in p["title"] for p in sent_payloads)

    # Delete reminder
    assert client.delete(f"/api/notifications/reminders/{lock_rid}").status_code == 200


def test_notifications_cross_user_isolation(raw_client: TestClient) -> None:
    adm = raw_client.post(
        "/api/auth/setup-admin",
        json={"username": "mustafa", "display_name": "Mustafa", "password": "AdminPass123!", "invite_code": "KALORI2026"},
    ).json()
    friend = raw_client.post(
        "/api/auth/register",
        json={"username": "elif", "display_name": "Elif", "password": "FriendPass123!", "invite_code": "KALORI2026"},
    ).json()
    hdr_a = _auth_headers(adm["token"])
    hdr_b = _auth_headers(friend["token"])

    rem_a = raw_client.post(
        "/api/notifications/reminders",
        headers=hdr_a,
        json={"title": "Mustafa Gizli", "body": "Gizli", "schedule_time": "09:00"},
    ).json()

    assert raw_client.get("/api/notifications/reminders", headers=hdr_b).json() == []
    assert (
        raw_client.patch(
            f"/api/notifications/reminders/{rem_a['id']}", headers=hdr_b, json={"title": "Hack"}
        ).status_code
        == 404
    )
    assert raw_client.delete(f"/api/notifications/reminders/{rem_a['id']}", headers=hdr_b).status_code == 404
