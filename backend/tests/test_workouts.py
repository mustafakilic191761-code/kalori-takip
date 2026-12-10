"""Tests for 55+ exercises, detailed workout logging, 1w/2w comparisons, pre-workout fuel & AI analysis."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_exercises_workouts_comparisons_and_pre_workout_fuel(
    client: TestClient, monkeypatch
) -> None:
    # Ensure offline fast deterministic analysis in unit tests
    from app.services import ai_coach

    monkeypatch.setattr(ai_coach, "_call_llm", lambda *args, **kwargs: (None, "offline-rag", "mock_offline"))

    # 1. Exercise catalog >= 55 + Turkish/English search + custom exercise
    exercises = client.get("/api/exercises").json()
    assert len(exercises) >= 55

    bench_hits = client.get("/api/exercises", params={"q": "bench press"}).json()
    assert len(bench_hits) >= 1
    bench_id = bench_hits[0]["id"]

    custom_ex = client.post(
        "/api/exercises",
        json={"name": "Özel Göğüs Makinesi", "muscle_group": "Göğüs", "equipment": "Makine"},
    )
    assert custom_ex.status_code == 201

    # 2. Log workout 2 weeks ago (2026-05-01): Bench 80kg x 8 (3 sets)
    w_2w = client.post(
        "/api/workouts",
        json={
            "date": "2026-05-01",
            "start_time": "17:30",
            "title": "Push A (2h önce)",
            "duration_min": 65,
            "energy_score": 4,
            "sleep_hours": 8.0,
            "sets": [
                {"exercise_id": bench_id, "set_number": 1, "weight_kg": 60, "reps": 10, "is_warmup": True},
                {"exercise_id": bench_id, "set_number": 2, "weight_kg": 80, "reps": 8, "rpe": 8.0, "is_warmup": False},
                {"exercise_id": bench_id, "set_number": 3, "weight_kg": 80, "reps": 8, "rpe": 8.5, "is_warmup": False},
            ],
            "cardio": [{"cardio_type": "Eğimli Yürüyüş", "duration_min": 25, "fasted": True, "kcal_est": 220}],
        },
    ).json()
    assert w_2w["total_volume"] == 1280.0

    # 3. Log workout 1 week ago (2026-05-08): Bench 82.5kg x 8 (2 sets)
    client.post(
        "/api/workouts",
        json={
            "date": "2026-05-08",
            "start_time": "17:30",
            "title": "Push A (1h önce)",
            "duration_min": 60,
            "energy_score": 4,
            "sleep_hours": 7.5,
            "sets": [
                {"exercise_id": bench_id, "set_number": 1, "weight_kg": 82.5, "reps": 8, "rpe": 8.5, "is_warmup": False},
                {"exercise_id": bench_id, "set_number": 2, "weight_kg": 82.5, "reps": 7, "rpe": 9.0, "is_warmup": False},
            ],
            "cardio": [],
        },
    )

    # 4. Log today's pre-workout meals (before 17:30) AND a post-workout meal (after 17:30)
    client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-05-15",
            "meal_type": "ogle",
            "status": "eaten",
            "custom_name": "Az Pirinç Tavuk",
            "grams": 200,
            "calories": 320,
            "protein_g": 35,
            "carbs_g": 38,
            "fat_g": 4,
            "sodium_mg": 350,
            "logged_at": "13:00",
        },
    )
    client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-05-15",
            "meal_type": "aksam",
            "status": "eaten",
            "custom_name": "Antrenman Sonrası Büyük Öğün",
            "grams": 400,
            "calories": 800,
            "protein_g": 60,
            "carbs_g": 110,
            "fat_g": 12,
            "sodium_mg": 900,
            "logged_at": "20:00",
        },
    )

    # 5. Today's workout (2026-05-15): slight drop to 80kg x 7 on low carbs & 5.5h sleep
    w_today = client.post(
        "/api/workouts",
        json={
            "date": "2026-05-15",
            "start_time": "17:30",
            "title": "Push A (Bugün)",
            "duration_min": 60,
            "energy_score": 2,
            "sleep_hours": 5.5,
            "sets": [
                {"exercise_id": bench_id, "set_number": 1, "weight_kg": 80.0, "reps": 7, "rpe": 9.0, "is_warmup": False},
                {"exercise_id": bench_id, "set_number": 2, "weight_kg": 80.0, "reps": 6, "rpe": 9.5, "is_warmup": False},
            ],
            "cardio": [{"cardio_type": "Eğimli Yürüyüş", "duration_min": 20, "fasted": False}],
        },
    ).json()

    # Pre-workout fuel MUST only count the 13:00 meal (38g carbs), NOT the 20:00 post-workout meal!
    pw = w_today["pre_workout_nutrition"]
    assert pw["calories"] == 320.0
    assert pw["carbs_g"] == 38.0
    assert pw["entry_count"] == 1

    # 1-week & 2-week comparisons MUST be computed!
    comp = w_today["comparisons"][0]
    assert comp["exercise_id"] == bench_id
    assert comp["vs_1w_ago"] is not None
    assert comp["vs_1w_ago"]["weight_diff_kg"] == -2.5
    assert comp["vs_2w_ago"] is not None
    assert comp["vs_2w_ago"]["weight_diff_kg"] == 0.0
    assert comp["vs_2w_ago"]["reps_diff"] < 0

    # Exercise history endpoint
    hist = client.get(f"/api/workouts/exercise-history/{bench_id}").json()
    assert hist["pr_weight_kg"] == 82.5
    assert len(hist["history"]) == 3
    assert hist["vs_1w_ago"]["weight_diff_kg"] == -2.5

    # Physiological AI analysis endpoint (mentions low carbs & short sleep)
    analysis = client.post(f"/api/workouts/{w_today['id']}/analyze").json()
    assert analysis["workout_id"] == w_today["id"]
    assert "karbonhidrat" in analysis["analysis"].lower()
    assert "uyku" in analysis["analysis"].lower()

    # Update & delete workout
    upd = client.put(
        f"/api/workouts/{w_today['id']}",
        json={
            "date": "2026-05-15",
            "start_time": "17:30",
            "title": "Push A Güncel",
            "duration_min": 70,
            "energy_score": 3,
            "sets": [
                {"exercise_id": bench_id, "set_number": 1, "weight_kg": 80.0, "reps": 8, "is_warmup": False},
            ],
            "cardio": [],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Push A Güncel"

    assert client.delete(f"/api/workouts/{w_today['id']}").status_code == 200


def test_update_workout_add_exercises_sets_cardio_and_isolation(raw_client: TestClient) -> None:
    adm = raw_client.post(
        "/api/auth/setup-admin",
        json={"username": "mustafa", "display_name": "Mustafa", "password": "AdminPass123!", "invite_code": "KALORI2026"},
    ).json()
    friend = raw_client.post(
        "/api/auth/register",
        json={"username": "elif", "display_name": "Elif", "password": "FriendPass123!", "invite_code": "KALORI2026"},
    ).json()
    hdr_a = {"Authorization": f"Bearer {adm['token']}"}
    hdr_b = {"Authorization": f"Bearer {friend['token']}"}

    ex_list = raw_client.get("/api/exercises", headers=hdr_a).json()
    ex1 = ex_list[0]["id"]
    ex2 = ex_list[1]["id"]

    # Create initial workout with 1 exercise & 1 set
    created = raw_client.post(
        "/api/workouts",
        headers=hdr_a,
        json={
            "date": "2026-07-10",
            "start_time": "18:00",
            "title": "Push Günü",
            "duration_min": 45,
            "energy_score": 4,
            "sets": [
                {"exercise_id": ex1, "set_number": 1, "weight_kg": 80.0, "reps": 8, "rpe": 8.0, "is_warmup": False},
            ],
            "cardio": [],
        },
    ).json()
    wid = created["id"]
    assert len(created["sets"]) == 1
    assert len(created["cardio"]) == 0

    # Update workout via PUT: preserve existing set + append a 2nd set, a 2nd exercise, and cardio
    upd = raw_client.put(
        f"/api/workouts/{wid}",
        headers=hdr_a,
        json={
            "date": "2026-07-10",
            "start_time": "18:00",
            "title": "Push Günü (+Ek Hareket)",
            "duration_min": 65,
            "energy_score": 4,
            "notes": "Sonradan hareket eklendi",
            "sets": [
                {"exercise_id": ex1, "set_number": 1, "weight_kg": 80.0, "reps": 8, "rpe": 8.0, "is_warmup": False},
                {"exercise_id": ex1, "set_number": 2, "weight_kg": 82.5, "reps": 6, "rpe": 9.0, "is_warmup": False},
                {"exercise_id": ex2, "set_number": 1, "weight_kg": 25.0, "reps": 12, "rpe": 8.5, "is_warmup": False},
            ],
            "cardio": [
                {"cardio_type": "Eğimli Yürüyüş", "duration_min": 20, "fasted": False, "kcal_est": 180},
            ],
        },
    )
    assert upd.status_code == 200
    body = upd.json()
    assert body["title"] == "Push Günü (+Ek Hareket)"
    assert len(body["sets"]) == 3
    assert body["sets"][0]["weight_kg"] == 80.0 and body["sets"][0]["reps"] == 8
    assert body["sets"][1]["weight_kg"] == 82.5 and body["sets"][2]["exercise_id"] == ex2
    assert len(body["cardio"]) == 1 and body["cardio"][0]["duration_min"] == 20

    # Re-fetch detail to confirm DB persistence
    fetched = raw_client.get(f"/api/workouts/{wid}", headers=hdr_a).json()
    assert len(fetched["sets"]) == 3
    assert len(fetched["cardio"]) == 1

    # Cross-user PUT on User A's workout MUST return 404!
    cross = raw_client.put(
        f"/api/workouts/{wid}",
        headers=hdr_b,
        json={"date": "2026-07-10", "title": "Hack", "sets": [], "cardio": []},
    )
    assert cross.status_code == 404
