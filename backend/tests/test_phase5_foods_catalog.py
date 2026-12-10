"""Faz 5 tests: expanded Turkish food catalog (500+ items), schema/Atwater validation & seed idempotency."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import get_conn
from app.seed_foods import SEED_FOODS, get_merged_seed_catalog, seed_foods


def test_seed_foods_catalog_size_and_no_duplicates() -> None:
    # Original catalog had 409 items; Faz 5 adds 80+ new items (505 total).
    assert len(SEED_FOODS) >= 490, f"Expected >= 490 seeded foods, got {len(SEED_FOODS)}"
    names = [item[0] for item in SEED_FOODS]
    assert len(names) == len(set(names)), "Duplicate food names found in SEED_FOODS"


def test_seed_foods_schema_and_atwater_consistency() -> None:
    for item in SEED_FOODS:
        assert len(item) == 15, f"Invalid tuple length for {item[0]}: {len(item)}"
        (
            name,
            brand,
            market_tag,
            category,
            cal,
            pro,
            carb,
            fat,
            fiber,
            sodium_mg,
            default_state,
            cooked_ratio,
            unit_name,
            unit_grams,
            is_fav,
        ) = item
        assert isinstance(name, str) and name.strip()
        assert isinstance(brand, str) and brand.strip()
        assert isinstance(market_tag, str) and market_tag.strip()
        assert isinstance(category, str) and category.strip()
        assert cal >= 0 and pro >= 0 and carb >= 0 and fat >= 0 and fiber >= 0 and sodium_mg >= 0
        assert default_state in ("raw", "cooked")
        assert cooked_ratio > 0.1
        assert isinstance(unit_name, str) and unit_name.strip()
        assert unit_grams > 0
        assert is_fav in (0, 1)

        atwater = pro * 4 + carb * 4 + fat * 9
        net_atwater = pro * 4 + max(0.0, carb - fiber) * 4 + fiber * 2 + fat * 9
        eu_atwater = atwater + fiber * 2
        if cal >= 50:
            best_diff = min(abs(cal - atwater), abs(cal - net_atwater), abs(cal - eu_atwater))
            assert best_diff <= max(65.0, cal * 0.25), (
                f"Atwater macro mismatch for {name}: cal={cal} vs atwater={atwater:.1f}"
            )


def test_seed_foods_idempotent_and_preserves_custom_foods(client: TestClient) -> None:
    # Add a custom user food first to ensure seed_foods never touches is_custom=1 rows.
    created = client.post(
        "/api/foods",
        json={
            "name": "Kullanıcı Özel Fit Bar",
            "brand": "Ev",
            "market_tag": "Genel",
            "category": "Supplement",
            "calories_per_100g": 320,
            "protein_per_100g": 24.0,
            "carbs_per_100g": 36.0,
            "fat_per_100g": 9.0,
            "unit_name": "adet",
            "unit_grams": 50,
        },
    )
    assert created.status_code == 201
    custom_id = created.json()["id"]

    with get_conn() as conn:
        initial_rows = conn.execute(
            "SELECT id, name FROM foods WHERE is_custom = 0 ORDER BY id ASC"
        ).fetchall()
        initial_count = len(initial_rows)
        assert initial_count == len(get_merged_seed_catalog())
        assert initial_count >= len(SEED_FOODS)

        # Call seed_foods twice back-to-back
        count_first = seed_foods(conn)
        count_second = seed_foods(conn)

        after_rows = conn.execute(
            "SELECT id, name FROM foods WHERE is_custom = 0 ORDER BY id ASC"
        ).fetchall()
        custom_row = conn.execute(
            "SELECT id, name, is_custom FROM foods WHERE id = ?", (custom_id,)
        ).fetchone()

    assert count_first == initial_count
    assert count_second == initial_count
    assert len(after_rows) == initial_count
    assert [(r["id"], r["name"]) for r in after_rows] == [(r["id"], r["name"]) for r in initial_rows]
    assert len({r["name"] for r in after_rows}) == initial_count
    assert custom_row is not None and custom_row["is_custom"] == 1


def test_phase5_new_categories_searchable_via_api(client: TestClient) -> None:
    all_foods = client.get("/api/foods").json()
    assert len(all_foods) == len(get_merged_seed_catalog())
    assert len(all_foods) >= len(SEED_FOODS)

    # Spot-check each of the 4 Faz 5 groups via Turkish-normalized search
    queries_and_expected = [
        ("islak hamburger", "Islak Hamburger"),
        ("izmir kumru", "İzmir Kumru"),
        ("imam bayildi", "İmam Bayıldı"),
        ("hunkar begendi", "Hünkar Beğendi"),
        ("flat white", "Flat White"),
        ("matcha latte", "Matcha Latte"),
        ("sok mis", "ŞOK Mis"),
    ]
    for query, expected_sub in queries_and_expected:
        res = client.get("/api/foods", params={"q": query}).json()
        assert any(expected_sub in f["name"] for f in res), (
            f"Expected '{expected_sub}' in search results for '{query}'"
        )
