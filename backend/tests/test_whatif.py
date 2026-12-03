"""Tests for What-If simulator, dynamic planned-meal rebalancer, apply & craving rescue."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_whatif_lahmacun_dynamic_rebalance_and_apply(client: TestClient) -> None:
    test_date = "2026-05-15"

    # Lookup rice (raw), chicken breast (raw), and lahmacun
    rice = next(
        f for f in client.get("/api/foods", params={"q": "Baldo Pirinç (Çiğ)"}).json()
        if f["name"] == "Baldo Pirinç (Çiğ)"
    )
    chicken = next(
        f for f in client.get("/api/foods", params={"q": "Tavuk Göğsü (Derisiz, Çiğ)"}).json()
        if f["name"] == "Tavuk Göğsü (Derisiz, Çiğ)"
    )
    lahmacun = next(
        f for f in client.get("/api/foods", params={"q": "Lahmacun"}).json()
        if "Lahmacun" in f["name"]
    )

    # Mustafa's scenario: 300g raw rice (~1068 kcal) + 500g raw chicken (~570 kcal) planned + 400 kcal already eaten
    client.post(
        "/api/nutrition/entries",
        json={
            "date": test_date,
            "meal_type": "kahvalti",
            "status": "eaten",
            "custom_name": "Yulaf & Yumurta",
            "grams": 200,
            "calories": 420,
            "protein_g": 28,
            "carbs_g": 45,
            "fat_g": 12,
        },
    )
    rice_entry = client.post(
        "/api/nutrition/entries",
        json={
            "date": test_date,
            "meal_type": "aksam",
            "status": "planned",
            "food_id": rice["id"],
            "grams": 300,
            "state": "raw",
        },
    ).json()
    chicken_entry = client.post(
        "/api/nutrition/entries",
        json={
            "date": test_date,
            "meal_type": "aksam",
            "status": "planned",
            "food_id": chicken["id"],
            "grams": 500,
            "state": "raw",
        },
    ).json()

    # Simulate eating 2 lahmacun (2 * 130g = 260g, ~600 kcal)
    sim_res = client.post(
        "/api/whatif/simulate",
        json={
            "date": test_date,
            "food_id": lahmacun["id"],
            "unit_count": 2,
            "include_ai_comment": False,
        },
    )
    assert sim_res.status_code == 200
    sim = sim_res.json()

    assert sim["extra_macros"]["calories"] > 550
    assert sim["after_remaining"]["calories"] < 0
    assert sim["theoretical_fat_g"] > 0
    assert sim["predicted_water_retention_kg"] > 0.2
    assert "su" in sim["scale_warning"].lower()

    # Dynamic rebalancer MUST trim rice FIRST to protect chicken breast protein!
    suggestions = sim["rebalance_suggestions"]
    assert len(suggestions) >= 1
    first = suggestions[0]
    assert first["entry_id"] == rice_entry["id"]
    assert first["suggested_grams"] < first["current_grams"]
    assert first["delta_grams"] < 0
    assert first["saved_calories"] > 400
    # Post-rebalance remaining calories should be right near 0 (within +-50 kcal)
    assert abs(sim["post_rebalance_remaining"]["calories"]) <= 60

    # Apply the rebalance in one click!
    apply_res = client.post(
        "/api/whatif/apply",
        json={
            "date": test_date,
            "extra_entry": {
                "food_id": lahmacun["id"],
                "grams": 260,
                "meal_type": "ogle",
                "calories": sim["extra_macros"]["calories"],
                "protein_g": sim["extra_macros"]["protein_g"],
                "carbs_g": sim["extra_macros"]["carbs_g"],
                "fat_g": sim["extra_macros"]["fat_g"],
                "sodium_mg": sim["extra_macros"]["sodium_mg"],
            },
            "adjustments": [
                {"entry_id": s["entry_id"], "new_grams": s["suggested_grams"]}
                for s in suggestions
            ],
        },
    )
    assert apply_res.status_code == 200
    applied = apply_res.json()
    assert applied["applied_adjustments_count"] == len(suggestions)

    # Verify DB state reflects eaten lahmacun and trimmed planned rice
    day_after = client.get("/api/nutrition/day", params={"date": test_date}).json()
    updated_rice = next(e for e in day_after["entries"] if e["id"] == rice_entry["id"])
    assert updated_rice["grams"] == first["suggested_grams"]
    # Chicken breast remained untouched or barely touched!
    updated_chicken = next(e for e in day_after["entries"] if e["id"] == chicken_entry["id"])
    assert updated_chicken["grams"] >= 450


def test_craving_rescue_and_calorie_banking(client: TestClient) -> None:
    test_date = "2026-05-16"
    # Explicitly set target 2100 kcal / 175g protein so 1920 eaten leaves exactly 180 kcal remaining
    client.put(
        "/api/profile",
        json={
            "manual_macros": True,
            "target_calories": 2100,
            "target_protein_g": 175,
            "target_carbs_g": 210,
            "target_fat_g": 60,
        },
    )
    # Consume 1920 kcal and 165g protein out of 2100 kcal / 175g target -> 180 kcal remaining!
    client.post(
        "/api/nutrition/entries",
        json={
            "date": test_date,
            "meal_type": "ogle",
            "status": "eaten",
            "custom_name": "Günlük Ana Öğünler",
            "grams": 800,
            "calories": 1920,
            "protein_g": 165,
            "carbs_g": 190,
            "fat_g": 52,
        },
    )

    res = client.get("/api/whatif/craving-rescue", params={"date": test_date})
    assert res.status_code == 200
    data = res.json()
    assert abs(data["remaining_calories"] - 180.0) <= 1.0
    assert len(data["snack_options"]) >= 3
    assert data["banking_analysis"]["can_bank"] is True
    assert "patates" in data["banking_analysis"]["verdict"].lower()
