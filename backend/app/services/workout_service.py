"""Per-user detailed workout, set/rep/RPE tracking, Epley 1RM, 1w/2w comparisons & pre-workout fuel."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException

from app.services.nutrition_service import get_profile_dict
from app.services.weight_service import get_weight_analytics
from app.utils import matches_tr_query, normalize_tr, now_iso, r1, r2


def epley_1rm(weight_kg: float, reps: int) -> float:
    """Epley estimated 1RM formula."""
    if weight_kg <= 0 or reps <= 0:
        return 0.0
    if reps == 1:
        return r1(weight_kg)
    return r1(weight_kg * (1.0 + reps / 30.0))


def list_exercises(
    conn: Any, user_id: int, q: str = "", muscle_group: str = ""
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM exercises
        WHERE user_id IS NULL OR user_id = ?
        ORDER BY muscle_group ASC, name ASC
        """,
        (user_id,),
    ).fetchall()
    mg_norm = normalize_tr(muscle_group)
    out = []
    for r in rows:
        if mg_norm and mg_norm not in normalize_tr(r["muscle_group"]):
            continue
        if q and not matches_tr_query([r["name"], r["muscle_group"], r["equipment"], r["search_norm"]], q):
            continue
        out.append(
            {
                "id": r["id"],
                "name": r["name"],
                "muscle_group": r["muscle_group"],
                "equipment": r["equipment"],
                "is_custom": bool(r["is_custom"]),
            }
        )
    return out


def create_exercise(
    conn: Any, user_id: int, name: str, muscle_group: str, equipment: str = "Serbest Ağırlık"
) -> dict[str, Any]:
    clean_name = name.strip()
    search_norm = normalize_tr(f"{clean_name} {muscle_group} {equipment}")
    cur = conn.execute(
        """
        INSERT INTO exercises (user_id, name, muscle_group, equipment, is_custom, search_norm, created_at)
        VALUES (?, ?, ?, ?, 1, ?, ?)
        """,
        (user_id, clean_name, muscle_group.strip(), equipment.strip(), search_norm, now_iso()),
    )
    r = conn.execute("SELECT * FROM exercises WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {
        "id": r["id"],
        "name": r["name"],
        "muscle_group": r["muscle_group"],
        "equipment": r["equipment"],
        "is_custom": bool(r["is_custom"]),
    }


def _resolve_exercise(
    conn: Any, user_id: int, exercise_id: int | None, exercise_name: str | None
) -> tuple[int, str]:
    if exercise_id is not None:
        row = conn.execute(
            "SELECT id, name FROM exercises WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
            (exercise_id, user_id),
        ).fetchone()
        if row is not None:
            return int(row["id"]), str(row["name"])
    if exercise_name:
        norm = normalize_tr(exercise_name)
        rows = conn.execute(
            "SELECT id, name FROM exercises WHERE user_id IS NULL OR user_id = ?",
            (user_id,),
        ).fetchall()
        for r in rows:
            if normalize_tr(r["name"]) == norm:
                return int(r["id"]), str(r["name"])
        created = create_exercise(conn, user_id, exercise_name.strip(), "Diğer", "Serbest Ağırlık")
        return int(created["id"]), str(created["name"])
    raise HTTPException(status_code=400, detail="Her set için geçerli exercise_id veya exercise_name gereklidir.")


def create_workout(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    now = now_iso()
    cur = conn.execute(
        """
        INSERT INTO workouts (user_id, date, start_time, title, duration_min, energy_score, sleep_hours, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            payload["date"],
            payload.get("start_time") or "17:30",
            payload.get("title") or "Antrenman",
            int(payload.get("duration_min") or 60),
            payload.get("energy_score"),
            payload.get("sleep_hours"),
            payload.get("notes") or "",
            now,
        ),
    )
    workout_id = cur.lastrowid
    _insert_sets_and_cardio(conn, user_id, workout_id, payload.get("sets", []), payload.get("cardio", []))
    return get_workout_detail(conn, user_id, workout_id)


def update_workout(conn: Any, user_id: int, workout_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    existing = conn.execute(
        "SELECT id FROM workouts WHERE id = ? AND user_id = ?", (workout_id, user_id)
    ).fetchone()
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Antrenman bulunamadı (id={workout_id}).")

    conn.execute(
        """
        UPDATE workouts
        SET date = ?, start_time = ?, title = ?, duration_min = ?,
            energy_score = ?, sleep_hours = ?, notes = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            payload["date"],
            payload.get("start_time") or "17:30",
            payload.get("title") or "Antrenman",
            int(payload.get("duration_min") or 60),
            payload.get("energy_score"),
            payload.get("sleep_hours"),
            payload.get("notes") or "",
            workout_id,
            user_id,
        ),
    )
    conn.execute("DELETE FROM workout_sets WHERE workout_id = ?", (workout_id,))
    conn.execute("DELETE FROM cardio_logs WHERE workout_id = ?", (workout_id,))
    _insert_sets_and_cardio(conn, user_id, workout_id, payload.get("sets", []), payload.get("cardio", []))
    return get_workout_detail(conn, user_id, workout_id)


