"""Tests for health endpoint, SPA mount, and Mifflin-St Jeor profile/macro calculation."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_spa(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["db_ok"] is True
    assert data["db_engine"] == "sqlite"
    assert data["cloud_mode"] is False
    assert data["ai_provider"] == "ollama"
    assert isinstance(data["local_network_urls"], list)
    assert len(data["local_network_urls"]) >= 1

    # HEAD /api/health, trailing-slash /api/health/, and GET/HEAD /api/ping(/ ) for uptime/keep-alive monitors
    res_head_health = client.head("/api/health")
    assert res_head_health.status_code == 200

    res_slash_health = client.get("/api/health/")
    assert res_slash_health.status_code == 200
    assert res_slash_health.json()["status"] == "ok"

    res_ping_get = client.get("/api/ping")
    assert res_ping_get.status_code == 200
    assert res_ping_get.json() == {"ok": True, "status": "awake"}

    res_ping_head = client.head("/api/ping")
    assert res_ping_head.status_code == 200

    res_ping_slash = client.get("/api/ping/")
    assert res_ping_slash.status_code == 200
    assert res_ping_slash.json() == {"ok": True, "status": "awake"}

    # Unknown /api path returns 404 JSON rather than SPA index.html
    res_404 = client.get("/api/does-not-exist")
    assert res_404.status_code == 404

    # Root serves compiled frontend/dist index.html
    res_spa = client.get("/")
    assert res_spa.status_code == 200


def test_profile_calculate_and_update(client: TestClient) -> None:
    res_get = client.get("/api/profile")
    assert res_get.status_code == 200
    prof = res_get.json()
    assert prof["name"] == "Mustafa"
    assert prof["onboarding_completed"] is False

    # Preview calculation without saving
    calc_res = client.post(
        "/api/profile/calculate",
        json={
            "name": "Mustafa",
            "age": 22,
            "gender": "male",
            "height_cm": 178,
            "current_weight_kg": 82.0,
            "target_weight_kg": 74.0,
            "weekly_loss_target_kg": 0.6,
            "activity_level": "moderate",
            "training_days_per_week": 5,
            "daily_step_goal": 10000,
        },
    )
    assert calc_res.status_code == 200
    calc = calc_res.json()
    # Mifflin-St Jeor male: 10*82 + 6.25*178 - 5*22 + 5 = 1827.5 -> 1828
    assert 1820 <= calc["bmr"] <= 1835
    assert calc["tdee"] > calc["bmr"]
    assert calc["target_calories"] < calc["tdee"]
    # Muscle-preserving protein ~ 2.0-2.2 g/kg for 82kg => ~164-182g
    assert 164 <= calc["target_protein_g"] <= 185
    # Healthy fat ~ 0.7-0.8 g/kg => ~55-68g
    assert 52 <= calc["target_fat_g"] <= 70
    assert calc["target_carbs_g"] >= 120

    # Save auto-calculated profile & complete onboarding
    put_res = client.put(
        "/api/profile",
        json={
            "current_weight_kg": 80.0,
            "weekly_loss_target_kg": 0.5,
            "manual_macros": False,
            "onboarding_completed": True,
        },
    )
    assert put_res.status_code == 200
    saved = put_res.json()
    assert saved["onboarding_completed"] is True
    assert saved["current_weight_kg"] == 80.0
    assert 160 <= saved["target_protein_g"] <= 180

    # Manual macro override
    manual_res = client.put(
        "/api/profile",
        json={
            "manual_macros": True,
            "target_calories": 2050,
            "target_protein_g": 180,
            "target_carbs_g": 200,
            "target_fat_g": 58,
        },
    )
    assert manual_res.status_code == 200
    m_prof = manual_res.json()
    assert m_prof["manual_macros"] is True
    assert m_prof["target_calories"] == 2050
    assert m_prof["target_protein_g"] == 180
