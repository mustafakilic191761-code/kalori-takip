"""Paket 2 tests: 3,000+ foods catalog seed, pastane/esnaf estimated servings, barcode/brand search & Open Food Facts API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.routers import foods as foods_router


def test_catalog_has_3000_plus_foods_and_esnaf_pastane_servings(client: TestClient) -> None:
    all_foods = client.get("/api/foods").json()
    assert len(all_foods) >= 3000, f"Beklenen >= 3000 besin, gelen: {len(all_foods)}"

    # Verify esnaf/pastane items exist with serving_label & is_estimated=True
    for term in ("ekler", "kır pidesi", "kokoreç", "baklava"):
        hits = client.get("/api/foods", params={"q": term}).json()
        assert len(hits) >= 1, f"'{term}' araması boş döndü!"
        assert any(
            bool(f.get("serving_label")) and float(f.get("serving_grams") or 0) > 0
            for f in hits
        ), f"'{term}' için serving_label/serving_grams eksik!"
        assert any(bool(f.get("is_estimated")) for f in hits), (
            f"'{term}' için is_estimated=True esnaf/pastane ürünü bulunamadı!"
        )


def test_barcode_brand_search_and_openfoodfacts_endpoints(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Create a custom food with barcode & brand -> searchable by BOTH barcode and brand
    c_res = client.post(
        "/api/foods",
        json={
            "name": "Özel Barkodlu Bar",
            "brand": "TestMarkaX",
            "barcode": "8690001234567",
            "calories_per_100g": 380,
            "protein_per_100g": 30,
            "carbs_per_100g": 40,
            "fat_per_100g": 10,
            "serving_label": "1 bar (50g)",
            "serving_grams": 50,
            "is_estimated": False,
        },
    )
    assert c_res.status_code == 201
    created = c_res.json()
    assert created["barcode"] == "8690001234567"
    assert created["serving_label"] == "1 bar (50g)"
    assert created["serving_grams"] == 50.0

    # Local barcode search via /api/foods?q= and /api/foods/barcode/{code}
    q_bc = client.get("/api/foods", params={"q": "8690001234567"}).json()
    assert len(q_bc) >= 1 and q_bc[0]["id"] == created["id"]

    q_br = client.get("/api/foods", params={"q": "testmarkax"}).json()
    assert any(f["id"] == created["id"] for f in q_br)

    bc_local = client.get("/api/foods/barcode/8690001234567")
    assert bc_local.status_code == 200
    assert bc_local.json()["id"] == created["id"]

    # 2. Mock Open Food Facts live barcode lookup -> saves permanently in DB!
    off_calls = {"n": 0}

    def fake_lookup(code: str):
        off_calls["n"] += 1
        if code == "8690504012345":
            return {
                "name": "Ülker Çikolatalı Gofret",
                "brand": "Ülker",
                "barcode": "8690504012345",
                "category": "Market",
                "calories_per_100g": 540.0,
                "protein_per_100g": 7.0,
                "carbs_per_100g": 56.0,
                "fat_per_100g": 31.0,
                "fiber_per_100g": 3.0,
                "sodium_mg_per_100g": 120.0,
                "serving_label": "1 paket (36g)",
                "serving_grams": 36.0,
                "source": "openfoodfacts",
                "is_estimated": False,
            }
        return None

    monkeypatch.setattr(foods_router, "lookup_openfoodfacts_barcode", fake_lookup)

    # First call hits Open Food Facts and persists to DB
    bc_off = client.get("/api/foods/barcode/8690504012345")
    assert bc_off.status_code == 200
    off_item = bc_off.json()
    assert off_item["brand"] == "Ülker"
    assert off_item["barcode"] == "8690504012345"
    assert off_item["serving_grams"] == 36.0
    assert off_item["source"] == "openfoodfacts"
    assert off_calls["n"] == 1

    # Second call hits local DB cache (does NOT call Open Food Facts again!)
    bc_cached = client.get("/api/foods/barcode/8690504012345")
    assert bc_cached.status_code == 200
    assert bc_cached.json()["id"] == off_item["id"]
    assert off_calls["n"] == 1

    # Missing barcode -> HTTP 404
    assert client.get("/api/foods/barcode/9999999999999").status_code == 404

    # 3. Mock Open Food Facts TR external-search + import-external
    monkeypatch.setattr(
        foods_router,
        "search_openfoodfacts_tr",
        lambda q, limit=15: [
            {
                "name": "Eti Lifalif Yulaf Bar",
                "brand": "Eti",
                "barcode": "8690526099991",
                "category": "Market",
                "calories_per_100g": 412.0,
                "protein_per_100g": 9.5,
                "carbs_per_100g": 62.0,
                "fat_per_100g": 13.0,
                "fiber_per_100g": 6.5,
                "sodium_mg_per_100g": 180.0,
                "serving_label": "1 bar (35g)",
                "serving_grams": 35.0,
                "source": "openfoodfacts",
                "is_estimated": False,
            }
        ],
    )
    ext = client.get("/api/foods/external-search", params={"q": "lifalif"})
    assert ext.status_code == 200
    cands = ext.json()
    assert len(cands) == 1
    assert cands[0]["barcode"] == "8690526099991"

    imp = client.post("/api/foods/import-external", json=cands[0])
    assert imp.status_code == 201
    imported = imp.json()
    assert imported["name"] == "Eti Lifalif Yulaf Bar"
    assert imported["barcode"] == "8690526099991"

    # Re-importing same barcode returns existing record (no duplicate!)
    imp2 = client.post("/api/foods/import-external", json=cands[0])
    assert imp2.status_code == 201
    assert imp2.json()["id"] == imported["id"]
