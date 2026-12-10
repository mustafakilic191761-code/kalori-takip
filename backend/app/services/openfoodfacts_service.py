"""Open Food Facts live barcode lookup & Turkish market search service."""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_OFF_HEADERS = {
    "User-Agent": "KaloriTakip/2.0 (https://kalori-takip.onrender.com; nutrition-app)",
    "Accept": "application/json",
}
_OFF_TIMEOUT = 8.0
_GRAMS_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:g|gr|gram|ml)\b", re.IGNORECASE)


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        v = float(str(val).replace(",", "."))
        return v if v >= 0 else default
    except (TypeError, ValueError):
        return default


def _parse_serving(product: dict[str, Any]) -> tuple[str, float]:
    raw_label = str(product.get("serving_size") or "").strip()
    qty = _safe_float(product.get("serving_quantity"), 0.0)
    if qty <= 0 and raw_label:
        m = _GRAMS_RE.search(raw_label)
        if m:
            qty = _safe_float(m.group(1), 0.0)
    if qty <= 0 or qty > 5000:
        qty = 100.0
    label = raw_label[:60] if raw_label else (f"1 porsiyon ({int(round(qty))}g)" if qty != 100.0 else "100g")
    return label, round(qty, 1)


def _parse_off_product(product: dict[str, Any], fallback_barcode: str = "") -> dict[str, Any] | None:
    if not isinstance(product, dict):
        return None
    name = (
        str(product.get("product_name_tr") or "").strip()
        or str(product.get("product_name") or "").strip()
        or str(product.get("generic_name_tr") or "").strip()
        or str(product.get("generic_name") or "").strip()
    )
    if not name or len(name) < 2:
        return None

    brand = str(product.get("brands") or "").split(",")[0].strip()[:80]
    barcode = str(product.get("code") or fallback_barcode or "").strip()[:32]
    nutr = product.get("nutriments") or {}
    if not isinstance(nutr, dict):
        return None

    kcal = _safe_float(nutr.get("energy-kcal_100g"), -1.0)
    if kcal < 0:
        kj = _safe_float(nutr.get("energy-kj_100g"), -1.0)
        if kj >= 0:
            kcal = round(kj / 4.184, 1)
    protein = _safe_float(nutr.get("proteins_100g"), 0.0)
    carbs = _safe_float(nutr.get("carbohydrates_100g"), 0.0)
    fat = _safe_float(nutr.get("fat_100g"), 0.0)
    fiber = _safe_float(nutr.get("fiber_100g"), 0.0)

    sodium_g = _safe_float(nutr.get("sodium_100g"), -1.0)
    if sodium_g >= 0:
        sodium_mg = round(sodium_g * 1000.0, 1)
    else:
        salt_g = _safe_float(nutr.get("salt_100g"), 0.0)
        sodium_mg = round(salt_g * 393.0, 1)

    if kcal < 0:
        if protein == 0 and carbs == 0 and fat == 0:
            return None
        kcal = round(protein * 4.0 + carbs * 4.0 + fat * 9.0, 1)

    if kcal > 950 or protein > 100 or carbs > 100 or fat > 100:
        return None

    serving_label, serving_grams = _parse_serving(product)
    full_name = name if (not brand or brand.lower() in name.lower()) else f"{brand} {name}"
    return {
        "name": full_name[:180],
        "brand": brand,
        "barcode": barcode,
        "category": "Market",
        "calories_per_100g": round(kcal, 1),
        "protein_per_100g": round(protein, 1),
        "carbs_per_100g": round(carbs, 1),
        "fat_per_100g": round(fat, 1),
        "fiber_per_100g": round(min(fiber, 100.0), 1),
        "sodium_mg_per_100g": round(min(sodium_mg, 50000.0), 1),
        "serving_label": serving_label,
        "serving_grams": serving_grams,
        "source": "openfoodfacts",
        "is_estimated": False,
    }


def lookup_openfoodfacts_barcode(barcode: str) -> dict[str, Any] | None:
    """Lookup a single barcode on Open Food Facts v2 API (8s timeout; returns None on miss/error)."""
    clean_code = re.sub(r"\s+", "", str(barcode or ""))
    if not clean_code or len(clean_code) < 4:
        return None
    url = f"https://world.openfoodfacts.org/api/v2/product/{clean_code}.json"
    try:
        with httpx.Client(timeout=_OFF_TIMEOUT, headers=_OFF_HEADERS, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return None
            data = resp.json()
            if data.get("status") != 1:
                return None
            return _parse_off_product(data.get("product") or {}, fallback_barcode=clean_code)
    except Exception as exc:
        logger.warning("Open Food Facts barcode lookup failed (%s): %s", clean_code, exc)
        return None


def search_openfoodfacts_tr(query: str, limit: int = 15) -> list[dict[str, Any]]:
    """Live Turkish market search on Open Food Facts TR (never raises; returns [] on timeout/error)."""
    q = (query or "").strip()
    if len(q) < 2:
        return []
    url = "https://tr.openfoodfacts.org/cgi/search.pl"
    params = {
        "search_terms": q,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": max(5, min(limit, 30)),
        "fields": "code,product_name,product_name_tr,brands,nutriments,serving_size,serving_quantity",
    }
    try:
        with httpx.Client(timeout=_OFF_TIMEOUT, headers=_OFF_HEADERS, follow_redirects=True) as client:
            resp = client.get(url, params=params)
            if resp.status_code != 200:
                return []
            data = resp.json()
    except Exception as exc:
        logger.warning("Open Food Facts TR search failed (%r): %s", q, exc)
        return []

    products = data.get("products") or []
    results: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for prod in products:
        parsed = _parse_off_product(prod)
        if not parsed:
            continue
        dedup_key = parsed["barcode"] or parsed["name"].lower()
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        results.append(parsed)
        if len(results) >= limit:
            break
    return results
