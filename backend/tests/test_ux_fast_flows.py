"""UX Renewal Wave 2 & 3 fast-flow backend helper tests: recent-foods, copy-meal & last-exercise-sets."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_two_users(tc: TestClient) -> tuple[dict[str, str], dict[str, str]]:
    adm = tc.post(
        "/api/auth/setup-admin",
        json={"username": "mustafa", "display_name": "Mustafa", "password": "AdminPass123!", "invite_code": "KALORI2026"},
    ).json()
    friend = tc.post(
        "/api/auth/register",
        json={"username": "elif", "display_name": "Elif", "password": "FriendPass123!", "invite_code": "KALORI2026"},
    ).json()
    return _auth_headers(adm["token"]), _auth_headers(friend["token"])


def test_recent_foods_ranking_last_grams_and_isolation(raw_client: TestClient) -> None:
    hdr_a, hdr_b = _setup_two_users(raw_client)
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    rice = next(
        f for f in raw_client.get("/api/foods", headers=hdr_a, params={"q": "Baldo Pirinç (Çiğ)"}).json()
        if f["name"] == "Baldo Pirinç (Çiğ)"
    )
    chicken = next(
        f for f in raw_client.get("/api/foods", headers=hdr_a, params={"q": "Tavuk Göğsü (Derisiz, Çiğ)"}).json()
        if f["name"] == "Tavuk Göğsü (Derisiz, Çiğ)"
    )

    # User A eats chicken twice (200g yesterday, 250g today) and rice once (120g today)
    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": yesterday, "meal_type": "ogle", "status": "eaten", "food_id": chicken["id"], "grams": 200, "state": "raw"},
    )
    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": today, "meal_type": "aksam", "status": "eaten", "food_id": chicken["id"], "grams": 250, "state": "cooked"},
    )
    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": today, "meal_type": "ogle", "status": "eaten", "food_id": rice["id"], "grams": 120, "state": "raw"},
    )

    rec_a = raw_client.get("/api/nutrition/recent-foods", headers=hdr_a, params={"limit": 10})
    assert rec_a.status_code == 200
    items = rec_a.json()
    assert len(items) == 2
    # Chicken has eat_count=2 so it ranks first, with most recent grams=250 & state='cooked'!
    assert items[0]["id"] == chicken["id"]
    assert items[0]["eat_count"] == 2
    assert items[0]["last_grams"] == 250.0
    assert items[0]["last_state"] == "cooked"
    assert items[1]["id"] == rice["id"]
    assert items[1]["eat_count"] == 1
    assert items[1]["last_grams"] == 120.0

    # User B sees ZERO of User A's recent foods!
    assert raw_client.get("/api/nutrition/recent-foods", headers=hdr_b).json() == []


def test_copy_meal_entries_and_isolation(raw_client: TestClient) -> None:
    hdr_a, hdr_b = _setup_two_users(raw_client)
    d1 = "2026-08-01"
    d2 = "2026-08-02"

    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": d1, "meal_type": "kahvalti", "status": "eaten", "custom_name": "Yumurta", "grams": 120, "calories": 180, "protein_g": 15, "carbs_g": 1, "fat_g": 12},
    )
    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": d1, "meal_type": "kahvalti", "status": "eaten", "custom_name": "Yulaf", "grams": 60, "calories": 220, "protein_g": 8, "carbs_g": 38, "fat_g": 4},
    )
    raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={"date": d1, "meal_type": "ogle", "status": "eaten", "custom_name": "Tavuk", "grams": 200, "calories": 230, "protein_g": 46, "carbs_g": 0, "fat_g": 4},
    )

    # Copy ONLY kahvalti from d1 -> d2
    cp = raw_client.post(
        "/api/nutrition/copy-meal",
        headers=hdr_a,
        json={"from_date": d1, "to_date": d2, "meal_type": "kahvalti", "status": "eaten"},
    )
    assert cp.status_code == 200
    assert cp.json() == {"copied_count": 2, "to_date": d2, "meal_type": "kahvalti"}

    day2 = raw_client.get("/api/nutrition/day", headers=hdr_a, params={"date": d2}).json()
    assert len(day2["entries"]) == 2
    assert all(e["meal_type"] == "kahvalti" and e["status"] == "eaten" for e in day2["entries"])

    # Empty source day returns copied_count=0
    cp_empty = raw_client.post(
        "/api/nutrition/copy-meal",
        headers=hdr_a,
        json={"from_date": "2026-01-01", "to_date": d2, "meal_type": "aksam", "status": "planned"},
    )
    assert cp_empty.status_code == 200
    assert cp_empty.json()["copied_count"] == 0

    # User B copying d1 kahvalti gets 0 (cannot copy User A's entries!)
    cp_b = raw_client.post(
        "/api/nutrition/copy-meal",
        headers=hdr_b,
        json={"from_date": d1, "to_date": d2, "meal_type": "kahvalti", "status": "eaten"},
    )
    assert cp_b.status_code == 200
    assert cp_b.json()["copied_count"] == 0


def test_last_exercise_sets_returns_latest_workout_and_isolates_users(raw_client: TestClient) -> None:
    hdr_a, hdr_b = _setup_two_users(raw_client)
    ex_list = raw_client.get("/api/exercises", headers=hdr_a).json()
    ex1 = ex_list[0]["id"]
    ex2 = ex_list[1]["id"]

    # Older workout (2026-07-01): ex1 = 75kg x 8, ex2 = 20kg x 12
    raw_client.post(
        "/api/workouts",
        headers=hdr_a,
        json={
            "date": "2026-07-01",
            "title": "Eski Push",
            "sets": [
                {"exercise_id": ex1, "set_number": 1, "weight_kg": 75.0, "reps": 8, "rpe": 8.0, "is_warmup": False},
                {"exercise_id": ex2, "set_number": 1, "weight_kg": 20.0, "reps": 12, "rpe": 8.0, "is_warmup": False},
            ],
            "cardio": [],
        },
    )
    # Newer workout (2026-07-08): ex1 = 80kg x 8 & 82.5kg x 6 (ex2 not performed)
    raw_client.post(
        "/api/workouts",
        headers=hdr_a,
        json={
            "date": "2026-07-08",
            "title": "Yeni Push",
            "sets": [
                {"exercise_id": ex1, "set_number": 1, "weight_kg": 80.0, "reps": 8, "rpe": 8.5, "is_warmup": False},
                {"exercise_id": ex1, "set_number": 2, "weight_kg": 82.5, "reps": 6, "rpe": 9.0, "is_warmup": False},
            ],
            "cardio": [],
        },
    )

    res_a = raw_client.get("/api/workouts/last-exercise-sets", headers=hdr_a)
    assert res_a.status_code == 200
    data = res_a.json()
    assert str(ex1) in data and str(ex2) in data
    # ex1 MUST return the 2026-07-08 sets (80kg & 82.5kg), NOT 2026-07-01 (75kg)!
    assert len(data[str(ex1)]) == 2
    assert data[str(ex1)][0]["weight_kg"] == 80.0 and data[str(ex1)][0]["reps"] == 8
    assert data[str(ex1)][1]["weight_kg"] == 82.5 and data[str(ex1)][1]["reps"] == 6
    # ex2 returns its most recent sets (2026-07-01: 20kg x 12)
    assert len(data[str(ex2)]) == 1
    assert data[str(ex2)][0]["weight_kg"] == 20.0 and data[str(ex2)][0]["reps"] == 12

    # User B sees empty dict!
    assert raw_client.get("/api/workouts/last-exercise-sets", headers=hdr_b).json() == {}