def _insert_sets_and_cardio(
    conn: Any,
    user_id: int,
    workout_id: int,
    sets: list[dict[str, Any]],
    cardio: list[dict[str, Any]],
) -> None:
    for idx, s in enumerate(sets, start=1):
        ex_id, ex_name = _resolve_exercise(conn, user_id, s.get("exercise_id"), s.get("exercise_name"))
        conn.execute(
            """
            INSERT INTO workout_sets (
                workout_id, exercise_id, exercise_name, set_number,
                weight_kg, reps, rpe, is_warmup, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workout_id,
                ex_id,
                ex_name,
                int(s.get("set_number") or idx),
                r2(s.get("weight_kg", 0.0)),
                int(s.get("reps", 0)),
                s.get("rpe"),
                1 if s.get("is_warmup") else 0,
                s.get("notes") or "",
            ),
        )
    for c in cardio:
        conn.execute(
            """
            INSERT INTO cardio_logs (
                workout_id, cardio_type, duration_min, fasted, distance_km, kcal_est, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workout_id,
                c.get("cardio_type") or "Eğimli Yürüyüş",
                int(c.get("duration_min", 20)),
                1 if c.get("fasted") else 0,
                c.get("distance_km"),
                c.get("kcal_est"),
                c.get("notes") or "",
            ),
        )


def list_workouts(
    conn: Any, user_id: int, days: int = 60, strict_window: bool = False
) -> list[dict[str, Any]]:
    cutoff = (date.today() - timedelta(days=max(days, 1))).isoformat()
    rows = conn.execute(
        """
        SELECT * FROM workouts
        WHERE user_id = ? AND date >= ?
        ORDER BY date DESC, start_time DESC, id DESC
        """,
        (user_id, cutoff),
    ).fetchall()
    if not rows and not strict_window and days >= 60:
        rows = conn.execute(
            "SELECT * FROM workouts WHERE user_id = ? ORDER BY date DESC, start_time DESC, id DESC LIMIT 100",
            (user_id,),
        ).fetchall()

    out: list[dict[str, Any]] = []
    for w in rows:
        sets = conn.execute(
            "SELECT * FROM workout_sets WHERE workout_id = ? ORDER BY id ASC", (w["id"],)
        ).fetchall()
        cardio = conn.execute(
            "SELECT * FROM cardio_logs WHERE workout_id = ?", (w["id"],)
        ).fetchall()
        working_sets = [s for s in sets if not s["is_warmup"]]
        volume = sum(float(s["weight_kg"]) * int(s["reps"]) for s in working_sets)
        ex_names = list(dict.fromkeys(s["exercise_name"] for s in sets))
        cardio_min = sum(int(c["duration_min"] or 0) for c in cardio)
        out.append(
            {
                "id": w["id"],
                "date": w["date"],
                "start_time": w["start_time"],
                "title": w["title"],
                "duration_min": w["duration_min"],
                "energy_score": w["energy_score"],
                "sleep_hours": w["sleep_hours"],
                "notes": w["notes"] or "",
                "total_sets": len(sets),
                "working_sets": len(working_sets),
                "total_volume": r1(volume),
                "total_cardio_min": cardio_min,
                "cardio_minutes": cardio_min,
                "exercise_count": len(ex_names),
                "exercise_names": ex_names,
            }
        )
    return out


