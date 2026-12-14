"""Per-user daily nutrition plan, entries CRUD, copy-yesterday, daily metrics, and meal templates."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException

from app.services.nutrition_calc import compute_deficit_warning, compute_food_macros
from app.utils import now_iso, r1, today_iso


def get_profile_dict(conn: Any, user_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        user_row = conn.execute("SELECT display_name FROM users WHERE id = ?", (user_id,)).fetchone()
        if user_row is None:
            raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")
        from app.services.auth_service import _create_default_profile_and_prefs

        _create_default_profile_and_prefs(conn, user_id, user_row["display_name"])
        row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    d = dict(row)
    d["id"] = int(d["user_id"])
    d["manual_macros"] = bool(d["manual_macros"])
    d["onboarding_completed"] = bool(d["onboarding_completed"])
    d["deficit_warning"] = compute_deficit_warning(
        weight_kg=float(d["current_weight_kg"]),
        weekly_loss=float(d["weekly_loss_target_kg"]),
        bmr=int(d["bmr"]),
        tdee=int(d["tdee"]),
        target_calories=int(d["target_calories"]),
    )
    return d


def get_food_by_id(conn: Any, food_id: int, user_id: int | None = None) -> dict[str, Any]:
    if user_id is not None:
        row = conn.execute(
            "SELECT * FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
            (food_id, user_id),
        ).fetchone()
    else:
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
    return dict(row)


def _zero_totals() -> dict[str, float]:
    return {
        "calories": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
        "sodium_mg": 0.0,
    }


def _sum_entries(entries: list[dict[str, Any]]) -> dict[str, float]:
    tot = _zero_totals()
    for e in entries:
        tot["calories"] += float(e["calories"])
        tot["protein_g"] += float(e["protein_g"])
        tot["carbs_g"] += float(e["carbs_g"])
        tot["fat_g"] += float(e["fat_g"])
        tot["fiber_g"] += float(e["fiber_g"])
        tot["sodium_mg"] += float(e["sodium_mg"])
    return {k: r1(v) for k, v in tot.items()}


def get_day_metrics(conn: Any, user_id: int, target_date: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM daily_metrics WHERE user_id = ? AND date = ?",
        (user_id, target_date),
    ).fetchone()
    if row is None:
        return {
            "date": target_date,
            "water_ml": 0,
            "steps": 0,
            "sleep_hours": None,
            "sleep_quality": None,
            "salt_level": "normal",
            "stress_level": None,
            "notes": "",
        }
    return {
        "date": row["date"],
        "water_ml": int(row["water_ml"] or 0),
        "steps": int(row["steps"] or 0),
        "sleep_hours": row["sleep_hours"],
        "sleep_quality": row["sleep_quality"],
        "salt_level": row["salt_level"] or "normal",
        "stress_level": row["stress_level"],
        "notes": row["notes"] or "",
    }


def get_day_summary(conn: Any, user_id: int, target_date: str | None = None) -> dict[str, Any]:
    d = target_date or today_iso()
    profile = get_profile_dict(conn, user_id)
    rows = conn.execute(
        """
        SELECT * FROM nutrition_entries
        WHERE user_id = ? AND date = ?
        ORDER BY
            CASE meal_type
                WHEN 'kahvalti' THEN 1
                WHEN 'ogle' THEN 2
                WHEN 'antrenman_oncesi' THEN 3
                WHEN 'antrenman_sonrasi' THEN 4
                WHEN 'aksam' THEN 5
                WHEN 'ara_ogun' THEN 6
                ELSE 7
            END,
            id ASC
        """,
        (user_id, d),
    ).fetchall()

    entries = [
        {
            "id": r["id"],
            "date": r["date"],
            "meal_type": r["meal_type"],
            "status": r["status"],
            "food_id": r["food_id"],
            "food_name": r["food_name"],
            "grams": r1(r["grams"]),
            "state": r["state"],
            "unit_count": r["unit_count"],
            "calories": r1(r["calories"]),
            "protein_g": r1(r["protein_g"]),
            "carbs_g": r1(r["carbs_g"]),
            "fat_g": r1(r["fat_g"]),
            "fiber_g": r1(r["fiber_g"]),
            "sodium_mg": r1(r["sodium_mg"]),
            "logged_at": r["logged_at"],
            "notes": r["notes"] or "",
        }
        for r in rows
    ]

    eaten_entries = [e for e in entries if e["status"] == "eaten"]
    planned_entries = [e for e in entries if e["status"] == "planned"]

    totals_eaten = _sum_entries(eaten_entries)
    totals_planned = _sum_entries(planned_entries)
    totals_all = _sum_entries(entries)

    targets = {
        "calories": int(profile["target_calories"]),
        "protein_g": int(profile["target_protein_g"]),
        "carbs_g": int(profile["target_carbs_g"]),
        "fat_g": int(profile["target_fat_g"]),
        "fiber_g": int(profile["target_fiber_g"]),
        "water_ml": int(profile["target_water_ml"]),
        "steps": int(profile["daily_step_goal"]),
    }

    remaining = {
        "calories": r1(targets["calories"] - totals_eaten["calories"]),
        "protein_g": r1(targets["protein_g"] - totals_eaten["protein_g"]),
        "carbs_g": r1(targets["carbs_g"] - totals_eaten["carbs_g"]),
        "fat_g": r1(targets["fat_g"] - totals_eaten["fat_g"]),
    }

    remaining_all = {
        "calories": r1(targets["calories"] - totals_all["calories"]),
        "protein_g": r1(targets["protein_g"] - totals_all["protein_g"]),
        "carbs_g": r1(targets["carbs_g"] - totals_all["carbs_g"]),
        "fat_g": r1(targets["fat_g"] - totals_all["fat_g"]),
    }

    metrics = get_day_metrics(conn, user_id, d)

    return {
        "date": d,
        "targets": targets,
        "totals_eaten": totals_eaten,
        "totals_planned": totals_planned,
        "totals_all": totals_all,
        "remaining": remaining,
        "remaining_all": remaining_all,
        "entries": entries,
        "metrics": metrics,
    }


def create_nutrition_entry(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    food_id = payload.get("food_id")
    unit_count = payload.get("unit_count")
    grams = payload.get("grams")
    state = payload.get("state")

    if food_id is not None:
        food = get_food_by_id(conn, int(food_id), user_id=user_id)
        food_name = food["name"]
        active_state = state or food["default_state"] or "raw"
        if grams is None:
            if unit_count is not None:
                grams = float(unit_count) * float(food["unit_grams"] or 100.0)
            else:
                grams = float(food["unit_grams"] or 100.0)
        macros = compute_food_macros(food, float(grams), active_state)
        cal = macros["calories"]
        pro = macros["protein_g"]
        carb = macros["carbs_g"]
        fat = macros["fat_g"]
        fiber = macros["fiber_g"]
        sodium = macros["sodium_mg"]
    else:
        food_name = (payload.get("custom_name") or "Özel Öğün").strip()
        active_state = state or "cooked"
        grams = float(grams or 100.0)
        pro = r1(payload.get("protein_g") or 0.0)
        carb = r1(payload.get("carbs_g") or 0.0)
        fat = r1(payload.get("fat_g") or 0.0)
        raw_cal = payload.get("calories")
        if (raw_cal is None or float(raw_cal) <= 0) and (pro > 0 or carb > 0 or fat > 0):
            cal = r1(pro * 4.0 + carb * 4.0 + fat * 9.0)
        else:
            cal = r1(raw_cal or 0.0)
        fiber = r1(payload.get("fiber_g") or 0.0)
        sodium = r1(payload.get("sodium_mg") or 0.0)

    now = now_iso()
    cur = conn.execute(
        """
        INSERT INTO nutrition_entries (
            user_id, date, meal_type, status, food_id, food_name, grams, state, unit_count,
            calories, protein_g, carbs_g, fat_g, fiber_g, sodium_mg,
            logged_at, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            payload["date"],
            payload.get("meal_type", "ogle"),
            payload.get("status", "eaten"),
            food_id,
            food_name,
            r1(grams),
            active_state,
            unit_count,
            cal,
            pro,
            carb,
            fat,
            fiber,
            sodium,
            payload.get("logged_at"),
            payload.get("notes", "") or "",
            now,
        ),
    )
    row = conn.execute(
        "SELECT * FROM nutrition_entries WHERE id = ? AND user_id = ?", (cur.lastrowid, user_id)
    ).fetchone()
    return dict(row)


