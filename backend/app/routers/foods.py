"""Foods catalog CRUD, Turkish-normalized search, category/market filter, favorites."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db import get_conn
from app.schemas import FoodCreate, FoodResponse, FoodUpdate
from app.utils import matches_tr_query, normalize_tr, now_iso

router = APIRouter(prefix="/api/foods", tags=["foods"])


def _row_to_food(r: Any) -> dict[str, Any]:
    return {
        "id": r["id"],
        "name": r["name"],
        "brand": r["brand"],
        "market_tag": r["market_tag"],
        "category": r["category"],
        "is_custom": bool(r["is_custom"]),
        "is_favorite": bool(r["is_favorite"]),
        "calories_per_100g": float(r["calories_per_100g"]),
        "protein_per_100g": float(r["protein_per_100g"]),
        "carbs_per_100g": float(r["carbs_per_100g"]),
        "fat_per_100g": float(r["fat_per_100g"]),
        "fiber_per_100g": float(r["fiber_per_100g"]),
        "sodium_mg_per_100g": float(r["sodium_mg_per_100g"]),
        "default_state": r["default_state"],
        "cooked_weight_ratio": float(r["cooked_weight_ratio"]),
        "unit_name": r["unit_name"],
        "unit_grams": float(r["unit_grams"]),
    }


@router.get("", response_model=list[FoodResponse])
def list_foods(
    q: str = Query(default=""),
    category: str = Query(default=""),
    market: str = Query(default=""),
    favorites_only: bool = Query(default=False),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        sql = "SELECT * FROM foods"
        conds = []
        if favorites_only:
            conds.append("is_favorite = 1")
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY is_favorite DESC, is_custom DESC, name ASC"
        rows = conn.execute(sql).fetchall()

    cat_norm = normalize_tr(category)
    mkt_norm = normalize_tr(market)
    q_norm = normalize_tr(q)

    matched: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        if cat_norm and cat_norm not in normalize_tr(r["category"]):
            continue
        if mkt_norm and mkt_norm not in normalize_tr(r["market_tag"]):
            continue
        if q_norm and not matches_tr_query(
            [r["name"], r["brand"], r["market_tag"], r["category"], r["search_norm"]], q
        ):
            continue
        # Rank exact starts-with higher when searching
        score = 0
        if q_norm:
            name_n = normalize_tr(r["name"])
            if name_n.startswith(q_norm):
                score = -3
            elif q_norm in name_n:
                score = -2
            else:
                score = -1
        matched.append((score, _row_to_food(r)))

    if q_norm:
        matched.sort(key=lambda x: (x[0], not x[1]["is_favorite"], x[1]["name"]))
    return [item for _, item in matched]


@router.post("", response_model=FoodResponse, status_code=201)
def create_food(payload: FoodCreate) -> dict[str, Any]:
    d = payload.model_dump()
    brand = (d.get("brand") or "").strip()
    market_tag = (d.get("market_tag") or "").strip() or "Genel"
    category = (d.get("category") or "").strip() or "Genel"
    unit_name = (d.get("unit_name") or "").strip() or "porsiyon"
    unit_grams = float(d.get("unit_grams") or 100.0)
    default_state = d.get("default_state") or "raw"
    cooked_weight_ratio = float(d.get("cooked_weight_ratio") or 1.0)
    fiber_per_100g = float(d.get("fiber_per_100g") or 0.0)
    sodium_mg_per_100g = float(d.get("sodium_mg_per_100g") or 0.0)

    search_norm = normalize_tr(f"{d['name']} {brand} {market_tag} {category}")
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO foods (
                name, brand, market_tag, category, is_custom, is_favorite,
                calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g,
                fiber_per_100g, sodium_mg_per_100g,
                default_state, cooked_weight_ratio, unit_name, unit_grams,
                search_norm, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                d["name"].strip(),
                brand,
                market_tag,
                category,
                1 if d["is_custom"] else 0,
                1 if d["is_favorite"] else 0,
                d["calories_per_100g"],
                d["protein_per_100g"],
                d["carbs_per_100g"],
                d["fat_per_100g"],
                fiber_per_100g,
                sodium_mg_per_100g,
                default_state,
                cooked_weight_ratio,
                unit_name,
                unit_grams,
                search_norm,
                now_iso(),
            ),
        )
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _row_to_food(row)


@router.put("/{food_id}", response_model=FoodResponse)
def update_food(food_id: int, payload: FoodUpdate) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        cur = dict(row)
        patch = payload.model_dump(exclude_unset=True)
        merged = {**cur, **patch}
        search_norm = normalize_tr(
            f"{merged['name']} {merged['brand']} {merged['market_tag']} {merged['category']}"
        )
        conn.execute(
            """
            UPDATE foods SET
                name = ?, brand = ?, market_tag = ?, category = ?, is_favorite = ?,
                calories_per_100g = ?, protein_per_100g = ?, carbs_per_100g = ?, fat_per_100g = ?,
                fiber_per_100g = ?, sodium_mg_per_100g = ?,
                default_state = ?, cooked_weight_ratio = ?, unit_name = ?, unit_grams = ?,
                search_norm = ?
            WHERE id = ?
            """,
            (
                merged["name"],
                merged["brand"],
                merged["market_tag"],
                merged["category"],
                1 if merged["is_favorite"] else 0,
                float(merged["calories_per_100g"]),
                float(merged["protein_per_100g"]),
                float(merged["carbs_per_100g"]),
                float(merged["fat_per_100g"]),
                float(merged["fiber_per_100g"]),
                float(merged["sodium_mg_per_100g"]),
                merged["default_state"],
                float(merged["cooked_weight_ratio"]),
                merged["unit_name"],
                float(merged["unit_grams"]),
                search_norm,
                food_id,
            ),
        )
        updated = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        return _row_to_food(updated)


@router.delete("/{food_id}")
def delete_food(food_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        conn.execute("DELETE FROM foods WHERE id = ?", (food_id,))
    return {"status": "deleted", "id": food_id}


@router.post("/{food_id}/favorite", response_model=FoodResponse)
def toggle_favorite(food_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        new_val = 0 if row["is_favorite"] else 1
        conn.execute("UPDATE foods SET is_favorite = ? WHERE id = ?", (new_val, food_id))
        updated = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        return _row_to_food(updated)