def _parse_time_to_minutes(time_str: str | None) -> int | None:
    """Parse '9:30', '09:30', or ISO '2026-12-03T18:30:00+03:00' cleanly into minutes since midnight."""
    s = (time_str or "").strip()
    if not s:
        return None
    m_iso = re.search(r"[T\s](\d{1,2}):(\d{2})", s)
    if m_iso:
        h, mn = int(m_iso.group(1)), int(m_iso.group(2))
        if 0 <= h <= 23 and 0 <= mn <= 59:
            return h * 60 + mn
    m_hm = re.match(r"^(\d{1,2}):(\d{2})", s)
    if m_hm:
        h, mn = int(m_hm.group(1)), int(m_hm.group(2))
        if 0 <= h <= 23 and 0 <= mn <= 59:
            return h * 60 + mn
    return None


def _is_before_workout(entry: dict[str, Any], start_time: str) -> bool:
    """Determine whether an eaten entry occurred before workout start_time using integer minutes."""
    st_min = _parse_time_to_minutes(start_time)
    if st_min is None:
        st_min = 17 * 60 + 30
    logged_min = _parse_time_to_minutes(entry.get("logged_at"))
    if logged_min is not None:
        return logged_min <= st_min

    mt = entry.get("meal_type") or ""
    if mt in ("antrenman_sonrasi",):
        return False
    if mt in ("kahvalti", "antrenman_oncesi"):
        return True
    hour = st_min // 60
    if mt == "ogle":
        return hour >= 12
    if mt == "ara_ogun":
        return hour >= 15
    if mt == "aksam":
        return hour >= 20
    return True


def collect_pre_workout_physiology(
    conn: Any, user_id: int, workout_row: dict[str, Any]
) -> dict[str, Any]:
    """Gather user's pre-workout fuel + sleep + 3-day calorie deficit + 14-day weight change."""
    w_date = workout_row["date"]
    start_time = workout_row["start_time"] or "17:30"
    profile = get_profile_dict(conn, user_id)

    entry_rows = conn.execute(
        "SELECT * FROM nutrition_entries WHERE user_id = ? AND date = ? AND status = 'eaten' ORDER BY id ASC",
        (user_id, w_date),
    ).fetchall()
    pre_entries = [dict(r) for r in entry_rows if _is_before_workout(dict(r), start_time)]

    pre_cal = r1(sum(float(e["calories"]) for e in pre_entries))
    pre_pro = r1(sum(float(e["protein_g"]) for e in pre_entries))
    pre_carb = r1(sum(float(e["carbs_g"]) for e in pre_entries))
    pre_fat = r1(sum(float(e["fat_g"]) for e in pre_entries))
    pre_sodium = r1(sum(float(e["sodium_mg"]) for e in pre_entries))

    m_row = conn.execute(
        "SELECT * FROM daily_metrics WHERE user_id = ? AND date = ?", (user_id, w_date)
    ).fetchone()
    sleep_hours = workout_row["sleep_hours"]
    if sleep_hours is None and m_row is not None:
        sleep_hours = m_row["sleep_hours"]
    water_ml = int(m_row["water_ml"]) if m_row and m_row["water_ml"] is not None else 0

    dt = date.fromisoformat(w_date)
    prev_dates = [(dt - timedelta(days=k)).isoformat() for k in (1, 2, 3)]
    placeholders = ",".join("?" for _ in prev_dates)
    d3_rows = conn.execute(
        f"""
        SELECT date, SUM(calories) AS kcal, SUM(carbs_g) AS carbs
        FROM nutrition_entries
        WHERE user_id = ? AND date IN ({placeholders}) AND status = 'eaten'
        GROUP BY date
        HAVING SUM(calories) >= 600
        """,
        [user_id, *prev_dates],
    ).fetchall()
    tdee = float(profile["tdee"] or 2600)
    if d3_rows:
        avg_3d_kcal = r1(sum(float(r["kcal"]) for r in d3_rows) / len(d3_rows))
        avg_3d_deficit = r1(tdee - avg_3d_kcal)
    else:
        avg_3d_kcal = None
        avg_3d_deficit = None

    weight_info = get_weight_analytics(conn, user_id, days=30, as_of_date=w_date)

    meal_items = [
        {
            "id": e["id"],
            "meal_type": e["meal_type"],
            "food_name": e["food_name"],
            "grams": r1(e["grams"]),
            "calories": r1(e["calories"]),
            "carbs_g": r1(e["carbs_g"]),
            "protein_g": r1(e["protein_g"]),
            "sodium_mg": r1(e["sodium_mg"]),
            "logged_at": e["logged_at"],
        }
        for e in pre_entries
    ]

    return {
        "workout_date": w_date,
        "start_time": start_time,
        "calories": pre_cal,
        "protein_g": pre_pro,
        "carbs_g": pre_carb,
        "fat_g": pre_fat,
        "sodium_mg": pre_sodium,
        "entry_count": len(meal_items),
        "items": meal_items,
        "total_calories": pre_cal,
        "total_protein_g": pre_pro,
        "total_carbs_g": pre_carb,
        "total_fat_g": pre_fat,
        "total_sodium_mg": pre_sodium,
        "meals": meal_items,
        "sleep_hours": sleep_hours,
        "water_ml": water_ml,
        "last_3d_avg_calories": avg_3d_kcal,
        "last_3d_avg_deficit_kcal": avg_3d_deficit,
        "weight_change_14d_kg": weight_info.get("change_14d_kg"),
    }


