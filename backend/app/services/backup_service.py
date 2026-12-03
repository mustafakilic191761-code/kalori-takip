"""Full JSON export and transactional import for Kalori Takip user data."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.utils import now_iso

EXPORT_TABLES = [
    "profile",
    "foods",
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
    "ai_settings",
    "lora_feedback",
]


def export_backup(conn: sqlite3.Connection) -> dict[str, Any]:
    data: dict[str, list[dict[str, Any]]] = {}
    for table in EXPORT_TABLES:
        if table == "foods":
            # Export custom foods and any favorited built-in foods
            rows = conn.execute(
                "SELECT * FROM foods WHERE is_custom = 1 OR is_favorite = 1 ORDER BY id ASC"
            ).fetchall()
        elif table == "exercises":
            rows = conn.execute(
                "SELECT * FROM exercises WHERE is_custom = 1 ORDER BY id ASC"
            ).fetchall()
        else:
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY 1 ASC").fetchall()
        data[table] = [dict(r) for r in rows]

    return {
        "version": 1,
        "exported_at": now_iso(),
        "data": data,
    }


def _insert_row(conn: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    cols = list(row.keys())
    placeholders = ",".join("?" for _ in cols)
    col_sql = ",".join(cols)
    conn.execute(
        f"INSERT OR REPLACE INTO {table} ({col_sql}) VALUES ({placeholders})",
        [row[c] for c in cols],
    )


def import_backup(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") or {}
    counts: dict[str, int] = {}

    # Temporarily disable FK checks during ordered restore within transaction
    conn.execute("PRAGMA foreign_keys = OFF;")
    try:
        # Clear user tables (keep built-in foods, exercises, coaches, knowledge_docs)
        for tbl in (
            "lora_feedback",
            "chat_messages",
            "chat_sessions",
            "ai_memory",
            "cardio_logs",
            "workout_sets",
            "workouts",
            "weight_logs",
            "meal_template_items",
            "meal_templates",
            "nutrition_entries",
            "daily_metrics",
        ):
            if tbl in data:
                conn.execute(f"DELETE FROM {tbl}")

        # Restore profile (singleton id=1)
        if data.get("profile"):
            _insert_row(conn, "profile", data["profile"][0])
            counts["profile"] = 1

        # Restore ai_settings (singleton id=1)
        if data.get("ai_settings"):
            _insert_row(conn, "ai_settings", data["ai_settings"][0])
            counts["ai_settings"] = 1

        # Restore custom foods & favorites
        if data.get("foods"):
            conn.execute("DELETE FROM foods WHERE is_custom = 1")
            c = 0
            for f in data["foods"]:
                if f.get("is_custom"):
                    _insert_row(conn, "foods", f)
                    c += 1
                elif f.get("is_favorite") and f.get("name"):
                    conn.execute(
                        "UPDATE foods SET is_favorite = 1 WHERE name = ?", (f["name"],)
                    )
                    c += 1
            counts["foods"] = c

        # Restore custom exercises
        if data.get("exercises"):
            conn.execute("DELETE FROM exercises WHERE is_custom = 1")
            c = 0
            for ex in data["exercises"]:
                if ex.get("is_custom"):
                    _insert_row(conn, "exercises", ex)
                    c += 1
            counts["exercises"] = c

        # Restore remaining tables in parent-first order
        ordered_tables = [
            "daily_metrics",
            "nutrition_entries",
            "meal_templates",
            "meal_template_items",
            "weight_logs",
            "workouts",
            "workout_sets",
            "cardio_logs",
            "chat_sessions",
            "chat_messages",
            "ai_memory",
            "lora_feedback",
        ]
        for tbl in ordered_tables:
            rows = data.get(tbl)
            if isinstance(rows, list):
                for r in rows:
                    _insert_row(conn, tbl, r)
                counts[tbl] = len(rows)
    finally:
        conn.execute("PRAGMA foreign_keys = ON;")

    return {
        "status": "ok",
        "ok": True,
        "message": "Yedek başarıyla geri yüklendi.",
        "restored_counts": counts,
    }
