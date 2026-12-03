"""Per-user JSON export (secret-safe) & SQLi-safe isolated import (SQLite & PostgreSQL)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from app.schemas import validate_iso_date
from app.utils import now_iso

_DATE_VALIDATED_TABLES = ("weight_logs", "daily_metrics", "nutrition_entries", "workouts")

ALLOWED_BACKUP_TABLES = {
    "profiles",
    "foods",
    "user_food_favorites",
    "nutrition_entries",
    "daily_metrics",
    "meal_templates",
    "meal_template_items",
    "weight_logs",
    "exercises",
    "workouts",
    "workout_sets",
    "cardio_logs",
    "chat_sessions",
    "chat_messages",
    "ai_memory",
    "user_ai_prefs",
    "ai_settings",
    "lora_feedback",
}


def export_backup(conn: Any, user_id: int, is_admin: bool = False) -> dict[str, Any]:
    """Export strictly this user's own data (never sees other users' rows or raw API secrets)."""
    data: dict[str, list[dict[str, Any]]] = {}

    data["profiles"] = [
        dict(r)
        for r in conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchall()
    ]
    data["foods"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM foods WHERE is_custom = 1 AND user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
    ]
    data["user_food_favorites"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT uff.food_id, f.name AS food_name, uff.created_at
            FROM user_food_favorites uff
            JOIN foods f ON f.id = uff.food_id
            WHERE uff.user_id = ?
            ORDER BY uff.food_id ASC
            """,
            (user_id,),
        ).fetchall()
    ]
    data["nutrition_entries"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM nutrition_entries WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["daily_metrics"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM daily_metrics WHERE user_id = ? ORDER BY date ASC", (user_id,)
        ).fetchall()
    ]
    data["meal_templates"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM meal_templates WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["meal_template_items"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT mti.* FROM meal_template_items mti
            JOIN meal_templates mt ON mt.id = mti.template_id
            WHERE mt.user_id = ?
            ORDER BY mti.id ASC
            """,
            (user_id,),
        ).fetchall()
    ]
    data["weight_logs"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM weight_logs WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["exercises"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM exercises WHERE is_custom = 1 AND user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
    ]
    data["workouts"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM workouts WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["workout_sets"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT ws.* FROM workout_sets ws
            JOIN workouts w ON w.id = ws.workout_id
            WHERE w.user_id = ?
            ORDER BY ws.id ASC
            """,
            (user_id,),
        ).fetchall()
    ]
    data["cardio_logs"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT cl.* FROM cardio_logs cl
            JOIN workouts w ON w.id = cl.workout_id
            WHERE w.user_id = ?
            ORDER BY cl.id ASC
            """,
            (user_id,),
        ).fetchall()
    ]
    data["chat_sessions"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM chat_sessions WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["chat_messages"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT cm.* FROM chat_messages cm
            JOIN chat_sessions cs ON cs.id = cm.session_id
            WHERE cs.user_id = ?
            ORDER BY cm.id ASC
            """,
            (user_id,),
        ).fetchall()
    ]
    data["ai_memory"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM ai_memory WHERE user_id = ? ORDER BY id ASC", (user_id,)
        ).fetchall()
    ]
    data["user_ai_prefs"] = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM user_ai_prefs WHERE user_id = ?", (user_id,)
        ).fetchall()
    ]
    data["lora_feedback"] = [
        dict(r)
        for r in conn.execute(
            """
            SELECT lf.* FROM lora_feedback lf
            JOIN chat_messages cm ON cm.id = lf.message_id
            JOIN chat_sessions cs ON cs.id = cm.session_id
            WHERE cs.user_id = ?
            ORDER BY lf.id ASC
            """,
            (user_id,),
        ).fetchall()
    ]

    if is_admin:
        ai_rows = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchall()
        sanitized = []
        for r in ai_rows:
            d = dict(r)
            d["api_key"] = ""
            sanitized.append(d)
        data["ai_settings"] = sanitized

    return {
        "version": 2,
        "exported_at": now_iso(),
        "data": data,
    }