def _summarize_exercise_session(sets: list[dict[str, Any]]) -> dict[str, Any]:
    working = [s for s in sets if not s["is_warmup"]]
    used = working if working else sets
    top_weight = max((float(s["weight_kg"]) for s in used), default=0.0)
    best_1rm = max((epley_1rm(float(s["weight_kg"]), int(s["reps"])) for s in used), default=0.0)
    total_vol = sum(float(s["weight_kg"]) * int(s["reps"]) for s in used)
    total_reps = sum(int(s["reps"]) for s in used)
    sets_text = ", ".join(
        f"{s['weight_kg']:g}kg×{s['reps']}" + (f" @RPE{s['rpe']:g}" if s.get("rpe") else "")
        for s in used
    )
    return {
        "top_weight_kg": r2(top_weight),
        "best_est_1rm": r1(best_1rm),
        "total_volume": r1(total_vol),
        "total_reps": int(total_reps),
        "sets_text": sets_text,
    }


def _compare_sessions(cur: dict[str, Any], prior: dict[str, Any] | None) -> dict[str, Any] | None:
    if prior is None:
        return None
    w_diff = r2(cur["top_weight_kg"] - prior["top_weight_kg"])
    rm_diff = r1(cur["best_est_1rm"] - prior["best_est_1rm"])
    reps_diff = int(cur["total_reps"] - prior["total_reps"])
    vol_diff = r1(cur["total_volume"] - prior["total_volume"])
    vol_pct = (
        r1((vol_diff / prior["total_volume"]) * 100.0)
        if prior["total_volume"] > 0
        else 0.0
    )
    return {
        "date": prior["date"],
        "prior_date": prior["date"],
        "prior_workout_id": prior["workout_id"],
        "prev_top_weight_kg": prior["top_weight_kg"],
        "prior_top_weight_kg": prior["top_weight_kg"],
        "prior_best_est_1rm": prior["best_est_1rm"],
        "prev_volume": prior["total_volume"],
        "prior_total_volume": prior["total_volume"],
        "prior_sets_text": prior["sets_text"],
        "weight_diff_kg": w_diff,
        "est_1rm_diff": rm_diff,
        "reps_diff": reps_diff,
        "volume_diff": vol_diff,
        "volume_diff_pct": vol_pct,
    }


def _find_closest_prior_session(
    sessions: list[dict[str, Any]],
    ref_date: date,
    target_days: int,
    min_days: int,
    max_days: int,
) -> dict[str, Any] | None:
    best = None
    best_err = 999
    for sess in sessions:
        s_dt = date.fromisoformat(sess["date"])
        diff = (ref_date - s_dt).days
        if min_days <= diff <= max_days:
            err = abs(diff - target_days)
            if err < best_err:
                best_err = err
                best = sess
    return best


