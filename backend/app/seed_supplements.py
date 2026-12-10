"""Fast idempotent bulk seeder for Turkey's 300+ supplements & vitamins catalog."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
_SUPP_CATALOG_PATH = Path(__file__).resolve().parent / "data" / "supplements_catalog_tr.json"
_SUPP_CACHE: tuple[float, list[dict[str, Any]]] | None = None


def load_supplements_catalog_json() -> list[dict[str, Any]]:
    global _SUPP_CACHE
    if not _SUPP_CATALOG_PATH.is_file():
        return []
    mtime = _SUPP_CATALOG_PATH.stat().st_mtime
    if _SUPP_CACHE is not None and _SUPP_CACHE[0] == mtime:
        return _SUPP_CACHE[1]
    try:
        raw = json.loads(_SUPP_CATALOG_PATH.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else []
    except Exception as exc:
        logger.warning("Failed to parse %s: %s", _SUPP_CATALOG_PATH, exc)
        items = []
    _SUPP_CACHE = (mtime, items)
    return items


def seed_supplements_catalog(conn: Any) -> int:
    """Idempotently bulk-seed supplement_catalog from supplements_catalog_tr.json (SQLite & Postgres)."""
    items = load_supplements_catalog_json()
    if not items:
        return int(conn.execute("SELECT COUNT(*) FROM supplement_catalog").fetchone()[0])

    existing_count = int(conn.execute("SELECT COUNT(*) FROM supplement_catalog").fetchone()[0])
    if existing_count >= len(items):
        return existing_count

    existing_names = {
        str(r["name"]) for r in conn.execute("SELECT name FROM supplement_catalog").fetchall()
    }
    batch: list[tuple[Any, ...]] = []
    for rec in items:
        if not isinstance(rec, dict):
            continue
        name = str(rec.get("name") or "").strip()[:200]
        if not name or name in existing_names:
            continue
        existing_names.add(name)
        batch.append(
            (
                name,
                str(rec.get("brand") or "").strip()[:80],
                str(rec.get("category") or "genel").strip()[:60],
                str(rec.get("serving_size") or "").strip()[:80],
                str(rec.get("key_ingredients") or "").strip()[:300],
                str(rec.get("timing_rule") or "herhangi_ogun").strip()[:40],
                str(rec.get("default_time") or "09:00").strip()[:10],
                str(rec.get("meal_trigger_tip") or "").strip()[:400],
                str(rec.get("interaction_warning") or "").strip()[:400],
                str(rec.get("evidence_grade") or "B - Orta Kanıt").strip()[:60],
            )
        )

    if batch:
        sql = """
            INSERT INTO supplement_catalog (
                name, brand, category, serving_size, key_ingredients,
                timing_rule, default_time, meal_trigger_tip, interaction_warning, evidence_grade
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(name) DO NOTHING
        """
        chunk_size = 250
        for i in range(0, len(batch), chunk_size):
            conn.executemany(sql, batch[i : i + chunk_size])

    return int(conn.execute("SELECT COUNT(*) FROM supplement_catalog").fetchone()[0])
