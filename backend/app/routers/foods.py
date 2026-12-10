"""Shared + per-user custom foods catalog CRUD, per-user favorites, barcode lookup & Open Food Facts integration."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import (
    ExternalFoodCandidate,
    ExternalFoodImportRequest,
    FoodCreate,
    FoodResponse,
    FoodUpdate,
)
from app.services.auth_service import get_current_user
from app.services.openfoodfacts_service import (
    lookup_openfoodfacts_barcode,
    search_openfoodfacts_tr,
)
from app.utils import matches_tr_query, normalize_tr, now_iso

router = APIRouter(prefix="/api/foods", tags=["foods"])


def _row_to_food(r: Any, is_fav: bool | None = None) -> dict[str, Any]:
    fav_val = is_fav if is_fav is not None else bool(r.get("user_fav", r["is_favorite"]))
    unit_grams = float(r["unit_grams"] or 100.0)
    raw_sg = r.get("serving_grams")
    serving_grams = float(raw_sg) if (raw_sg is not None and float(raw_sg) > 0) else unit_grams
    serving_label = str(r.get("serving_label") or "").strip()
    if not serving_label:
        un = str(r["unit_name"] or "porsiyon").strip() or "porsiyon"
        serving_label = f"1 {un} ({int(round(serving_grams))}g)" if serving_grams != 100.0 else "100g"
    return {
        "id": r["id"],
        "name": r["name"],
        "brand": str(r["brand"] or ""),
        "barcode": str(r.get("barcode") or ""),
        "market_tag": r["market_tag"],
        "category": r["category"],
        "is_custom": bool(r["is_custom"]),
        "is_favorite": bool(fav_val),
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
    }


def _insert_shared_external_food(conn: Any, data: dict[str, Any]) -> dict[str, Any]:
    barcode = re.sub(r"\s+", "", str(data.get("barcode") or ""))[:32]
    if barcode:
        existing = conn.execute(
            "SELECT * FROM foods WHERE barcode = ? AND user_id IS NULL LIMIT 1",
            (barcode,),
        ).fetchone()
        if existing is not None:
            return _row_to_food(existing, is_fav=False)

    name = str(data["name"]).strip()[:200]
    brand = str(data.get("brand") or "").strip()[:80]
    market_tag = str(data.get("market_tag") or "Market").strip()[:40] or "Market"
    category = str(data.get("category") or "Market").strip()[:60] or "Market"
    serving_grams = float(data.get("serving_grams") or 100.0)
    if serving_grams <= 0 or serving_grams > 5000:
        serving_grams = 100.0
    serving_label = str(data.get("serving_label") or "").strip()[:80]
    if not serving_label:
        serving_label = f"1 porsiyon ({int(round(serving_grams))}g)" if serving_grams != 100.0 else "100g"
    unit_name = serving_label.split("(")[0].strip() or "porsiyon"
    if unit_name.startswith("1 "):
        unit_name = unit_name[2:].strip() or "porsiyon"
    unit_name = unit_name[:40]

    source = str(data.get("source") or "openfoodfacts").strip()[:40] or "openfoodfacts"
    is_estimated = 1 if data.get("is_estimated") else 0
    search_norm = normalize_tr(f"{name} {brand} {market_tag} {category} {barcode}")
    now = now_iso()

    cur = conn.execute(
        """
        INSERT INTO foods (
            user_id, name, brand, market_tag, category, is_custom, is_favorite,
            calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g,
            fiber_per_100g, sodium_mg_per_100g,
            default_state, cooked_weight_ratio, unit_name, unit_grams,
            barcode, serving_label, serving_grams, source, is_estimated,
            search_norm, created_at
        ) VALUES (NULL, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?, 'raw', 1.0, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            brand,
            market_tag,
            category,
            float(data["calories_per_100g"]),
            float(data.get("protein_per_100g") or 0.0),
            float(data.get("carbs_per_100g") or 0.0),
            float(data.get("fat_per_100g") or 0.0),
            float(data.get("fiber_per_100g") or 0.0),
            float(data.get("sodium_mg_per_100g") or 0.0),
            unit_name,
            serving_grams,
            barcode,
            serving_label,
            serving_grams,
            source,
            is_estimated,
            search_norm,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM foods WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return _row_to_food(row, is_fav=False)


@router.get("", response_model=list[FoodResponse])
def list_foods(
    q: str = Query(default=""),
    category: str = Query(default=""),
    market: str = Query(default=""),
    favorites_only: bool = Query(default=False),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT f.*,
                   CASE WHEN uff.food_id IS NOT NULL THEN 1 ELSE 0 END AS user_fav
            FROM foods f
            LEFT JOIN user_food_favorites uff
              ON uff.food_id = f.id AND uff.user_id = ?
            WHERE f.user_id IS NULL OR f.user_id = ?
            ORDER BY user_fav DESC, f.is_custom DESC, f.name ASC
            """,
            (user_id, user_id),
        ).fetchall()

    cat_norm = normalize_tr(category)
    mkt_norm = normalize_tr(market)
    q_norm = normalize_tr(q)
    q_clean = q.strip()

    matched: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        is_fav = bool(r["user_fav"])
        if favorites_only and not is_fav:
            continue
        if cat_norm and cat_norm not in normalize_tr(r["category"]):
            continue
        if mkt_norm and mkt_norm not in normalize_tr(r["market_tag"]):
            continue
        barcode_val = str(r.get("barcode") or "")
        if q_norm and not (
            (q_clean and barcode_val and q_clean in barcode_val)
            or matches_tr_query(
                [r["name"], r["brand"], barcode_val, r["market_tag"], r["category"], r["search_norm"]],
                q,
            )
        ):
            continue
        score = 0
        if q_norm:
            name_n = normalize_tr(r["name"])
            if q_clean and barcode_val and q_clean == barcode_val:
                score = -4
            elif name_n.startswith(q_norm):
                score = -3
            elif q_norm in name_n:
                score = -2
            else:
                score = -1
        matched.append((score, _row_to_food(r, is_fav=is_fav)))

    if q_norm:
        matched.sort(key=lambda x: (x[0], not x[1]["is_favorite"], x[1]["name"]))
    return [item for _, item in matched]


@router.get("/barcode/{barcode}", response_model=FoodResponse)
def lookup_food_by_barcode(
    barcode: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    clean_code = re.sub(r"\s+", "", barcode or "")
    if not clean_code or len(clean_code) < 4:
        raise HTTPException(status_code=400, detail="Geçerli bir barkod numarası girin.")

    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT f.*,
                   CASE WHEN uff.food_id IS NOT NULL THEN 1 ELSE 0 END AS user_fav
            FROM foods f
            LEFT JOIN user_food_favorites uff
              ON uff.food_id = f.id AND uff.user_id = ?
            WHERE f.barcode = ? AND (f.user_id IS NULL OR f.user_id = ?)
            ORDER BY f.user_id DESC NULLS LAST
            LIMIT 1
            """,
            (user_id, clean_code, user_id),
        ).fetchone()
        if row is not None:
            return _row_to_food(row, is_fav=bool(row["user_fav"]))

    # Lock-free live Open Food Facts lookup
    off_product = lookup_openfoodfacts_barcode(clean_code)
    if off_product is None:
        raise HTTPException(
            status_code=404,
            detail=f"Bu barkod ({clean_code}) yerel katalogda ve Open Food Facts veritabanında bulunamadı.",
        )

    with get_conn() as conn:
        return _insert_shared_external_food(conn, off_product)


@router.get("/external-search", response_model=list[ExternalFoodCandidate])
def external_search_foods(
    q: str = Query(default=""),
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    if not q or len(q.strip()) < 2:
        return []
    return search_openfoodfacts_tr(q.strip(), limit=15)


@router.post("/import-external", response_model=FoodResponse, status_code=201)
def import_external_food(
    payload: ExternalFoodImportRequest,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return _insert_shared_external_food(conn, payload.model_dump())


@router.post("", response_model=FoodResponse, status_code=201)
def create_food(
    payload: FoodCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    d = payload.model_dump()
    brand = (d.get("brand") or "").strip()
    barcode = re.sub(r"\s+", "", str(d.get("barcode") or ""))[:32]
    market_tag = (d.get("market_tag") or "").strip() or "Genel"
    category = (d.get("category") or "").strip() or "Genel"
    unit_name = (d.get("unit_name") or "").strip() or "porsiyon"
    unit_grams = float(d.get("unit_grams") or 100.0)
    serving_grams = float(d.get("serving_grams") or unit_grams)
    serving_label = (d.get("serving_label") or "").strip()
    if not serving_label:
        serving_label = f"1 {unit_name} ({int(round(serving_grams))}g)" if serving_grams != 100.0 else "100g"
    source = (d.get("source") or "user").strip()[:40] or "user"
    is_estimated = 1 if d.get("is_estimated") else 0
    default_state = d.get("default_state") or "raw"
    cooked_weight_ratio = float(d.get("cooked_weight_ratio") or 1.0)
    fiber_per_100g = float(d.get("fiber_per_100g") or 0.0)
    sodium_mg_per_100g = float(d.get("sodium_mg_per_100g") or 0.0)

    search_norm = normalize_tr(f"{d['name']} {brand} {market_tag} {category} {barcode}")
    now = now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO foods (
                user_id, name, brand, market_tag, category, is_custom, is_favorite,
                calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g,
                fiber_per_100g, sodium_mg_per_100g,
                default_state, cooked_weight_ratio, unit_name, unit_grams,
                barcode, serving_label, serving_grams, source, is_estimated,
                search_norm, created_at
            ) VALUES (?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                d["name"].strip(),
                brand,
                market_tag,
                category,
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
                barcode,
                serving_label,
                serving_grams,
                source,
                is_estimated,
                search_norm,
                now,
            ),
        )
        new_id = int(cur.lastrowid)
        is_fav = bool(d.get("is_favorite"))
        if is_fav:
            conn.execute(
                """
                INSERT INTO user_food_favorites (user_id, food_id, created_at)
                VALUES (?, ?, ?) ON CONFLICT(user_id, food_id) DO NOTHING
                """,
                (user_id, new_id, now),
            )
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (new_id,)).fetchone()
        return _row_to_food(row, is_fav=is_fav)


@router.put("/{food_id}", response_model=FoodResponse)
def update_food(
    food_id: int,
    payload: FoodUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    is_admin = bool(current_user.get("is_admin"))
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        owner_id = row["user_id"]
        if owner_id is None and not is_admin:
            raise HTTPException(status_code=403, detail="Ortak katalog besinlerini yalnızca yönetici düzenleyebilir.")
        if owner_id is not None and int(owner_id) != user_id:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")

        cur = dict(row)
        patch = payload.model_dump(exclude_unset=True)
        merged = {**cur, **patch}
        barcode = re.sub(r"\s+", "", str(merged.get("barcode") or ""))[:32]
        serving_grams = float(merged.get("serving_grams") or merged.get("unit_grams") or 100.0)
        serving_label = str(merged.get("serving_label") or "").strip()[:80]
        source = str(merged.get("source") or "user").strip()[:40]
        is_estimated = 1 if merged.get("is_estimated") else 0
        search_norm = normalize_tr(
            f"{merged['name']} {merged['brand']} {merged['market_tag']} {merged['category']} {barcode}"
        )
        conn.execute(
            """
            UPDATE foods SET
                name = ?, brand = ?, market_tag = ?, category = ?,
                calories_per_100g = ?, protein_per_100g = ?, carbs_per_100g = ?, fat_per_100g = ?,
                fiber_per_100g = ?, sodium_mg_per_100g = ?,
                default_state = ?, cooked_weight_ratio = ?, unit_name = ?, unit_grams = ?,
                barcode = ?, serving_label = ?, serving_grams = ?, source = ?, is_estimated = ?,
                search_norm = ?
            WHERE id = ?
            """,
            (
                merged["name"],
                merged["brand"],
                merged["market_tag"],
                merged["category"],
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
                barcode,
                serving_label,
                serving_grams,
                source,
                is_estimated,
                search_norm,
                food_id,
            ),
        )
        if "is_favorite" in patch and patch["is_favorite"] is not None:
            if patch["is_favorite"]:
                conn.execute(
                    """
                    INSERT INTO user_food_favorites (user_id, food_id, created_at)
                    VALUES (?, ?, ?) ON CONFLICT(user_id, food_id) DO NOTHING
                    """,
                    (user_id, food_id, now_iso()),
                )
            else:
                conn.execute(
                    "DELETE FROM user_food_favorites WHERE user_id = ? AND food_id = ?",
                    (user_id, food_id),
                )

        fav_row = conn.execute(
            "SELECT food_id FROM user_food_favorites WHERE user_id = ? AND food_id = ?",
            (user_id, food_id),
        ).fetchone()
        updated = conn.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        return _row_to_food(updated, is_fav=(fav_row is not None))


@router.delete("/{food_id}")
def delete_food(
    food_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    is_admin = bool(current_user.get("is_admin"))
    with get_conn() as conn:
        row = conn.execute("SELECT id, user_id FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        owner_id = row["user_id"]
        if owner_id is None and not is_admin:
            raise HTTPException(status_code=403, detail="Ortak katalog besinleri silinemez.")
        if owner_id is not None and int(owner_id) != user_id:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        conn.execute("DELETE FROM foods WHERE id = ?", (food_id,))
    return {"status": "deleted", "id": food_id}


@router.post("/{food_id}/favorite", response_model=FoodResponse)
def toggle_favorite(
    food_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM foods WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
            (food_id, user_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Besin bulunamadı (id={food_id}).")
        existing = conn.execute(
            "SELECT food_id FROM user_food_favorites WHERE user_id = ? AND food_id = ?",
            (user_id, food_id),
        ).fetchone()
        if existing is not None:
            conn.execute(
                "DELETE FROM user_food_favorites WHERE user_id = ? AND food_id = ?",
                (user_id, food_id),
            )
            is_fav = False
        else:
            conn.execute(
                "INSERT INTO user_food_favorites (user_id, food_id, created_at) VALUES (?, ?, ?)",
                (user_id, food_id, now_iso()),
            )
            is_fav = True
        return _row_to_food(row, is_fav=is_fav)