def _load_exercise_sessions(
    conn: Any,
    user_id: int,
    exercise_id: int,
    up_to_date: str | None = None,
    exclude_workout_id: int | None = None,
) -> list[dict[str, Any]]:
    query = """
        SELECT ws.*, w.date AS workout_date
        FROM workout_sets ws
        JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ? AND ws.exercise_id = ?
    """
    params: list[Any] = [user_id, exercise_id]
    if up_to_date is not None:
        query += " AND w.date <= ?"
        params.append(up_to_date)
    if exclude_workout_id is not None:
        query += " AND ws.workout_id != ?"
        params.append(exclude_workout_id)
    query += " ORDER BY w.date ASC, ws.workout_id ASC, ws.set_number ASC"

    rows = conn.execute(query, params).fetchall()
    grouped: dict[int, list[dict[str, Any]]] = {}
    dates_by_wid: dict[int, str] = {}
    for r in rows:
        wid = int(r["workout_id"])
        dates_by_wid[wid] = r["workout_date"]
        grouped.setdefault(wid, []).append(dict(r))

    sessions: list[dict[str, Any]] = []
    for wid, s_list in grouped.items():
        summary = _summarize_exercise_session(s_list)
        summary["workout_id"] = wid
        summary["date"] = dates_by_wid[wid]
        sessions.append(summary)
    sessions.sort(key=lambda x: (x["date"], x["workout_id"]))
    return sessions


def get_workout_detail(conn: Any, user_id: int, workout_id: int) -> dict[str, Any]:
    w = conn.execute(
        "SELECT * FROM workouts WHERE id = ? AND user_id = ?", (workout_id, user_id)
    ).fetchone()
    if w is None:
        raise HTTPException(status_code=404, detail=f"Antrenman bulunamadı (id={workout_id}).")
    w_dict = dict(w)

    set_rows = conn.execute(
        """
        SELECT ws.*, e.muscle_group
        FROM workout_sets ws
        LEFT JOIN exercises e ON e.id = ws.exercise_id
        WHERE ws.workout_id = ?
        ORDER BY ws.id ASC
        """,
        (workout_id,),
    ).fetchall()
    sets = [
        {
            "id": r["id"],
            "workout_id": r["workout_id"],
            "exercise_id": r["exercise_id"],
            "exercise_name": r["exercise_name"],
            "muscle_group": r["muscle_group"] or "",
            "set_number": r["set_number"],
            "weight_kg": r2(r["weight_kg"]),
            "reps": int(r["reps"]),
            "rpe": r["rpe"],
            "is_warmup": bool(r["is_warmup"]),
            "est_1rm": epley_1rm(float(r["weight_kg"]), int(r["reps"])),
            "notes": r["notes"] or "",
        }
        for r in set_rows
    ]

    cardio_rows = conn.execute(
        "SELECT * FROM cardio_logs WHERE workout_id = ? ORDER BY id ASC", (workout_id,)
    ).fetchall()
    cardio = [
        {
            "id": r["id"],
            "workout_id": r["workout_id"],
            "cardio_type": r["cardio_type"],
            "duration_min": int(r["duration_min"]),
            "fasted": bool(r["fasted"]),
            "distance_km": r["distance_km"],
            "kcal_est": r["kcal_est"],
            "notes": r["notes"] or "",
        }
        for r in cardio_rows
    ]

    by_ex: dict[int, list[dict[str, Any]]] = {}
    for s in sets:
        by_ex.setdefault(s["exercise_id"], []).append(s)

    ref_date = date.fromisoformat(w_dict["date"])
    comparisons: list[dict[str, Any]] = []
    for ex_id, ex_sets in by_ex.items():
        cur_summary = _summarize_exercise_session(ex_sets)
        prior_sessions = _load_exercise_sessions(
            conn, user_id, ex_id, up_to_date=w_dict["date"], exclude_workout_id=workout_id
        )
        earlier = [s for s in prior_sessions if s["date"] < w_dict["date"]]
        prior_max_1rm = max((s["best_est_1rm"] for s in earlier), default=0.0)
        is_pr = bool(cur_summary["best_est_1rm"] > prior_max_1rm and cur_summary["best_est_1rm"] > 0)

        s_1w = _find_closest_prior_session(earlier, ref_date, target_days=7, min_days=4, max_days=10)
        s_2w = _find_closest_prior_session(earlier, ref_date, target_days=14, min_days=11, max_days=20)

        comparisons.append(
            {
                "exercise_id": ex_id,
                "exercise_name": ex_sets[0]["exercise_name"],
                "muscle_group": ex_sets[0]["muscle_group"],
                "top_weight_kg": cur_summary["top_weight_kg"],
                "current_top_weight_kg": cur_summary["top_weight_kg"],
                "best_est_1rm": cur_summary["best_est_1rm"],
                "current_best_1rm": cur_summary["best_est_1rm"],
                "total_volume": cur_summary["total_volume"],
                "current_volume": cur_summary["total_volume"],
                "total_reps": cur_summary["total_reps"],
                "sets_text": cur_summary["sets_text"],
                "is_pr": is_pr,
                "vs_1w_ago": _compare_sessions(cur_summary, s_1w),
                "vs_2w_ago": _compare_sessions(cur_summary, s_2w),
            }
        )

    pre_workout_nutrition = collect_pre_workout_physiology(conn, user_id, w_dict)
    working_sets = [s for s in sets if not s["is_warmup"]]
    total_volume = r1(sum(s["weight_kg"] * s["reps"] for s in working_sets))

    return {
        "id": w_dict["id"],
        "date": w_dict["date"],
        "start_time": w_dict["start_time"],
        "title": w_dict["title"],
        "duration_min": w_dict["duration_min"],
        "energy_score": w_dict["energy_score"],
        "sleep_hours": w_dict["sleep_hours"],
        "notes": w_dict["notes"] or "",
        "total_volume": total_volume,
        "sets": sets,
        "cardio": cardio,
        "pre_workout_nutrition": pre_workout_nutrition,
        "comparisons": comparisons,
    }