def _validate_row_columns(table: str, row: dict[str, Any], allowed_cols: set[str]) -> None:
    if not isinstance(row, dict):
        raise HTTPException(status_code=400, detail=f"Geçersiz satır formatı ({table}).")
    unknown = [k for k in row.keys() if k not in allowed_cols]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Geçersiz sütun adı ({table}): {', '.join(str(u) for u in unknown[:5])}",
        )


def _insert_clean(
    conn: Any,
    table: str,
    row: dict[str, Any],
    allowed_cols: set[str],
    drop_cols: set[str] | None = None,
) -> int | None:
    _validate_row_columns(table, row, allowed_cols)
    skip = drop_cols or set()
    cols = [c for c in row.keys() if c in allowed_cols and c not in skip]
    if not cols:
        return None
    quoted_cols = ",".join(f'"{c}"' for c in cols)
    placeholders = ",".join("?" for _ in cols)
    cur = conn.execute(
        f'INSERT INTO "{table}" ({quoted_cols}) VALUES ({placeholders})',
        [row[c] for c in cols],
    )
    return cur.lastrowid


def import_backup(
    conn: Any, user_id: int, is_admin: bool, payload: dict[str, Any]
) -> dict[str, Any]:
    """Restore strictly this user's own data; never overwrites or touches another user's rows."""
    data = payload.get("data") or {}
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Yedek 'data' alanı nesne olmalıdır.")

    # Reject any unknown table names
    for tbl in data.keys():
        if tbl not in ALLOWED_BACKUP_TABLES and tbl != "profile":
            raise HTTPException(status_code=400, detail=f"Geçersiz tablo adı: {tbl}")

    col_whitelists = {t: set(conn.table_columns(t)) for t in ALLOWED_BACKUP_TABLES}
    counts: dict[str, int] = {}

    # 1. Validate ALL column names across payload BEFORE deleting anything (atomic & SQLi-safe!)
    for tbl, rows in data.items():
        if not isinstance(rows, list):
            continue
        target_tbl = "profiles" if tbl == "profile" else tbl
        allowed = set(col_whitelists[target_tbl])
        if target_tbl == "profiles":
            allowed.add("id")  # v1 backups used "id": 1 on profile
        if target_tbl == "user_food_favorites":
            allowed.add("food_name")
        for r in rows:
            _validate_row_columns(tbl, r, allowed)
            if target_tbl in _DATE_VALIDATED_TABLES:
                raw_date = r.get("date")
                try:
                    validate_iso_date(str(raw_date) if raw_date is not None else "")
                except ValueError as exc:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Geçersiz tarih değeri ({target_tbl}): {raw_date!r}",
                    ) from exc

    # 2. Restore profile (support both v2 `profiles` and legacy v1 `profile`!)
    prof_rows = data.get("profiles") or data.get("profile")
    if prof_rows:
        pr = dict(prof_rows[0])
        pr.pop("id", None)
        pr["user_id"] = user_id
        conn.execute("DELETE FROM profiles WHERE user_id = ?", (user_id,))
        _insert_clean(conn, "profiles", pr, col_whitelists["profiles"])
        counts["profiles"] = 1

    # 3. Restore server ai_settings ONLY if caller is Admin (preserving existing api_key if empty)
    if is_admin and data.get("ai_settings"):
        existing_ai = conn.execute("SELECT api_key FROM ai_settings WHERE id = 1").fetchone()
        existing_key = existing_ai["api_key"] if existing_ai else ""
        ai_row = dict(data["ai_settings"][0])
        ai_row["id"] = 1
        if not (ai_row.get("api_key") or "").strip() and existing_key:
            ai_row["api_key"] = existing_key
        cols = [c for c in ai_row.keys() if c in col_whitelists["ai_settings"] and c != "id"]
        if cols:
            set_sql = ", ".join(f'"{c}" = ?' for c in cols)
            conn.execute(
                f'UPDATE ai_settings SET {set_sql} WHERE id = 1',
                [ai_row[c] for c in cols],
            )
            counts["ai_settings"] = 1

    # 4. Restore user_ai_prefs
    if "user_ai_prefs" in data and isinstance(data["user_ai_prefs"], list):
        conn.execute("DELETE FROM user_ai_prefs WHERE user_id = ?", (user_id,))
        if data["user_ai_prefs"]:
            pref = dict(data["user_ai_prefs"][0])
            pref["user_id"] = user_id
            _insert_clean(conn, "user_ai_prefs", pref, col_whitelists["user_ai_prefs"])
            counts["user_ai_prefs"] = 1

    # 5. Restore custom foods & user_food_favorites with ID remapping (isolated to user_id!)
    food_id_map: dict[int, int] = {}
    if "foods" in data and isinstance(data["foods"], list):
        conn.execute("DELETE FROM user_food_favorites WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM foods WHERE is_custom = 1 AND user_id = ?", (user_id,))
        c = 0
        for f in data["foods"]:
            if f.get("is_custom"):
                old_id = f.get("id")
                frow = dict(f)
                frow["user_id"] = user_id
                frow["is_custom"] = 1
                new_id = _insert_clean(conn, "foods", frow, col_whitelists["foods"], drop_cols={"id"})
                if old_id is not None and new_id is not None:
                    food_id_map[int(old_id)] = int(new_id)
                c += 1
            elif f.get("is_favorite") and f.get("name"):
                # v1 backup format had built-in favorites inside `foods`
                found = conn.execute(
                    "SELECT id FROM foods WHERE name = ? AND user_id IS NULL LIMIT 1",
                    (f["name"],),
                ).fetchone()
                if found:
                    conn.execute(
                        """
                        INSERT INTO user_food_favorites (user_id, food_id, created_at)
                        VALUES (?, ?, ?) ON CONFLICT(user_id, food_id) DO NOTHING
                        """,
                        (user_id, found["id"], now_iso()),
                    )
                    c += 1
        counts["foods"] = c

    if "user_food_favorites" in data and isinstance(data["user_food_favorites"], list):
        conn.execute("DELETE FROM user_food_favorites WHERE user_id = ?", (user_id,))
        c = 0
        for fav in data["user_food_favorites"]:
            fid = fav.get("food_id")
            mapped_fid = food_id_map.get(int(fid), fid) if fid is not None else None
            target_id = None
            if mapped_fid is not None:
                ok = conn.execute(
                    "SELECT id FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
                    (mapped_fid, user_id),
                ).fetchone()
                if ok:
                    target_id = ok["id"]
            if target_id is None and fav.get("food_name"):
                ok2 = conn.execute(
                    "SELECT id FROM foods WHERE name = ? AND (user_id IS NULL OR user_id = ?) LIMIT 1",
                    (fav["food_name"], user_id),
                ).fetchone()
                if ok2:
                    target_id = ok2["id"]
            if target_id is not None:
                conn.execute(
                    """
                    INSERT INTO user_food_favorites (user_id, food_id, created_at)
                    VALUES (?, ?, ?) ON CONFLICT(user_id, food_id) DO NOTHING
                    """,
                    (user_id, target_id, fav.get("created_at") or now_iso()),
                )
                c += 1
        counts["user_food_favorites"] = c

    # 6. Restore custom exercises with ID remapping
    ex_id_map: dict[int, int] = {}
    if "exercises" in data and isinstance(data["exercises"], list):
        conn.execute("DELETE FROM exercises WHERE is_custom = 1 AND user_id = ?", (user_id,))
        c = 0
        for ex in data["exercises"]:
            if ex.get("is_custom"):
                old_id = ex.get("id")
                erow = dict(ex)
                erow["user_id"] = user_id
                erow["is_custom"] = 1
                new_id = _insert_clean(conn, "exercises", erow, col_whitelists["exercises"], drop_cols={"id"})
                if old_id is not None and new_id is not None:
                    ex_id_map[int(old_id)] = int(new_id)
                c += 1
        counts["exercises"] = c

    # 7. Restore daily_metrics, nutrition_entries, weight_logs, ai_memory (isolated to user_id!)
    if "daily_metrics" in data and isinstance(data["daily_metrics"], list):
        conn.execute("DELETE FROM daily_metrics WHERE user_id = ?", (user_id,))
        for r in data["daily_metrics"]:
            row = dict(r)
            row["user_id"] = user_id
            _insert_clean(conn, "daily_metrics", row, col_whitelists["daily_metrics"])
        counts["daily_metrics"] = len(data["daily_metrics"])

    if "nutrition_entries" in data and isinstance(data["nutrition_entries"], list):
        conn.execute("DELETE FROM nutrition_entries WHERE user_id = ?", (user_id,))
        for r in data["nutrition_entries"]:
            row = dict(r)
            row["user_id"] = user_id
            if row.get("food_id") is not None:
                mapped = food_id_map.get(int(row["food_id"]), row["food_id"])
                exists = conn.execute(
                    "SELECT id FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
                    (mapped, user_id),
                ).fetchone()
                row["food_id"] = exists["id"] if exists else None
            _insert_clean(conn, "nutrition_entries", row, col_whitelists["nutrition_entries"], drop_cols={"id"})
        counts["nutrition_entries"] = len(data["nutrition_entries"])

    if "weight_logs" in data and isinstance(data["weight_logs"], list):
        conn.execute("DELETE FROM weight_logs WHERE user_id = ?", (user_id,))
        for r in data["weight_logs"]:
            row = dict(r)
            row["user_id"] = user_id
            _insert_clean(conn, "weight_logs", row, col_whitelists["weight_logs"], drop_cols={"id"})
        counts["weight_logs"] = len(data["weight_logs"])

    if "ai_memory" in data and isinstance(data["ai_memory"], list):
        conn.execute("DELETE FROM ai_memory WHERE user_id = ?", (user_id,))
        for r in data["ai_memory"]:
            row = dict(r)
            row["user_id"] = user_id
            _insert_clean(conn, "ai_memory", row, col_whitelists["ai_memory"], drop_cols={"id"})
        counts["ai_memory"] = len(data["ai_memory"])

    # 8. Restore meal_templates -> meal_template_items with parent ID remapping
    tpl_id_map: dict[int, int] = {}
    if "meal_templates" in data and isinstance(data["meal_templates"], list):
        conn.execute("DELETE FROM meal_templates WHERE user_id = ?", (user_id,))
        for r in data["meal_templates"]:
            old_id = r.get("id")
            row = dict(r)
            row["user_id"] = user_id
            new_id = _insert_clean(conn, "meal_templates", row, col_whitelists["meal_templates"], drop_cols={"id"})
            if old_id is not None and new_id is not None:
                tpl_id_map[int(old_id)] = int(new_id)
        counts["meal_templates"] = len(data["meal_templates"])

        if "meal_template_items" in data and isinstance(data["meal_template_items"], list):
            c = 0
            for ir in data["meal_template_items"]:
                new_tid = tpl_id_map.get(int(ir["template_id"])) if ir.get("template_id") is not None else None
                if new_tid is None:
                    continue
                row = dict(ir)
                row["template_id"] = new_tid
                if row.get("food_id") is not None:
                    mapped_f = food_id_map.get(int(row["food_id"]), row["food_id"])
                    ok_f = conn.execute(
                        "SELECT id FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
                        (mapped_f, user_id),
                    ).fetchone()
                    if not ok_f:
                        continue
                    row["food_id"] = ok_f["id"]
                _insert_clean(conn, "meal_template_items", row, col_whitelists["meal_template_items"], drop_cols={"id"})
                c += 1
            counts["meal_template_items"] = c

    # 9. Restore workouts -> workout_sets & cardio_logs with parent ID remapping
    workout_id_map: dict[int, int] = {}
    if "workouts" in data and isinstance(data["workouts"], list):
        conn.execute("DELETE FROM workouts WHERE user_id = ?", (user_id,))
        for r in data["workouts"]:
            old_id = r.get("id")
            row = dict(r)
            row["user_id"] = user_id
            new_id = _insert_clean(conn, "workouts", row, col_whitelists["workouts"], drop_cols={"id"})
            if old_id is not None and new_id is not None:
                workout_id_map[int(old_id)] = int(new_id)
        counts["workouts"] = len(data["workouts"])

        if "workout_sets" in data and isinstance(data["workout_sets"], list):
            c = 0
            for sr in data["workout_sets"]:
                new_wid = workout_id_map.get(int(sr["workout_id"])) if sr.get("workout_id") is not None else None
                if new_wid is None:
                    continue
                row = dict(sr)
                row["workout_id"] = new_wid
                if row.get("exercise_id") is not None:
                    mapped_ex = ex_id_map.get(int(row["exercise_id"]), row["exercise_id"])
                    ok_ex = conn.execute(
                        "SELECT id FROM exercises WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
                        (mapped_ex, user_id),
                    ).fetchone()
                    if not ok_ex:
                        continue
                    row["exercise_id"] = ok_ex["id"]
                _insert_clean(conn, "workout_sets", row, col_whitelists["workout_sets"], drop_cols={"id"})
                c += 1
            counts["workout_sets"] = c

        if "cardio_logs" in data and isinstance(data["cardio_logs"], list):
            c = 0
            for cr in data["cardio_logs"]:
                new_wid = workout_id_map.get(int(cr["workout_id"])) if cr.get("workout_id") is not None else None
                if new_wid is None:
                    continue
                row = dict(cr)
                row["workout_id"] = new_wid
                _insert_clean(conn, "cardio_logs", row, col_whitelists["cardio_logs"], drop_cols={"id"})
                c += 1
            counts["cardio_logs"] = c

    # 10. Restore chat_sessions -> chat_messages -> lora_feedback with parent ID remapping
    sess_id_map: dict[int, int] = {}
    msg_id_map: dict[int, int] = {}
    if "chat_sessions" in data and isinstance(data["chat_sessions"], list):
        conn.execute("DELETE FROM chat_sessions WHERE user_id = ?", (user_id,))
        for r in data["chat_sessions"]:
            old_id = r.get("id")
            row = dict(r)
            row["user_id"] = user_id
            new_id = _insert_clean(conn, "chat_sessions", row, col_whitelists["chat_sessions"], drop_cols={"id"})
            if old_id is not None and new_id is not None:
                sess_id_map[int(old_id)] = int(new_id)
        counts["chat_sessions"] = len(data["chat_sessions"])

        if "chat_messages" in data and isinstance(data["chat_messages"], list):
            c = 0
            for mr in data["chat_messages"]:
                new_sid = sess_id_map.get(int(mr["session_id"])) if mr.get("session_id") is not None else None
                if new_sid is None:
                    continue
                old_mid = mr.get("id")
                row = dict(mr)
                row["session_id"] = new_sid
                new_mid = _insert_clean(conn, "chat_messages", row, col_whitelists["chat_messages"], drop_cols={"id"})
                if old_mid is not None and new_mid is not None:
                    msg_id_map[int(old_mid)] = int(new_mid)
                c += 1
            counts["chat_messages"] = c

        if "lora_feedback" in data and isinstance(data["lora_feedback"], list):
            c = 0
            for lr in data["lora_feedback"]:
                new_mid = msg_id_map.get(int(lr["message_id"])) if lr.get("message_id") is not None else None
                if new_mid is None:
                    continue
                row = dict(lr)
                row["message_id"] = new_mid
                _insert_clean(conn, "lora_feedback", row, col_whitelists["lora_feedback"], drop_cols={"id"})
                c += 1
            counts["lora_feedback"] = c

    if conn.engine == "sqlite":
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise HTTPException(
                status_code=400,
                detail=f"Yedek dosyasında bütünlük (foreign key) hatası bulundu ({len(fk_errors)} kayıt).",
            )

    return {
        "status": "ok",
        "ok": True,
        "message": "Yedek başarıyla geri yüklendi.",
        "restored_counts": counts,
    }
