"""Tests for 220+ Turkish food catalog, Turkish normalization, raw<->cooked conversion, daily entries & templates."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_foods_catalog_count_and_turkish_search(client: TestClient) -> None:
    all_foods = client.get("/api/foods").json()
    assert len(all_foods) >= 220

    # Turkish character-insensitive search: "pirinc" finds "Baldo Pirinç"
    rice_res = client.get("/api/foods", params={"q": "baldo pirinc"}).json()
    assert any("Baldo Pirinç" in f["name"] for f in rice_res)

    # "tavuk gogsu" finds "Tavuk Göğsü"
    chicken_res = client.get("/api/foods", params={"q": "tavuk gogsu"}).json()
    assert any("Tavuk Göğsü" in f["name"] for f in chicken_res)

    # Market filter (BİM & Online Turkish sports brands)
    bim_foods = client.get("/api/foods", params={"market": "bim"}).json()
    assert len(bim_foods) >= 20
    assert all("bim" in f["market_tag"].lower() or "bİm" in f["market_tag"].lower() or f["market_tag"] == "BİM" for f in bim_foods)

    online_foods = client.get("/api/foods", params={"market": "Online"}).json()
    assert len(online_foods) >= 11
    brands_found = {f["brand"] for f in online_foods}
    for req_brand in ("Grizzone", "Proteinocean", "HIQ", "BigJoy", "Hardline"):
        assert req_brand in brands_found, f"Eksik sporcu markası: {req_brand}"
    cor = client.get("/api/foods", params={"q": "grizzone cream of rice"}).json()
    assert len(cor) >= 1 and cor[0]["unit_grams"] == 50.0 and cor[0]["calories_per_100g"] == 352.0

    # Custom food CRUD + favorite toggle
    created = client.post(
        "/api/foods",
        json={
            "name": "Özel Sporcu Ekmeği",
            "brand": "Fırın",
            "market_tag": "Genel",
            "category": "Ekmek & Hamur İşi",
            "calories_per_100g": 230,
            "protein_per_100g": 15.0,
            "carbs_per_100g": 34.0,
            "fat_per_100g": 3.5,
            "unit_name": None,
            "unit_grams": None,
        },
    )
    assert created.status_code == 201
    fid = created.json()["id"]
    assert created.json()["is_custom"] is True

    fav = client.post(f"/api/foods/{fid}/favorite").json()
    assert fav["is_favorite"] is True

    upd = client.put(f"/api/foods/{fid}", json={"calories_per_100g": 240}).json()
    assert upd["calories_per_100g"] == 240.0

    del_res = client.delete(f"/api/foods/{fid}")
    assert del_res.status_code == 200


def test_raw_vs_cooked_conversion_and_daily_workflow(client: TestClient) -> None:
    # Find Baldo Pirinç (raw, ratio 2.8) and Tavuk Göğsü (raw, ratio 0.75)
    rice = next(
        f for f in client.get("/api/foods", params={"q": "Baldo Pirinç (Çiğ)"}).json()
        if f["name"] == "Baldo Pirinç (Çiğ)"
    )
    chicken = next(
        f for f in client.get("/api/foods", params={"q": "Tavuk Göğsü (Derisiz, Çiğ)"}).json()
        if f["name"] == "Tavuk Göğsü (Derisiz, Çiğ)"
    )

    # 100g raw rice == 280g cooked rice (~356 kcal)
    e_raw = client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-05-10",
            "meal_type": "ogle",
            "status": "eaten",
            "food_id": rice["id"],
            "grams": 100,
            "state": "raw",
        },
    ).json()
    e_cooked = client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-05-10",
            "meal_type": "aksam",
            "status": "planned",
            "food_id": rice["id"],
            "grams": 280,
            "state": "cooked",
        },
    ).json()
    assert abs(e_raw["calories"] - e_cooked["calories"]) <= 1.0

    # 100g raw chicken == 75g cooked chicken (~114 kcal, ~23.1g protein)
    c_cooked = client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-05-10",
            "meal_type": "aksam",
            "status": "planned",
            "food_id": chicken["id"],
            "grams": 75,
            "state": "cooked",
        },
    ).json()
    assert abs(c_cooked["calories"] - 114.0) <= 1.0
    assert abs(c_cooked["protein_g"] - 23.1) <= 0.5

    # Patch planned -> eaten & change grams -> macros update automatically
    patched = client.patch(
        f"/api/nutrition/entries/{c_cooked['id']}",
        json={"status": "eaten", "grams": 150, "state": "cooked"},
    ).json()
    assert patched["status"] == "eaten"
    assert abs(patched["calories"] - 228.0) <= 1.5

    # Copy yesterday -> target_date 2026-05-11
    cp = client.post(
        "/api/nutrition/copy-yesterday",
        json={"target_date": "2026-05-11", "as_status": "planned"},
    ).json()
    assert cp["copied_count"] == 3

    # Daily metrics update
    m = client.put(
        "/api/nutrition/metrics",
        json={"date": "2026-05-10", "water_ml": 3200, "steps": 11500, "sleep_hours": 7.5, "salt_level": "normal"},
    ).json()
    assert m["water_ml"] == 3200
    assert m["steps"] == 11500

    # Meal template create + apply
    tpl = client.post(
        "/api/templates",
        json={
            "name": "Klasik Tavuk Pilav",
            "meal_type": "ogle",
            "items": [
                {"food_id": rice["id"], "grams": 100, "state": "raw"},
                {"food_id": chicken["id"], "grams": 200, "state": "raw"},
            ],
        },
    ).json()
    assert tpl["total_calories"] > 500
    assert tpl["total_protein_g"] > 50

    applied = client.post(
        f"/api/templates/{tpl['id']}/apply",
        json={"date": "2026-05-12", "status": "planned"},
    ).json()
    assert applied["added_count"] == 2
    day12 = client.get("/api/nutrition/day", params={"date": "2026-05-12"}).json()
    assert len(day12["entries"]) == 2
    assert day12["totals_planned"]["calories"] > 500