def get_exercise_history(
    conn: Any, user_id: int, exercise_id: int, days: int = 90
) -> dict[str, Any]:
    ex = conn.execute(
        "SELECT * FROM exercises WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
        (exercise_id, user_id),
    ).fetchone()
    if ex is None:
        raise HTTPException(status_code=404, detail=f"Egzersiz bulunamadı (id={exercise_id}).")

    all_sessions = _load_exercise_sessions(conn, user_id, exercise_id)
    pr_weight = max((s["top_weight_kg"] for s in all_sessions), default=0.0)
    pr_1rm = max((s["best_est_1rm"] for s in all_sessions), default=0.0)

    if all_sessions:
        latest = all_sessions[-1]
        latest_dt = date.fromisoformat(latest["date"])
        cutoff = (latest_dt - timedelta(days=max(days, 1))).isoformat()
        visible = [s for s in all_sessions if s["date"] >= cutoff]
        earlier = all_sessions[:-1]
        s_1w = _find_closest_prior_session(earlier, latest_dt, target_days=7, min_days=4, max_days=10)
        s_2w = _find_closest_prior_session(earlier, latest_dt, target_days=14, min_days=11, max_days=20)
        vs_1w = _compare_sessions(latest, s_1w)
        vs_2w = _compare_sessions(latest, s_2w)
    else:
        visible = []
        vs_1w = None
        vs_2w = None

    return {
        "exercise": {
            "id": ex["id"],
            "name": ex["name"],
            "muscle_group": ex["muscle_group"],
            "equipment": ex["equipment"],
            "is_custom": bool(ex["is_custom"]),
        },
        "pr_weight_kg": r2(pr_weight),
        "pr_est_1rm": r1(pr_1rm),
        "history": visible,
        "vs_1w_ago": vs_1w,
        "vs_2w_ago": vs_2w,
    }


def get_last_exercise_sets(conn: Any, user_id: int) -> dict[str, list[dict[str, Any]]]:
    """Return the most recent workout's set list per exercise_id for user_id in a single fast query."""
    rows = conn.execute(
        """
        SELECT ws.exercise_id, ws.workout_id, ws.set_number, ws.weight_kg, ws.reps, ws.rpe, ws.is_warmup
        FROM workout_sets ws
        JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ?
        ORDER BY w.date DESC, w.id DESC, ws.set_number ASC, ws.id ASC
        """,
        (user_id,),
    ).fetchall()

    latest_wid_by_ex: dict[int, int] = {}
    result: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        eid = int(r["exercise_id"])
        wid = int(r["workout_id"])
        if eid not in latest_wid_by_ex:
            latest_wid_by_ex[eid] = wid
            result[str(eid)] = []
        if latest_wid_by_ex[eid] != wid:
            continue
        result[str(eid)].append(
            {
                "set_number": int(r["set_number"]),
                "weight_kg": float(r["weight_kg"]),
                "reps": int(r["reps"]),
                "rpe": float(r["rpe"]) if r["rpe"] is not None else None,
                "is_warmup": bool(r["is_warmup"]),
            }
        )
    return result
