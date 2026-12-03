"""Exercises, workouts, sets/cardio, exercise history & AI physiological analysis endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db import get_conn
from app.schemas import ExerciseCreate, WorkoutCreate
from app.services.ai_coach import analyze_workout_with_ai
from app.services.workout_service import (
    create_exercise,
    create_workout,
    get_exercise_history,
    get_workout_detail,
    list_exercises,
    list_workouts,
    update_workout,
)

router = APIRouter(prefix="/api", tags=["workouts"])


@router.get("/exercises")
def get_exercises(
    q: str = Query(default=""),
    muscle_group: str = Query(default=""),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_exercises(conn, q=q, muscle_group=muscle_group)


@router.post("/exercises", status_code=201)
def post_exercise(payload: ExerciseCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return create_exercise(conn, payload.name, payload.muscle_group, payload.equipment or "Serbest Ağırlık")


@router.get("/workouts")
def get_workouts(days: int = Query(default=60, ge=1, le=730)) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_workouts(conn, days=days)


@router.get("/workouts/exercise-history/{exercise_id}")
def workout_exercise_history(
    exercise_id: int,
    days: int = Query(default=90, ge=1, le=730),
) -> dict[str, Any]:
    with get_conn() as conn:
        return get_exercise_history(conn, exercise_id, days=days)


@router.get("/workouts/{workout_id}")
def get_workout(workout_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        return get_workout_detail(conn, workout_id)


@router.post("/workouts", status_code=201)
def post_workout(payload: WorkoutCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return create_workout(conn, payload.model_dump())


@router.put("/workouts/{workout_id}")
def put_workout(workout_id: int, payload: WorkoutCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return update_workout(conn, workout_id, payload.model_dump())


@router.delete("/workouts/{workout_id}")
def delete_workout(workout_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM workouts WHERE id = ?", (workout_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Antrenman bulunamadı (id={workout_id}).")
        conn.execute("DELETE FROM workouts WHERE id = ?", (workout_id,))
    return {"status": "deleted", "id": workout_id}


@router.post("/workouts/{workout_id}/analyze")
def analyze_workout(workout_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        return analyze_workout_with_ai(conn, workout_id)
