"""Paket 3 tests: 300+ Turkish supplements catalog, per-user tracking, meal-trigger engine, AI review & cross-user isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.services import ai_coach


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_supplements_catalog_search_and_filters(client: TestClient) -> None:
    cat = client.get("/api/supplements/catalog", params={"limit": 500}).json()
    assert cat["total"] >= 250, f"Beklenen >= 250 takviye, gelen: {cat['total']}"
    assert len(cat["brands"]) >= 15
    assert len(cat["categories"]) >= 10

    # Turkish search + brand/category filter
    creatine = client.get("/api/supplements/catalog", params={"q": "kreatin", "category": "kreatin"}).json()
    assert creatine["total"] >= 5
    assert all(it["category"] == "kreatin" for it in creatine["items"])

    hardline = client.get("/api/supplements/catalog", params={"brand": "Hardline"}).json()
    assert hardline["total"] >= 3
    assert all("hardline" in it["brand"].lower() for it in hardline["items"])


def test_my_supplements_log_meal_trigger_and_ai_review(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: (None, "offline-rag", "mock_offline"))
    test_date = "2026-07-20"

    # 1. Add 4 supplements covering yagli_ogunle, herhangi_ogun, ac_karnina, gece_yatmadan
    d3 = client.post(
        "/api/supplements/my",
        json={
            "name": "Ocean Vitamin D3+K2",
            "brand": "Ocean",
            "category": "vitamin_d3_k2",
            "dose": "1000 IU",
            "timing_rule": "yagli_ogunle",
            "reminder_time": "13:30",
        },
    )
    assert d3.status_code == 201
    d3_id = d3.json()["id"]

    creatine = client.post(
        "/api/supplements/my",
        json={
            "name": "Hardline Creapure Kreatin",
            "brand": "Hardline",
            "category": "kreatin",
            "dose": "5g (1 ölçek)",
            "timing_rule": "herhangi_ogun",
            "reminder_time": "13:30",
        },
    ).json()

    iron = client.post(
        "/api/supplements/my",
        json={
            "name": "Solgar Demir",
            "brand": "Solgar",
            "category": "demir",
            "dose": "1 kapsül",
            "timing_rule": "ac_karnina",
            "reminder_time": "08:30",
        },
    ).json()

    mag = client.post(
        "/api/supplements/my",
        json={
            "name": "Venatura Magnezyum Bisglisinat",
            "brand": "Venatura",
            "category": "magnezyum",
            "dose": "1 tablet",
            "timing_rule": "gece_yatmadan",
            "reminder_time": "22:30",
        },
    ).json()

    # 2. Meal trigger: fatty meal (14g fat) + caffeine/dairy at 14:00
    trig = client.post(
        "/api/supplements/meal-trigger",
        json={
            "date": test_date,
            "meal_time": "14:00",
            "meal_type": "ogle",
            "meal_fat_g": 14.0,
            "meal_carbs_g": 65.0,
            "has_caffeine_or_dairy": True,
            "meal_note": "Tavuk pilav + ayran",
        },
    )
    assert trig.status_code == 200
    td = trig.json()
    by_id = {r["user_supplement_id"]: r for r in td["reminders"]}

    assert by_id[d3_id]["action"] == "take_now"
    assert by_id[creatine["id"]]["action"] == "take_now"
    assert by_id[iron["id"]]["action"] == "delay"
    assert by_id[iron["id"]]["suggested_time"] == "16:00"
    assert "kahve" in by_id[iron["id"]]["reason"].lower() or "süt" in by_id[iron["id"]]["reason"].lower()
    assert by_id[mag["id"]]["action"] == "tonight"
    assert td["take_now_count"] == 2
    assert td["delayed_count"] == 1

    # Low-fat meal (2g fat) -> D3+K2 recommends take_with_fatty_meal
    trig_low = client.post(
        "/api/supplements/meal-trigger",
        json={"date": test_date, "meal_time": "10:00", "meal_fat_g": 2.0, "meal_carbs_g": 20.0},
    ).json()
    by_id_low = {r["user_supplement_id"]: r for r in trig_low["reminders"]}
    assert by_id_low[d3_id]["action"] == "take_with_fatty_meal"

    # 3. Log taken (idempotent) + verify summary + unlog
    log1 = client.post(
        "/api/supplements/log",
        json={"user_supplement_id": d3_id, "date": test_date, "meal_context": "Öğle"},
    )
    assert log1.status_code == 200
    log_dup = client.post(
        "/api/supplements/log",
        json={"user_supplement_id": d3_id, "date": test_date, "meal_context": "Öğle"},
    )
    assert log_dup.status_code == 200
    assert log_dup.json()["id"] == log1.json()["id"]

    my_day = client.get("/api/supplements/my", params={"date": test_date}).json()
    assert my_day["summary"]["total_active"] == 4
    assert my_day["summary"]["taken_count"] == 1
    assert my_day["summary"]["remaining_count"] == 3

    # AI context includes active supplements!
    with get_conn() as conn:
        ctx = ai_coach.build_live_user_context(conn, 1)
    assert "AKTİF TAKVİYELER" in ctx["context_text"]
    assert "Hardline Creapure Kreatin" in ctx["context_text"]

    # Unlog
    assert client.delete(f"/api/supplements/log/{d3_id}", params={"date": test_date}).status_code == 200
    assert client.get("/api/supplements/my", params={"date": test_date}).json()["summary"]["taken_count"] == 0

    # 4. Patch & delete supplement
    patched = client.patch(f"/api/supplements/my/{mag['id']}", json={"dose": "2 tablet", "is_active": False})
    assert patched.status_code == 200
    assert patched.json()["dose"] == "2 tablet"
    assert patched.json()["is_active"] is False

    # 5. AI review (offline scientific fallback works cleanly)
    rev = client.post("/api/supplements/ai-review")
    assert rev.status_code == 200
    r_data = rev.json()
    assert r_data["active_count"] == 3
    assert "Hardline Creapure Kreatin" in r_data["review"]

    assert client.delete(f"/api/supplements/my/{iron['id']}").status_code == 200


def test_supplements_cross_user_isolation(raw_client: TestClient) -> None:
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

    item_a = raw_client.post(
        "/api/supplements/my",
        headers=hdr_a,
        json={"name": "Mustafa Gizli Kreatin", "dose": "5g", "timing_rule": "herhangi_ogun"},
    ).json()

    # User B cannot see, patch, log, unlog, or delete User A's supplement!
    assert raw_client.get("/api/supplements/my", headers=hdr_b).json()["items"] == []
    assert raw_client.patch(f"/api/supplements/my/{item_a['id']}", headers=hdr_b, json={"dose": "99g"}).status_code == 404
    assert raw_client.delete(f"/api/supplements/my/{item_a['id']}", headers=hdr_b).status_code == 404
    assert (
        raw_client.post(
            "/api/supplements/log", headers=hdr_b, json={"user_supplement_id": item_a["id"]}
        ).status_code
        == 404
    )
    assert raw_client.delete(f"/api/supplements/log/{item_a['id']}", headers=hdr_b).status_code == 404
