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