def patch_nutrition_entry(
    conn: Any, user_id: int, entry_id: int, patch: dict[str, Any]
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM nutrition_entries WHERE id = ? AND user_id = ?",
        (entry_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Öğün kaydı bulunamadı (id={entry_id}).")

    current = dict(row)
    new_status = patch["status"] if patch.get("status") is not None else current["status"]
    new_state = patch["state"] if patch.get("state") is not None else current["state"]
    new_meal_type = patch["meal_type"] if patch.get("meal_type") is not None else current["meal_type"]
    new_logged_at = patch["logged_at"] if "logged_at" in patch else current["logged_at"]
    new_notes = (patch["notes"] or "") if "notes" in patch else (current["notes"] or "")

    food_row = (
        conn.execute(
            "SELECT * FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
            (current["food_id"], user_id),
        ).fetchone()
        if current["food_id"] is not None
        else None
    )

    if "grams" in patch and patch["grams"] is not None:
        new_grams = float(patch["grams"])
        if "unit_count" in patch:
            new_unit_count = patch["unit_count"]
        elif food_row is not None and current["unit_count"] is not None and float(food_row["unit_grams"] or 0) > 0:
            new_unit_count = round(new_grams / float(food_row["unit_grams"]), 2)
        else:
            new_unit_count = current["unit_count"]
    elif "unit_count" in patch and patch["unit_count"] is not None:
        new_unit_count = float(patch["unit_count"])
        if food_row is not None and float(food_row["unit_grams"] or 0) > 0:
            new_grams = new_unit_count * float(food_row["unit_grams"])
        elif current["unit_count"] and float(current["unit_count"]) > 0:
            new_grams = float(current["grams"]) * (new_unit_count / float(current["unit_count"]))
        else:
            new_grams = float(current["grams"])
    else:
        new_grams = float(current["grams"])
        new_unit_count = patch["unit_count"] if "unit_count" in patch else current["unit_count"]

    if new_grams != float(current["grams"]) or new_state != current["state"]:
        if food_row is not None:
            macros = compute_food_macros(dict(food_row), new_grams, new_state)
            cal = macros["calories"]
            pro = macros["protein_g"]
            carb = macros["carbs_g"]
            fat = macros["fat_g"]
            fiber = macros["fiber_g"]
            sodium = macros["sodium_mg"]
        else:
            scale = new_grams / max(float(current["grams"]), 0.1)
            cal = r1(current["calories"] * scale)
            pro = r1(current["protein_g"] * scale)
            carb = r1(current["carbs_g"] * scale)
            fat = r1(current["fat_g"] * scale)
            fiber = r1(current["fiber_g"] * scale)
            sodium = r1(current["sodium_mg"] * scale)
    else:
        cal = current["calories"]
        pro = current["protein_g"]
        carb = current["carbs_g"]
        fat = current["fat_g"]
        fiber = current["fiber_g"]
        sodium = current["sodium_mg"]

    conn.execute(
        """
        UPDATE nutrition_entries
        SET status = ?, grams = ?, state = ?, unit_count = ?, meal_type = ?,
            calories = ?, protein_g = ?, carbs_g = ?, fat_g = ?, fiber_g = ?, sodium_mg = ?,
            logged_at = ?, notes = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            new_status,
            r1(new_grams),
            new_state,
            new_unit_count,
            new_meal_type,
            cal,
            pro,
            carb,
            fat,
            fiber,
            sodium,
            new_logged_at,
            new_notes,
            entry_id,
            user_id,
        ),
    )
    updated = conn.execute(
        "SELECT * FROM nutrition_entries WHERE id = ? AND user_id = ?", (entry_id, user_id)
    ).fetchone()
    return dict(updated)


def copy_yesterday_entries(
    conn: Any, user_id: int, target_date: str, as_status: str = "planned"
) -> dict[str, Any]:
    dt = date.fromisoformat(target_date)
    yesterday = (dt - timedelta(days=1)).isoformat()
    rows = conn.execute(
        "SELECT * FROM nutrition_entries WHERE user_id = ? AND date = ? ORDER BY id ASC",
        (user_id, yesterday),
    ).fetchall()
    now = now_iso()
    copied = 0
    for r in rows:
        conn.execute(
            """
            INSERT INTO nutrition_entries (
                user_id, date, meal_type, status, food_id, food_name, grams, state, unit_count,
                calories, protein_g, carbs_g, fat_g, fiber_g, sodium_mg,
                logged_at, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                target_date,
                r["meal_type"],
                as_status,
                r["food_id"],
                r["food_name"],
                r["grams"],
                r["state"],
                r["unit_count"],
                r["calories"],
                r["protein_g"],
                r["carbs_g"],
                r["fat_g"],
                r["fiber_g"],
                r["sodium_mg"],
                None if as_status == "planned" else r["logged_at"],
                r["notes"],
                now,
            ),
        )
        copied += 1
    return {"source_date": yesterday, "target_date": target_date, "copied_count": copied}


def upsert_daily_metrics(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    d = payload["date"]
    existing = get_day_metrics(conn, user_id, d)
    merged = {
        "water_ml": payload["water_ml"] if payload.get("water_ml") is not None else existing["water_ml"],
        "steps": payload["steps"] if payload.get("steps") is not None else existing["steps"],
        "sleep_hours": payload["sleep_hours"] if "sleep_hours" in payload else existing["sleep_hours"],
        "sleep_quality": payload["sleep_quality"] if "sleep_quality" in payload else existing["sleep_quality"],
        "salt_level": payload["salt_level"] if payload.get("salt_level") is not None else existing["salt_level"],
        "stress_level": payload["stress_level"] if "stress_level" in payload else existing["stress_level"],
        "notes": (payload["notes"] or "") if "notes" in payload else existing["notes"],
    }
    now = now_iso()
    conn.execute(
        """
        INSERT INTO daily_metrics (
            user_id, date, water_ml, steps, sleep_hours, sleep_quality,
            salt_level, stress_level, notes, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, date) DO UPDATE SET
            water_ml = excluded.water_ml,
            steps = excluded.steps,
            sleep_hours = excluded.sleep_hours,
            sleep_quality = excluded.sleep_quality,
            salt_level = excluded.salt_level,
            stress_level = excluded.stress_level,
            notes = excluded.notes,
            updated_at = excluded.updated_at
        """,
        (
            user_id,
            d,
            merged["water_ml"],
            merged["steps"],
            merged["sleep_hours"],
            merged["sleep_quality"],
            merged["salt_level"],
            merged["stress_level"],
            merged["notes"],
            now,
        ),
    )
    return get_day_metrics(conn, user_id, d)


def list_templates(conn: Any, user_id: int) -> list[dict[str, Any]]:
    tpl_rows = conn.execute(
        "SELECT * FROM meal_templates WHERE user_id = ? ORDER BY id DESC", (user_id,)
    ).fetchall()
    result: list[dict[str, Any]] = []
    for tpl in tpl_rows:
        item_rows = conn.execute(
            """
            SELECT mti.*, f.name AS food_name, f.calories_per_100g, f.protein_per_100g,
                   f.carbs_per_100g, f.fat_per_100g, f.fiber_per_100g, f.sodium_mg_per_100g,
                   f.default_state, f.cooked_weight_ratio
            FROM meal_template_items mti
            JOIN foods f ON f.id = mti.food_id
            WHERE mti.template_id = ?
            ORDER BY mti.id ASC
            """,
            (tpl["id"],),
        ).fetchall()
        items = []
        tot_cal = tot_pro = tot_carb = tot_fat = 0.0
        for ir in item_rows:
            macros = compute_food_macros(dict(ir), float(ir["grams"]), ir["state"])
            tot_cal += macros["calories"]
            tot_pro += macros["protein_g"]
            tot_carb += macros["carbs_g"]
            tot_fat += macros["fat_g"]
            items.append(
                {
                    "food_id": ir["food_id"],
                    "food_name": ir["food_name"],
                    "grams": r1(ir["grams"]),
                    "state": ir["state"],
                }
            )
        result.append(
            {
                "id": tpl["id"],
                "name": tpl["name"],
                "meal_type": tpl["meal_type"],
                "items": items,
                "total_calories": r1(tot_cal),
                "total_protein_g": r1(tot_pro),
                "total_carbs_g": r1(tot_carb),
                "total_fat_g": r1(tot_fat),
            }
        )
    return result


def create_template(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    for item in payload["items"]:
        get_food_by_id(conn, int(item["food_id"]), user_id=user_id)

    now = now_iso()
    cur = conn.execute(
        "INSERT INTO meal_templates (user_id, name, meal_type, created_at) VALUES (?, ?, ?, ?)",
        (user_id, payload["name"].strip(), payload.get("meal_type", "ogle"), now),
    )
    tpl_id = cur.lastrowid
    for item in payload["items"]:
        conn.execute(
            "INSERT INTO meal_template_items (template_id, food_id, grams, state) VALUES (?, ?, ?, ?)",
            (tpl_id, int(item["food_id"]), float(item["grams"]), item.get("state", "raw")),
        )
    for t in list_templates(conn, user_id):
        if t["id"] == tpl_id:
            return t
    raise HTTPException(status_code=500, detail="Şablon oluşturulamadı.")


def apply_template(
    conn: Any,
    user_id: int,
    template_id: int,
    target_date: str,
    status: str = "planned",
    meal_type_override: str | None = None,
) -> dict[str, Any]:
    tpl = conn.execute(
        "SELECT * FROM meal_templates WHERE id = ? AND user_id = ?",
        (template_id, user_id),
    ).fetchone()
    if tpl is None:
        raise HTTPException(status_code=404, detail=f"Şablon bulunamadı (id={template_id}).")

    meal_type = meal_type_override or tpl["meal_type"]
    items = conn.execute(
        "SELECT * FROM meal_template_items WHERE template_id = ? ORDER BY id ASC",
        (template_id,),
    ).fetchall()
    created_entries = []
    for item in items:
        entry = create_nutrition_entry(
            conn,
            user_id,
            {
                "date": target_date,
                "meal_type": meal_type,
                "status": status,
                "food_id": item["food_id"],
                "grams": item["grams"],
                "state": item["state"],
                "notes": f"Şablon: {tpl['name']}",
            },
        )
        created_entries.append(entry)
    return {
        "template_id": template_id,
        "date": target_date,
        "added_count": len(created_entries),
        "entries": created_entries,
    }


def get_recent_foods(conn: Any, user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    """Return user's most frequently & recently eaten unique foods over the last 30 days."""
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    rows = conn.execute(
        """
        SELECT ne.id AS entry_id, ne.date AS entry_date, ne.grams AS entry_grams, ne.state AS entry_state,
               f.*,
               CASE WHEN uff.food_id IS NOT NULL THEN 1 ELSE 0 END AS user_fav
        FROM nutrition_entries ne
        JOIN foods f ON f.id = ne.food_id
        LEFT JOIN user_food_favorites uff
          ON uff.food_id = f.id AND uff.user_id = ?
        WHERE ne.user_id = ?
          AND ne.food_id IS NOT NULL
          AND ne.date >= ?
        ORDER BY ne.date DESC, ne.id DESC
        """,
        (user_id, user_id, cutoff),
    ).fetchall()

    agg: dict[int, dict[str, Any]] = {}
    for r in rows:
        fid = int(r["id"])
        if fid in agg:
            agg[fid]["eat_count"] += 1
            continue
        unit_grams = float(r["unit_grams"] or 100.0)
        raw_sg = r.get("serving_grams")
        serving_grams = float(raw_sg) if (raw_sg is not None and float(raw_sg) > 0) else unit_grams
        serving_label = str(r.get("serving_label") or "").strip()
        if not serving_label:
            un = str(r["unit_name"] or "porsiyon").strip() or "porsiyon"
            serving_label = f"1 {un} ({int(round(serving_grams))}g)" if serving_grams != 100.0 else "100g"
        agg[fid] = {
            "id": fid,
            "name": r["name"],
            "brand": str(r["brand"] or ""),
            "barcode": str(r.get("barcode") or ""),
            "market_tag": r["market_tag"],
            "category": r["category"],
            "is_custom": bool(r["is_custom"]),
            "is_favorite": bool(r["user_fav"]),
            "calories_per_100g": float(r["calories_per_100g"]),
            "protein_per_100g": float(r["protein_per_100g"]),
            "carbs_per_100g": float(r["carbs_per_100g"]),
            "fat_per_100g": float(r["fat_per_100g"]),
            "fiber_per_100g": float(r["fiber_per_100g"]),
            "sodium_mg_per_100g": float(r["sodium_mg_per_100g"]),
            "default_state": r["default_state"],
            "cooked_weight_ratio": float(r["cooked_weight_ratio"]),
            "unit_name": r["unit_name"],
            "unit_grams": unit_grams,
            "serving_label": serving_label,
            "serving_grams": serving_grams,
            "source": str(r.get("source") or "seed"),
            "is_estimated": bool(r.get("is_estimated") or 0),
            "last_grams": float(r["entry_grams"]),
            "last_state": str(r["entry_state"] or r["default_state"] or "raw"),
            "eat_count": 1,
            "_sort_date": str(r["entry_date"]),
            "_sort_id": int(r["entry_id"]),
        }

    ranked = sorted(
        agg.values(),
        key=lambda x: (-x["eat_count"], x["_sort_date"], x["_sort_id"]),
    )
    # Break ties on eat_count by most recent date & entry_id descending
    ranked.sort(key=lambda x: (x["eat_count"], x["_sort_date"], x["_sort_id"]), reverse=True)
    lim = max(1, min(limit, 100))
    out: list[dict[str, Any]] = []
    for item in ranked[:lim]:
        item.pop("_sort_date", None)
        item.pop("_sort_id", None)
        out.append(item)
    return out


def copy_meal_entries(
    conn: Any,
    user_id: int,
    from_date: str,
    to_date: str,
    meal_type: str,
    status: str = "eaten",
) -> dict[str, Any]:
    """Copy all entries from (from_date, meal_type) into (to_date, meal_type) for user_id."""
    rows = conn.execute(
        """
        SELECT * FROM nutrition_entries
        WHERE user_id = ? AND date = ? AND meal_type = ?
        ORDER BY id ASC
        """,
        (user_id, from_date, meal_type),
    ).fetchall()

    now = now_iso()
    logged_at = now if status == "eaten" else None
    for r in rows:
        conn.execute(
            """
            INSERT INTO nutrition_entries (
                user_id, date, meal_type, status, food_id, food_name, grams, state, unit_count,
                calories, protein_g, carbs_g, fat_g, fiber_g, sodium_mg, logged_at, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                to_date,
                meal_type,
                status,
                r["food_id"],
                r["food_name"],
                r["grams"],
                r["state"],
                r["unit_count"],
                r["calories"],
                r["protein_g"],
                r["carbs_g"],
                r["fat_g"],
                r["fiber_g"],
                r["sodium_mg"],
                logged_at,
                r["notes"],
                now,
            ),
        )
    return {
        "copied_count": len(rows),
        "to_date": to_date,
        "meal_type": meal_type,
    }
