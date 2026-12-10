"""Build 3,000+ Turkish foods catalog (Open Food Facts TR + Curated Esnaf/Pastane/Sokak/Zincir).

Outputs:
    backend/app/data/foods_catalog_tr.json

Each entry schema:
    {
        "name": str,
        "category": str,
        "kcal": float,
        "protein": float,
        "carbs": float,
        "fat": float,
        "fiber": float,
        "brand": str,
        "barcode": str,
        "serving_label": str,
        "serving_grams": float,
        "is_estimated": int,  # 1 = esnaf/pastane/sokak/ev/zincir taslak porsiyon, 0 = paketli/temel
        "source": str,        # "openfoodfacts_tr" | "curated_tr"
    }
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = PROJECT_ROOT / "backend" / "app" / "data" / "foods_catalog_tr.json"

USER_AGENT = "KaloriTakip/2.0 (Turkey Nutrition Catalog; https://github.com/mustafakilic191761-code/kalori-takip)"

# ---------------------------------------------------------------------------
# Normalization & Quality Validation Helpers
# ---------------------------------------------------------------------------

_TR_MAP = str.maketrans({
    "İ": "i", "I": "i", "ı": "i",
    "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u",
    "Ş": "s", "ş": "s",
    "Ö": "o", "ö": "o",
    "Ç": "c", "ç": "c",
})


def normalize_tr(text: str) -> str:
    s = unicodedata.normalize("NFC", text or "").translate(_TR_MAP)
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def atwater_ok(kcal: float, p: float, c: float, f: float, fiber: float = 0.0) -> bool:
    if not (0.0 <= kcal <= 950.0):
        return False
    if not (0.0 <= p <= 100.0 and 0.0 <= c <= 100.0 and 0.0 <= f <= 100.0 and 0.0 <= fiber <= 85.0):
        return False
    if p + c + f > 106.0:
        return False
    if kcal < 50.0:
        return (p * 4 + c * 4 + f * 9) <= 105.0
    atwater = p * 4.0 + c * 4.0 + f * 9.0
    net_atwater = p * 4.0 + max(0.0, c - fiber) * 4.0 + fiber * 2.0 + f * 9.0
    eu_atwater = atwater + fiber * 2.0
    best_diff = min(abs(kcal - atwater), abs(kcal - net_atwater), abs(kcal - eu_atwater))
    return best_diff <= max(50.0, kcal * 0.22)


def make_item(
    name: str,
    category: str,
    kcal: float,
    protein: float,
    carbs: float,
    fat: float,
    fiber: float = 0.0,
    brand: str = "",
    barcode: str = "",
    serving_label: str = "100g",
    serving_grams: float = 100.0,
    is_estimated: int = 1,
    source: str = "curated_tr",
) -> dict[str, Any]:
    kcal_r = round(float(kcal), 1)
    p_r = round(float(protein), 1)
    c_r = round(float(carbs), 1)
    f_r = round(float(fat), 1)
    fib_r = round(max(0.0, float(fiber)), 1)
    sg = round(max(1.0, min(2000.0, float(serving_grams))), 1)
    # Auto-align kcal gently if a handcrafted item drifted slightly from Atwater
    if not atwater_ok(kcal_r, p_r, c_r, f_r, fib_r):
        kcal_r = round(p_r * 4.0 + c_r * 4.0 + f_r * 9.0, 1)
    return {
        "name": re.sub(r"\s+", " ", name).strip(),
        "category": category.strip(),
        "kcal": kcal_r,
        "protein": p_r,
        "carbs": c_r,
        "fat": f_r,
        "fiber": fib_r,
        "brand": re.sub(r"\s+", " ", brand).strip()[:80],
        "barcode": re.sub(r"\D", "", barcode)[:14],
        "serving_label": re.sub(r"\s+", " ", serving_label).strip()[:60] or f"1 porsiyon ({int(round(sg))}g)",
        "serving_grams": sg,
        "is_estimated": 1 if is_estimated else 0,
        "source": source,
    }


def _calc_kcal(p: float, c: float, f: float) -> float:
    return round(p * 4.0 + c * 4.0 + f * 9.0, 1)


def _blend(base: tuple[float, float, float, float], delta: tuple[float, float, float, float]) -> tuple[float, float, float, float, float]:
    p = max(0.0, round(base[0] + delta[0], 1))
    c = max(0.0, round(base[1] + delta[1], 1))
    f = max(0.0, round(base[2] + delta[2], 1))
    fib = max(0.0, round(base[3] + delta[3], 1))
    return (_calc_kcal(p, c, f), p, c, f, fib)


# ---------------------------------------------------------------------------
# PART 1: Curated Turkish Everyday, Pastane, Sokak, Esnaf, Zincir & Fit Foods
# ---------------------------------------------------------------------------

def build_curated_turkish_foods() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def add(
        name: str,
        category: str,
        p: float,
        c: float,
        f: float,
        fiber: float = 0.0,
        serving_label: str = "1 porsiyon (100g)",
        serving_grams: float = 100.0,
        brand: str = "",
        is_estimated: int = 1,
        kcal: float | None = None,
    ) -> None:
        k = kcal if kcal is not None else _calc_kcal(p, c, f)
        items.append(
            make_item(
                name=name,
                category=category,
                kcal=k,
                protein=p,
                carbs=c,
                fat=f,
                fiber=fiber,
                brand=brand,
                barcode="",
                serving_label=serving_label,
                serving_grams=serving_grams,
                is_estimated=is_estimated,
                source="curated_tr",
            )
        )

    # =====================================================================
    # 1. PASTANE & FIRIN (pastane_firin) — ~320+ kalem
    # =====================================================================
    cat_p = "pastane_firin"

    # 1a. Ekler çeşitleri (Mini / Standart / Büyük)
    ekler_flavors = [
        ("Sade / Klasik", (5.8, 34.0, 16.5, 0.8)),
        ("Çikolatalı", (6.0, 36.5, 18.0, 1.5)),
        ("Bitter Çikolatalı", (6.2, 33.5, 18.5, 2.2)),
        ("Beyaz Çikolatalı", (5.6, 38.5, 19.0, 0.5)),
        ("Antep Fıstıklı", (7.0, 34.0, 20.5, 1.8)),
        ("Fındıklı", (6.5, 34.5, 20.0, 1.6)),
        ("Frambuazlı", (5.4, 37.0, 15.5, 1.4)),
        ("Çilekli", (5.3, 36.5, 15.0, 1.2)),
        ("Karamelli", (5.5, 39.0, 17.5, 0.6)),
        ("Lotus Biscoff", (5.8, 40.0, 19.5, 0.9)),
        ("Kahveli / Tiramisulu", (5.8, 35.0, 17.0, 1.0)),
        ("Oreo'lu", (5.9, 39.5, 18.5, 1.2)),
        ("Muzlu", (5.4, 36.5, 15.8, 1.1)),
        ("Limonlu", (5.2, 37.5, 14.8, 0.7)),
        ("Hindistan Cevizli", (5.6, 36.0, 19.0, 1.8)),
        ("Kestaneli", (5.5, 38.0, 16.0, 1.5)),
        ("Yaban Mersinli", (5.3, 36.8, 15.2, 1.3)),
        ("Profiterol Soslu", (6.1, 37.0, 18.5, 1.5)),
    ]
    for flav, (p, c, f, fib) in ekler_flavors:
        add(f"Ekler ({flav})", cat_p, p, c, f, fib, "1 adet (55g)", 55, "Pastane")
        add(f"Mini Ekler ({flav})", cat_p, p, c, f, fib, "1 adet (30g)", 30, "Pastane")
        add(f"Büyük Boy Ekler ({flav})", cat_p, p, c, f, fib, "1 adet (80g)", 80, "Pastane")

    # 1b. Kır Pidesi çeşitleri
    kir_pide_flavors = [
        ("Kıymalı", (11.2, 34.0, 11.5, 1.8)),
        ("Patatesli", (6.8, 42.0, 9.5, 2.5)),
        ("Beyaz Peynirli", (10.5, 35.0, 11.0, 1.6)),
        ("Ispanaklı", (7.8, 36.5, 9.0, 2.8)),
        ("Ispanaklı Peynirli", (9.2, 35.5, 10.2, 2.4)),
        ("Kaşarlı", (11.5, 35.0, 13.0, 1.5)),
        ("Sucuklu Kaşarlı", (12.0, 33.5, 15.5, 1.5)),
        ("Kavurmalı", (13.0, 32.5, 15.0, 1.5)),
        ("Kuşbaşılı", (12.5, 33.0, 12.0, 1.6)),
        ("Mantarlı Kaşarlı", (9.8, 35.5, 11.0, 2.0)),
        ("Tavuklu", (11.8, 34.0, 9.8, 1.6)),
        ("Patlıcanlı", (7.0, 37.5, 10.5, 2.6)),
        ("Karışık", (11.8, 33.5, 14.2, 1.6)),
    ]
    for flav, (p, c, f, fib) in kir_pide_flavors:
        add(f"Kır Pidesi ({flav})", cat_p, p, c, f, fib, "1 adet (180g)", 180, "Fırın / Esnaf")
        add(f"Kır Pidesi ({flav}, Yarım)", cat_p, p, c, f, fib, "yarım adet (90g)", 90, "Fırın / Esnaf")

    # 1c. Poğaça & Açma & Simit & Boyoz & Çörek çeşitleri
    pogacalar = [
        ("Sade Pastane Poğaçası", 7.8, 46.0, 16.5, 1.8, 85),
        ("Peynirli Poğaça", 9.5, 43.0, 17.5, 1.8, 90),
        ("Patatesli Poğaça", 7.2, 47.0, 15.5, 2.2, 95),
        ("Zeytinli Poğaça", 7.6, 44.0, 18.0, 2.1, 90),
        ("Kaşarlı Poğaça", 10.2, 42.5, 18.5, 1.6, 90),
        ("Dereotlu Peynirli Poğaça", 9.6, 41.5, 18.5, 2.0, 85),
        ("Kıymalı Poğaça", 10.5, 41.0, 18.0, 1.8, 95),
        ("Sucuklu Kaşarlı Poğaça", 10.8, 41.0, 20.0, 1.6, 95),
        ("Karaköy Poğaçası", 8.2, 45.0, 20.5, 1.7, 90),
        ("Tereyağlı Mayalı Poğaça", 8.0, 45.5, 19.0, 1.8, 85),
        ("Tam Buğday Peynirli Poğaça", 10.2, 39.5, 13.5, 4.5, 85),
        ("Susamlı Sandviç Poğaça", 8.5, 46.5, 15.0, 2.2, 90),
        ("Sade Açma", 7.5, 48.0, 17.5, 1.8, 100),
        ("Zeytinli Açma", 7.6, 46.0, 19.0, 2.2, 105),
        ("Peynirli Açma", 9.2, 45.0, 18.5, 1.8, 105),
        ("Kaşarlı Açma", 10.0, 44.5, 19.5, 1.7, 105),
        ("Çikolatalı Açma", 7.4, 50.0, 19.5, 2.0, 105),
        ("Patatesli Açma", 7.0, 48.5, 16.5, 2.2, 105),
        ("Tahinli Açma", 8.4, 46.0, 21.5, 2.6, 110),
        ("Haşhaşlı Açma", 8.2, 47.0, 19.5, 2.4, 105),
        ("Susamlı Açma", 8.0, 47.5, 18.5, 2.2, 100),
        ("Sokak Simidi (Susamlı)", 9.6, 56.0, 6.2, 3.2, 100),
        ("Ankara Simidi (Pekmezli)", 9.8, 57.0, 5.8, 3.3, 100),
        ("İzmir Gevreği", 9.7, 56.5, 6.0, 3.2, 100),
        ("Pastane Tereyağlı Simit", 8.8, 52.0, 14.5, 2.5, 95),
        ("Kaşarlı Fırın Simit", 11.8, 49.0, 11.5, 2.6, 130),
        ("Krem Peynirli Simit", 10.2, 48.5, 12.0, 2.5, 130),
        ("Zeytinli Simit", 9.4, 52.0, 9.5, 3.1, 115),
        ("Tam Buğday Simit", 10.5, 50.0, 5.5, 6.2, 100),
        ("İzmir Boyozu (Sade)", 7.2, 45.0, 22.0, 1.8, 70),
        ("İzmir Boyozu (Ispanaklı)", 7.8, 43.0, 20.5, 2.5, 80),
        ("İzmir Boyozu (Peynirli)", 9.0, 42.0, 21.5, 1.8, 80),
        ("İzmir Boyozu (Çikolatalı)", 7.2, 47.5, 23.0, 2.0, 80),
        ("İzmir Boyozu (Tahinli)", 8.5, 44.0, 24.5, 2.5, 80),
        ("Ay Çöreği", 7.8, 53.0, 16.5, 2.6, 110),
        ("Çatal Çörek (Mahlepli)", 8.2, 51.0, 21.0, 2.0, 45),
        ("Tahinli Çörek", 8.8, 49.0, 22.0, 2.8, 120),
        ("Haşhaşlı Çörek", 8.5, 50.0, 19.5, 2.6, 110),
        ("Paskalya Çöreği", 8.2, 54.0, 14.5, 1.9, 100),
        ("Ramazan Pidesi (Sade)", 8.8, 54.0, 2.2, 2.4, 75),
        ("Ramazan Pidesi (Yumurtalı Susamlı)", 9.5, 52.5, 3.8, 2.5, 75),
        ("Pide Ekmeği (Tırnaklı)", 8.6, 53.5, 1.8, 2.3, 100),
        ("Trabzon Ekmeği (Ekşi Mayalı)", 8.5, 50.5, 1.5, 3.0, 50),
        ("Köy Ekmeği (Ekşi Mayalı)", 8.8, 49.5, 1.6, 3.5, 50),
        ("Çavdar Ekmeği (Fırın)", 8.4, 46.0, 1.8, 6.2, 40),
        ("Mısır Ekmeği (Karadeniz)", 7.2, 48.0, 6.5, 3.4, 60),
        ("Bazlama (Fırın)", 8.5, 51.0, 2.0, 2.5, 150),
        ("Lavaş Ekmeği (Fırın)", 8.8, 53.0, 2.5, 2.4, 65),
        ("Tandır Ekmeği", 9.0, 52.0, 1.8, 2.8, 100),
        ("Baget Ekmek", 9.2, 54.5, 1.6, 2.4, 60),
        ("Ciabatta Ekmeği", 8.8, 52.0, 3.2, 2.5, 80),
        ("Hamburger Ekmeği (Fırın)", 8.5, 50.5, 5.2, 2.2, 70),
        ("Sandviç Ekmeği (Fırın)", 8.8, 52.0, 3.8, 2.3, 80),
        ("Sade Kruvasan (Pastane)", 8.2, 45.0, 22.5, 2.0, 65),
        ("Çikolatalı Kruvasan", 8.0, 47.0, 24.0, 2.4, 80),
        ("Antep Fıstıklı Kruvasan", 9.0, 44.0, 26.0, 2.5, 90),
        ("Peynirli Kruvasan", 10.5, 41.0, 22.5, 1.8, 85),
        ("Susamlı Galeta", 10.5, 68.0, 8.5, 4.0, 15),
        ("Kepekli Grissini", 11.2, 63.0, 7.5, 7.5, 12),
    ]
    for nm, p, c, f, fib, sg in pogacalar:
        add(nm, cat_p, p, c, f, fib, f"1 adet ({sg}g)", sg, "Pastane / Fırın")

    # 1d. Börek çeşitleri
    borek_types = [
        ("Su Böreği", [("Peynirli", 10.2, 31.0, 14.5, 1.4, 150), ("Kıymalı", 11.5, 29.5, 15.5, 1.4, 150)]),
        ("Kol Böreği", [("Kıymalı", 10.8, 33.0, 16.5, 1.6, 160), ("Peynirli", 9.8, 34.0, 16.0, 1.5, 160), ("Patatesli", 6.8, 40.5, 14.5, 2.2, 160), ("Ispanaklı", 7.8, 35.5, 14.0, 2.6, 160)]),
        ("Tepsi Böreği", [("Peynirli", 9.6, 33.5, 15.0, 1.5, 150), ("Kıymalı", 10.8, 32.0, 16.0, 1.5, 150), ("Patatesli", 6.6, 39.5, 13.8, 2.1, 150), ("Ispanaklı", 7.6, 34.5, 13.2, 2.5, 150)]),
        ("Sarıyer Böreği", [("Kıymalı Kuşüzümlü", 10.2, 34.5, 18.0, 1.8, 170), ("Peynirli", 9.4, 35.0, 17.5, 1.5, 170), ("Patatesli", 6.5, 41.0, 16.0, 2.1, 170)]),
        ("Boşnak Böreği", [("Kıymalı", 10.5, 34.0, 17.0, 1.6, 160), ("Patatesli", 6.6, 40.5, 15.5, 2.2, 160), ("Ispanaklı", 7.5, 36.0, 14.5, 2.6, 160), ("Peynirli", 9.5, 35.0, 16.0, 1.5, 160)]),
        ("Gül Böreği", [("Peynirli", 9.5, 34.0, 15.5, 1.5, 120), ("Kıymalı", 10.6, 32.5, 16.5, 1.5, 120), ("Patatesli", 6.6, 40.0, 14.2, 2.1, 120)]),
        ("Sigara Böreği", [("Peynirli", 10.5, 32.0, 18.5, 1.4, 35), ("Patatesli", 6.5, 39.0, 17.0, 2.0, 35), ("Kıymalı", 11.2, 30.5, 19.5, 1.4, 35)]),
    ]
    for btype, variants in borek_types:
        for var, p, c, f, fib, sg in variants:
            unit = "1 adet" if sg <= 120 else "1 porsiyon"
            add(f"{btype} ({var})", cat_p, p, c, f, fib, f"{unit} ({sg}g)", sg, "Börekçi / Pastane")

    extra_boreks = [
        ("Kürt Böreği (Sade)", 7.2, 43.0, 19.5, 1.8, 160),
        ("Kürt Böreği (Pudra Şekerli)", 6.8, 47.5, 18.5, 1.7, 170),
        ("Talaş Böreği (Etli)", 10.5, 32.0, 19.5, 1.6, 140),
        ("Talaş Böreği (Tavuklu)", 10.2, 32.5, 17.5, 1.6, 140),
        ("Paçanga Böreği (Pastırmalı Kaşarlı)", 12.2, 29.0, 21.5, 1.4, 90),
        ("Çi Börek (Eskişehir Kıymalı)", 10.5, 33.5, 18.0, 1.5, 85),
        ("Avcı Böreği", 10.2, 33.0, 19.0, 1.6, 110),
        ("Laz Böreği (Muhallebili Şerbetli)", 5.8, 48.0, 14.5, 1.0, 140),
        ("Puf Böreği (Peynirli)", 9.2, 36.0, 18.5, 1.4, 50),
        ("Midye Böreği (Kıymalı)", 10.5, 33.0, 17.0, 1.5, 100),
        ("Milföy Börek (Peynirli)", 8.8, 36.0, 22.5, 1.5, 80),
        ("Milföy Börek (Sosisli)", 9.5, 34.0, 24.0, 1.4, 85),
    ]
    for nm, p, c, f, fib, sg in extra_boreks:
        add(nm, cat_p, p, c, f, fib, f"1 porsiyon ({sg}g)", sg, "Börekçi / Pastane")

    # 1e. Şerbetli Tatlılar
    serbetli = [
        ("Fıstıklı Baklava", 6.8, 52.0, 22.0, 2.2, "1 dilim (40g)", 40),
        ("Fıstıklı Baklava (Porsiyon)", 6.8, 52.0, 22.0, 2.2, "1 porsiyon / 4 dilim (160g)", 160),
        ("Cevizli Baklava", 6.2, 53.0, 21.0, 2.0, "1 dilim (40g)", 40),
        ("Cevizli Ev Baklavası", 6.0, 52.5, 20.0, 2.0, "1 dilim (45g)", 45),
        ("Fındıklı Baklava", 6.3, 52.0, 21.5, 2.1, "1 dilim (40g)", 40),
        ("Soğuk Baklava (Fıstıklı Çikolatalı)", 6.5, 44.0, 18.5, 1.8, "1 dilim (55g)", 55),
        ("Soğuk Baklava (Cevizli)", 6.0, 44.5, 18.0, 1.7, "1 dilim (55g)", 55),
        ("Şöbiyet (Kaymaklı Fıstıklı)", 6.6, 48.0, 23.0, 1.9, "1 adet (45g)", 45),
        ("Havuç Dilimi Baklava", 6.8, 51.0, 22.5, 2.1, "1 dilim (100g)", 100),
        ("Havuç Dilimi Baklava (Dondurmalı)", 6.2, 46.0, 19.5, 1.8, "1 porsiyon (150g)", 150),
        ("Midye Baklava (Fıstıklı)", 7.2, 49.0, 23.5, 2.2, "1 adet (45g)", 45),
        ("Fıstıklı Dolama / Sarma", 8.5, 44.0, 26.5, 2.8, "1 adet (35g)", 35),
        ("Bülbül Yuvası", 6.8, 50.0, 22.5, 2.0, "1 adet (40g)", 40),
        ("Künefe (Sade)", 7.5, 45.0, 16.5, 1.4, "1 porsiyon (180g)", 180),
        ("Künefe (Kaymaklı)", 7.2, 41.5, 20.0, 1.3, "1 porsiyon (200g)", 200),
        ("Künefe (Dondurmalı)", 6.8, 42.0, 15.5, 1.2, "1 porsiyon (220g)", 220),
        ("Gaziantep Katmeri (Fıstıklı Kaymaklı)", 7.5, 43.0, 23.0, 2.2, "1 porsiyon (160g)", 160),
        ("Tel Kadayıf (Cevizli)", 5.8, 53.0, 17.0, 1.8, "1 porsiyon (140g)", 140),
        ("Fıstıklı Burma Kadayıf", 7.2, 50.0, 21.5, 2.2, "1 dilim (65g)", 65),
        ("Ekmek Kadayıfı (Kaymaklı)", 5.2, 49.0, 13.5, 1.2, "1 porsiyon (180g)", 180),
        ("Tulumba Tatlısı", 4.2, 54.0, 14.5, 1.2, "1 adet (30g)", 30),
        ("Halka Tatlısı", 4.4, 53.5, 15.5, 1.3, "1 adet (85g)", 85),
        ("İzmir Lokması (Şerbetli)", 4.0, 52.0, 15.0, 1.1, "1 porsiyon / 5 adet (100g)", 100),
        ("Şekerpare", 4.8, 55.0, 13.5, 1.4, "1 adet (45g)", 45),
        ("Revani", 5.2, 52.0, 11.5, 1.3, "1 dilim (110g)", 110),
        ("Kalburabastı (Cevizli)", 5.4, 52.5, 17.5, 1.8, "1 adet (55g)", 55),
        ("Kemalpaşa Tatlısı (Şerbetli)", 5.8, 49.0, 9.5, 1.0, "1 adet (35g)", 35),
        ("Şambali Tatlısı", 5.2, 56.0, 9.5, 1.5, "1 dilim (120g)", 120),
        ("İrmik Helvası (Sade)", 5.0, 48.0, 13.5, 1.5, "1 porsiyon (120g)", 120),
        ("İrmik Helvası (Dondurmalı)", 4.8, 42.0, 12.0, 1.2, "1 porsiyon (160g)", 160),
        ("Un Helvası", 4.5, 49.0, 16.5, 1.2, "1 porsiyon (100g)", 100),
        ("Kabak Tatlısı (Tahinli Cevizli)", 3.5, 36.0, 7.5, 2.4, "1 porsiyon (180g)", 180),
        ("Kabak Tatlısı (Sade)", 1.2, 34.0, 0.5, 1.8, "1 porsiyon (160g)", 160),
        ("Ayva Tatlısı (Kaymaklı)", 2.2, 35.0, 5.5, 2.6, "1 yarım (180g)", 180),
        ("Trileçe (Karamelli)", 5.2, 38.0, 9.5, 0.4, "1 dilim (140g)", 140),
        ("Trileçe (Frambuazlı)", 5.0, 36.5, 8.8, 0.8, "1 dilim (140g)", 140),
    ]
    for nm, p, c, f, fib, sl, sg in serbetli:
        add(nm, cat_p, p, c, f, fib, sl, sg, "Pastane / Tatlıcı")

    # 1f. Sütlü Tatlılar, Pastalar, Kekler, Kurabiyeler
    sutlu_pasta = [
        ("Fırın Sütlaç", 3.8, 25.5, 3.6, 0.3, "1 kase (200g)", 200),
        ("Kazandibi", 4.2, 28.0, 4.2, 0.2, "1 porsiyon (160g)", 160),
        ("Tavukgöğsü Tatlısı", 4.5, 27.5, 4.0, 0.2, "1 porsiyon (160g)", 160),
        ("Supangle", 4.4, 27.0, 7.5, 1.2, "1 kase (170g)", 170),
        ("Keşkül (Bademli)", 4.6, 26.0, 6.2, 0.8, "1 kase (180g)", 180),
        ("Sakızlı Muhallebi", 3.6, 24.5, 3.8, 0.2, "1 kase (180g)", 180),
        ("Profiterol (Çikolata Soslu)", 5.5, 31.0, 14.5, 1.2, "1 porsiyon (160g)", 160),
        ("Magnolia (Çilekli)", 4.2, 29.0, 10.5, 0.9, "1 kase (180g)", 180),
        ("Magnolia (Muzlu)", 4.3, 31.0, 10.5, 1.0, "1 kase (180g)", 180),
        ("Magnolia (Oreo'lu)", 4.5, 33.5, 12.0, 1.1, "1 kase (180g)", 180),
        ("Magnolia (Lotus Biscoff)", 4.4, 34.0, 13.0, 0.9, "1 kase (180g)", 180),
        ("San Sebastian Cheesecake", 6.8, 24.5, 23.5, 0.3, "1 dilim (140g)", 140),
        ("San Sebastian Cheesecake (Çikolata Soslu)", 6.5, 29.0, 23.0, 0.8, "1 dilim (165g)", 165),
        ("Limonlu Cheesecake", 5.8, 32.0, 18.5, 0.6, "1 dilim (130g)", 130),
        ("Frambuazlı Cheesecake", 5.8, 31.5, 18.0, 1.0, "1 dilim (130g)", 130),
        ("Tiramisu", 5.5, 30.0, 15.5, 0.8, "1 dilim (140g)", 140),
        ("Aşure (Cevizli Narlı)", 4.2, 32.0, 3.8, 3.5, "1 kase (220g)", 220),
        ("Güllaç (Cevizli)", 4.2, 28.0, 5.2, 0.6, "1 dilim (150g)", 150),
        ("Çikolatalı Yaş Pasta", 5.4, 41.0, 17.5, 1.8, "1 dilim (130g)", 130),
        ("Meyveli Yaş Pasta", 4.8, 38.0, 13.5, 1.2, "1 dilim (130g)", 130),
        ("Fıstıklı Çikolatalı Pasta", 6.2, 40.0, 19.5, 2.0, "1 dilim (130g)", 130),
        ("Red Velvet Pasta", 5.0, 42.0, 18.0, 1.0, "1 dilim (130g)", 130),
        ("Mozaik Pasta", 5.8, 46.0, 18.5, 2.2, "1 dilim (90g)", 90),
        ("Çikolatalı Brownie", 5.8, 47.0, 21.5, 2.6, "1 dilim (80g)", 80),
        ("Sıcak Çikolatalı Sufle", 6.2, 38.0, 19.5, 2.0, "1 porsiyon (120g)", 120),
        ("Islak Kek (Kakaolu)", 5.4, 42.0, 15.5, 1.8, "1 dilim (90g)", 90),
        ("Havuçlu Tarçınlı Cevizli Kek", 5.5, 43.0, 16.5, 2.4, "1 dilim (90g)", 90),
        ("Limonlu Kek", 5.2, 46.0, 14.0, 1.0, "1 dilim (80g)", 80),
        ("Sade Anne Keki", 5.8, 47.0, 13.5, 1.0, "1 dilim (75g)", 75),
        ("Çikolatalı Muffin", 5.5, 47.0, 17.5, 1.8, "1 adet (90g)", 90),
        ("Yaban Mersinli Muffin", 5.2, 48.0, 15.0, 1.6, "1 adet (90g)", 90),
        ("Waffle (Çikolata + Muz + Çilek)", 5.8, 43.0, 14.5, 2.0, "1 tam waffle (220g)", 220),
        ("Pankek (Sade, Ev/Kafe)", 6.8, 34.0, 7.5, 1.2, "1 adet (45g)", 45),
        ("Krep (Sade)", 7.2, 28.0, 7.5, 0.9, "1 adet (60g)", 60),
        ("Un Kurabiyesi", 5.5, 58.0, 24.0, 1.2, "1 adet (30g)", 30),
        ("Elmalı Kurabiye", 5.0, 54.0, 17.5, 2.0, "1 adet (40g)", 40),
        ("Acıbadem Kurabiyesi", 9.5, 52.0, 22.0, 3.2, "1 adet (35g)", 35),
        ("Kavala Kurabiyesi (Bademli)", 6.8, 54.0, 24.5, 2.2, "1 adet (35g)", 35),
        ("Damla Çikolatalı Cookie", 5.8, 58.0, 22.0, 2.2, "1 adet (65g)", 65),
        ("Tuzlu Pastane Kurabiyesi (Çörek Otlu)", 7.5, 50.0, 25.0, 2.0, "1 adet (20g)", 20),
        ("Kandil Simidi (Susamlı)", 8.5, 53.0, 22.0, 2.6, "1 adet (25g)", 25),
        ("Tahinli Kurabiye", 8.0, 51.0, 26.0, 2.8, "1 adet (30g)", 30),
        ("Çatlak Kakaolu Kurabiye", 6.2, 56.0, 18.5, 2.8, "1 adet (35g)", 35),
        ("Donut (Çikolata Kaplı)", 5.5, 50.0, 22.0, 1.6, "1 adet (70g)", 70),
        ("Berliner (Marmelatlı)", 6.0, 48.0, 16.5, 1.4, "1 adet (80g)", 80),
        ("Maraş Dondurması (Sade)", 4.2, 24.5, 8.5, 0.2, "1 top (50g)", 50),
        ("Dondurma (Çikolatalı)", 4.2, 26.0, 9.5, 1.2, "1 top (50g)", 50),
        ("Dondurma (Antep Fıstıklı)", 4.8, 24.0, 11.0, 1.0, "1 top (50g)", 50),
        ("Dondurma (Limonlu Sorbe)", 0.4, 28.0, 0.2, 0.3, "1 top (50g)", 50),
    ]
    for nm, p, c, f, fib, sl, sg in sutlu_pasta:
        add(nm, cat_p, p, c, f, fib, sl, sg, "Pastane / Tatlıcı")

    # =====================================================================
    # 2. SOKAK & ESNAF LEZZETLERİ (sokak_esnaf) — ~360+ kalem
    # =====================================================================
    cat_s = "sokak_esnaf"

    sokak_items = [
        ("Midye Dolma (İç Pilavlı)", 7.8, 22.0, 4.5, 1.0, "1 adet (20g)", 20),
        ("Midye Dolma (10 Adet Porsiyon)", 7.8, 22.0, 4.5, 1.0, "10 adet (200g)", 200),
        ("Midye Tava (Tarator Soslu)", 12.5, 18.0, 14.5, 0.8, "1 porsiyon (160g)", 160),
        ("Midye Tava Ekmek Arası", 10.8, 32.0, 11.0, 1.6, "yarım ekmek (220g)", 220),
        ("Kokoreç (Çeyrek Ekmek)", 13.0, 27.0, 13.5, 1.4, "çeyrek ekmek (140g)", 140),
        ("Kokoreç (Yarım Ekmek, İstanbul Usulü)", 13.5, 25.0, 14.5, 1.4, "yarım ekmek (240g)", 240),
        ("Kokoreç (Yarım Ekmek, İzmir Usulü)", 14.0, 24.5, 15.0, 1.3, "yarım ekmek (240g)", 240),
        ("Kokoreç (Tam Ekmek)", 13.5, 26.5, 14.0, 1.5, "tam ekmek (380g)", 380),
        ("Kokoreç (Porsiyon / Ekmeksiz)", 17.5, 2.5, 21.0, 0.5, "1 porsiyon (160g)", 160),
        ("Nohutlu Pilav (Sokak Arabası)", 4.6, 28.5, 5.2, 2.2, "1 porsiyon (280g)", 280),
        ("Tavuklu Pilav (Sokak Arabası)", 8.5, 25.0, 5.5, 0.8, "1 porsiyon (300g)", 300),
        ("Tavuklu Nohutlu Pilav", 8.2, 26.0, 5.5, 1.8, "1 porsiyon (320g)", 320),
        ("Ciğerli Pilav", 9.0, 24.5, 6.8, 0.9, "1 porsiyon (300g)", 300),
        ("Kavurmalı Pilav", 9.2, 24.0, 9.5, 0.7, "1 porsiyon (300g)", 300),
        ("Et Tantuni (Lavaş Dürüm)", 12.0, 24.0, 11.5, 1.6, "1 dürüm (190g)", 190),
        ("Et Tantuni (Somun Ekmek)", 11.0, 29.0, 10.5, 1.8, "yarım ekmek (220g)", 220),
        ("Yoğurtlu Et Tantuni", 10.5, 20.0, 10.5, 1.4, "1 porsiyon (280g)", 280),
        ("Tavuk Tantuni (Lavaş Dürüm)", 12.5, 24.5, 9.0, 1.6, "1 dürüm (190g)", 190),
        ("Tavuk Tantuni (Somun Ekmek)", 11.5, 29.5, 8.2, 1.8, "yarım ekmek (220g)", 220),
        ("Yoğurtlu Tavuk Tantuni", 11.0, 20.5, 8.5, 1.4, "1 porsiyon (280g)", 280),
        ("Islak Hamburger (Taksim Usulü)", 11.2, 28.5, 11.5, 1.5, "1 adet (125g)", 125),
        ("Kumpir (Sade Kaşar Tereyağlı)", 5.8, 19.5, 7.5, 2.0, "1 adet (380g)", 380),
        ("Kumpir (Karışık Bol Malzemeli)", 6.2, 18.0, 9.5, 2.4, "1 adet (520g)", 520),
        ("Kumpir (Ton Balıklı Mısırlı)", 8.5, 18.5, 7.2, 2.1, "1 adet (450g)", 450),
        ("Çiğ Köfte Dürüm (Standart)", 5.6, 36.0, 5.5, 3.8, "1 dürüm (180g)", 180),
        ("Çiğ Köfte Dürüm (Mega / Çift Lavaş)", 5.8, 37.5, 5.8, 3.9, "1 mega dürüm (260g)", 260),
        ("Çiğ Köfte Dürüm (Doritoslu)", 5.8, 39.0, 8.5, 3.8, "1 dürüm (210g)", 210),
        ("Çiğ Köfte Porsiyon (Sade)", 5.4, 32.0, 6.2, 4.2, "1 porsiyon (200g)", 200),
        ("Balık Ekmek (Uskumru, Eminönü)", 13.0, 26.0, 8.5, 1.6, "yarım ekmek (250g)", 250),
        ("Balık Ekmek (Hamsi Tava)", 12.2, 28.0, 9.5, 1.6, "yarım ekmek (240g)", 240),
        ("Köfte Ekmek (Yarım Ekmek)", 12.8, 27.0, 10.5, 1.6, "yarım ekmek (230g)", 230),
        ("Köfte Ekmek (Tam Ekmek)", 12.5, 30.0, 10.0, 1.8, "tam ekmek (340g)", 340),
        ("Sucuk Ekmek (Izgara)", 11.5, 28.0, 15.5, 1.6, "yarım ekmek (220g)", 220),
        ("Ciğer Ekmek (Arnavut Ciğeri)", 13.5, 26.5, 10.0, 1.7, "yarım ekmek (230g)", 230),
        ("İzmir Kumru (Klasik)", 12.5, 29.0, 13.5, 1.6, "1 adet (260g)", 260),
        ("İzmir Kumru (Bol Malzemeli)", 13.0, 28.0, 15.0, 1.6, "1 adet (310g)", 310),
        ("Ayvalık Tostu (Karışık)", 11.2, 31.0, 14.0, 1.8, "1 adet (280g)", 280),
        ("Bazlama Tost (Kaşarlı)", 12.0, 35.0, 11.5, 2.0, "1 adet (210g)", 210),
        ("Bazlama Tost (Sucuklu Kaşarlı)", 12.8, 31.5, 15.5, 1.9, "1 adet (240g)", 240),
        ("Bazlama Tost (Kavurmalı Kaşarlı)", 14.5, 30.0, 15.0, 1.8, "1 adet (250g)", 250),
        ("Kaşarlı Tost (Büfe)", 12.2, 34.0, 12.5, 1.8, "1 adet (160g)", 160),
        ("Karışık Tost (Sucuk + Kaşar)", 12.8, 31.0, 15.5, 1.7, "1 adet (190g)", 190),
        ("Yengen Tost", 12.0, 30.0, 15.5, 1.8, "1 adet (230g)", 230),
        ("Patso (Patatesli Sandviç)", 5.8, 39.0, 10.5, 2.8, "1 adet (240g)", 240),
        ("Patso (Sosisli Kaşarlı)", 8.5, 34.0, 13.5, 2.4, "1 adet (280g)", 280),
        ("Goralı Sandviç", 10.2, 30.0, 14.5, 1.6, "1 adet (240g)", 240),
        ("Sosisli Sandviç (Büfe)", 9.5, 31.0, 12.5, 1.6, "1 adet (170g)", 170),
        ("Gözleme (Beyaz Peynirli)", 10.2, 35.0, 10.5, 1.8, "1 adet (200g)", 200),
        ("Gözleme (Kaşarlı)", 11.5, 34.5, 12.5, 1.6, "1 adet (200g)", 200),
        ("Gözleme (Patatesli)", 6.5, 41.0, 9.5, 2.4, "1 adet (210g)", 210),
        ("Gözleme (Ispanaklı Peynirli)", 9.0, 34.0, 10.0, 2.6, "1 adet (210g)", 210),
        ("Gözleme (Kıymalı)", 11.5, 33.0, 12.0, 1.8, "1 adet (220g)", 220),
        ("Gözleme (Sucuklu Kaşarlı)", 12.2, 32.5, 15.0, 1.6, "1 adet (220g)", 220),
        ("Gözleme (Kavurmalı)", 13.5, 31.0, 14.5, 1.6, "1 adet (220g)", 220),
        ("Gözleme (Çikolatalı Muzlu)", 6.2, 46.0, 12.5, 2.0, "1 adet (200g)", 200),
        ("Kestane Kebap (Közlenmiş)", 3.2, 46.0, 2.2, 5.1, "100g / 8 adet (100g)", 100),
        ("Haşlanmış Mısır (Koçan)", 3.3, 21.0, 1.4, 2.4, "1 koçan (180g)", 180),
        ("Bardakta Mısır (Tereyağlı Soslu)", 3.6, 22.0, 4.8, 2.4, "1 orta bardak (160g)", 160),
        ("Boza (Tarçınlı Leblebili)", 3.2, 31.0, 0.8, 1.6, "1 su bardağı (220g)", 220),
        ("Salep (Sütlü Tarçınlı)", 3.2, 16.5, 3.0, 0.4, "1 fincan (200g)", 200),
        # Döner, Kebap, Lahmacun, Pide
        ("Tavuk Döner Dürüm (Klasik)", 13.5, 25.0, 8.5, 1.6, "1 dürüm (220g)", 220),
        ("Hatay Soslu Tavuk Döner Zurna Dürüm", 11.8, 27.5, 11.0, 1.7, "1 zurna dürüm (320g)", 320),
        ("Tavuk Döner (Tombik Ekmek)", 13.0, 27.0, 8.8, 1.6, "1 tombik (240g)", 240),
        ("Tavuk Döner Porsiyon (Sade)", 21.5, 2.5, 10.5, 0.3, "1 porsiyon (150g)", 150),
        ("Pilav Üstü Tavuk Döner", 12.0, 23.0, 7.8, 0.7, "1 porsiyon (320g)", 320),
        ("Tavuk İskender", 11.8, 21.0, 11.5, 1.2, "1 porsiyon (360g)", 360),
        ("Et Döner Dürüm", 14.5, 23.5, 12.5, 1.5, "1 dürüm (220g)", 220),
        ("Et Döner (Tombik Ekmek)", 13.8, 26.0, 12.0, 1.6, "1 tombik (240g)", 240),
        ("Et Döner Porsiyon (Sade)", 23.0, 1.5, 16.5, 0.2, "1 porsiyon (150g)", 150),
        ("Pilav Üstü Et Döner", 12.8, 22.0, 10.5, 0.6, "1 porsiyon (320g)", 320),
        ("İskender Kebap (Tereyağlı Yoğurtlu)", 12.5, 19.5, 15.5, 1.2, "1 porsiyon (380g)", 380),
        ("Adana Kebap (Porsiyon, Lavaş & Köz)", 15.5, 12.0, 17.5, 1.2, "1 porsiyon (240g)", 240),
        ("Adana Kebap Dürüm", 13.8, 24.0, 14.0, 1.6, "1 dürüm (230g)", 230),
        ("Urfa Kebap (Porsiyon)", 15.5, 12.0, 17.0, 1.2, "1 porsiyon (240g)", 240),
        ("Urfa Kebap Dürüm", 13.8, 24.0, 13.5, 1.6, "1 dürüm (230g)", 230),
        ("Beyti Sarma (Yoğurtlu Soslu)", 12.5, 20.5, 15.0, 1.3, "1 porsiyon (340g)", 340),
        ("Patlıcan Kebabı", 12.0, 8.5, 14.5, 2.4, "1 porsiyon (300g)", 300),
        ("Alinazik Kebap (Etli)", 12.5, 7.5, 13.5, 1.8, "1 porsiyon (300g)", 300),
        ("Çökertme Kebabı", 11.8, 17.5, 13.5, 1.8, "1 porsiyon (350g)", 350),
        ("Cağ Kebabı (1 Şiş + Lavaş)", 17.0, 13.0, 15.5, 0.8, "1 şiş (150g)", 150),
        ("Tavuk Şiş Porsiyon", 21.0, 4.0, 6.5, 0.6, "1 porsiyon (200g)", 200),
        ("Tavuk Şiş Dürüm", 15.0, 23.0, 6.8, 1.6, "1 dürüm (230g)", 230),
        ("Kuzu Şiş Porsiyon", 21.5, 2.5, 13.5, 0.4, "1 porsiyon (200g)", 200),
        ("Kuzu Şiş Dürüm", 15.0, 22.5, 11.5, 1.5, "1 dürüm (230g)", 230),
        ("Ciğer Şiş Dürüm", 15.5, 23.0, 8.0, 1.6, "1 dürüm (220g)", 220),
        ("Tavuk Kanat Izgara (Porsiyon)", 21.0, 1.5, 14.5, 0.2, "1 porsiyon (220g)", 220),
        ("Izgara Köfte (Porsiyon)", 18.5, 8.0, 14.5, 0.8, "1 porsiyon / 6 adet (200g)", 200),
        ("Tekirdağ Köfte", 18.8, 7.5, 15.0, 0.7, "1 porsiyon (200g)", 200),
        ("İnegöl Köfte", 19.2, 6.5, 14.8, 0.6, "1 porsiyon (200g)", 200),
        ("Akçaabat Köfte", 18.5, 8.5, 15.5, 0.7, "1 porsiyon (220g)", 220),
        ("Kaşarlı Köfte", 18.5, 6.5, 17.5, 0.6, "1 porsiyon (220g)", 220),
        ("Lahmacun (Klasik Çıtır)", 10.5, 31.5, 7.2, 2.0, "1 adet (130g)", 130),
        ("Lahmacun (Antep Sarımsaklı)", 11.0, 30.5, 8.0, 2.0, "1 adet (140g)", 140),
        ("Lahmacun (Cevizli)", 11.2, 29.5, 10.5, 2.4, "1 adet (140g)", 140),
        ("Fındık Lahmacun (Mini)", 10.5, 32.0, 7.5, 2.0, "1 adet (55g)", 55),
        ("Kıymalı Pide (Taş Fırın)", 11.5, 32.0, 10.5, 1.8, "1 porsiyon (280g)", 280),
        ("Kaşarlı Pide (Taş Fırın)", 12.0, 34.0, 13.0, 1.6, "1 porsiyon (260g)", 260),
        ("Kuşbaşılı Pide", 13.0, 31.0, 11.0, 1.7, "1 porsiyon (280g)", 280),
        ("Kuşbaşılı Kaşarlı Pide", 13.5, 30.0, 13.5, 1.6, "1 porsiyon (300g)", 300),
        ("Sucuklu Yumurtalı Pide", 12.8, 30.5, 15.5, 1.5, "1 porsiyon (280g)", 280),
        ("Kavurmalı Kaşarlı Pide", 14.2, 29.5, 16.0, 1.5, "1 porsiyon (300g)", 300),
        ("Pastırmalı Kaşarlı Pide", 14.8, 30.0, 13.5, 1.5, "1 porsiyon (280g)", 280),
        ("Karışık Pide (Taş Fırın)", 12.8, 31.0, 14.0, 1.6, "1 porsiyon (300g)", 300),
        ("Bafra Kapalı Kıymalı Pide", 11.8, 32.5, 12.5, 1.7, "1 porsiyon (260g)", 260),
        ("Konya Etli Ekmek", 11.5, 33.0, 9.5, 1.8, "1 adet (280g)", 280),
        ("Bursa Cantık (Kıymalı)", 11.2, 33.5, 11.0, 1.7, "1 adet (120g)", 120),
        # Esnaf Lokantası Çorbalar, Tencere Yemekleri, Zeytinyağlılar, Kahvaltılıklar
        ("Mercimek Çorbası (Esnaf Lokantası)", 3.8, 10.5, 2.2, 2.0, "1 kase (250g)", 250),
        ("Ezogelin Çorbası", 3.5, 11.0, 2.4, 1.8, "1 kase (250g)", 250),
        ("Yayla Çorbası (Yoğurtlu)", 2.8, 9.5, 2.8, 0.4, "1 kase (250g)", 250),
        ("Tarhana Çorbası", 3.2, 11.5, 2.5, 1.2, "1 kase (250g)", 250),
        ("Domates Çorbası (Kaşarlı)", 2.8, 8.5, 3.8, 1.0, "1 kase (250g)", 250),
        ("Tavuk Suyu Çorbası (Şehriyeli)", 4.2, 7.5, 2.2, 0.3, "1 kase (250g)", 250),
        ("İşkembe Çorbası", 6.2, 3.8, 4.0, 0.1, "1 kase (280g)", 280),
        ("Kelle Paça Çorbası", 7.8, 2.5, 6.2, 0.1, "1 kase (280g)", 280),
        ("Beyran Çorbası (Gaziantep)", 8.5, 7.5, 6.5, 0.4, "1 kase (300g)", 300),
        ("Mantar Çorbası (Kremalı)", 2.2, 7.0, 4.5, 0.7, "1 kase (250g)", 250),
        ("Brokoli Çorbası", 2.4, 6.5, 3.2, 1.5, "1 kase (250g)", 250),
        ("Düğün Çorbası", 5.2, 6.0, 4.2, 0.2, "1 kase (250g)", 250),
        ("Kuru Fasulye (Etli, Esnaf)", 7.8, 14.5, 4.8, 4.5, "1 porsiyon (250g)", 250),
        ("Kuru Fasulye (Etsiz)", 5.8, 15.5, 3.8, 4.8, "1 porsiyon (250g)", 250),
        ("Nohut Yemeği (Etli)", 8.0, 15.0, 5.0, 4.2, "1 porsiyon (250g)", 250),
        ("Nohut Yemeği (Etsiz)", 6.2, 16.5, 3.8, 4.5, "1 porsiyon (250g)", 250),
        ("Yeşil Mercimek Yemeği", 6.8, 14.0, 3.5, 4.8, "1 porsiyon (250g)", 250),
        ("Barbunya Pilaki (Zeytinyağlı)", 5.5, 16.5, 5.2, 4.6, "1 porsiyon (200g)", 200),
        ("Tas Kebabı (Esnaf Lokantası)", 12.5, 6.5, 8.5, 1.0, "1 porsiyon (240g)", 240),
        ("Orman Kebabı", 11.2, 8.5, 7.8, 1.6, "1 porsiyon (250g)", 250),
        ("Hünkar Beğendi", 10.5, 8.5, 11.5, 1.6, "1 porsiyon (280g)", 280),
        ("Karnıyarık (Kıymalı)", 7.2, 7.5, 9.5, 2.4, "1 adet (220g)", 220),
        ("İmam Bayıldı (Zeytinyağlı)", 1.8, 8.5, 8.5, 2.8, "1 adet (200g)", 200),
        ("Patlıcan Musakka (Kıymalı)", 7.5, 7.0, 8.5, 2.2, "1 porsiyon (240g)", 240),
        ("Kabak Musakka (Kıymalı)", 7.0, 5.5, 6.5, 1.6, "1 porsiyon (240g)", 240),
        ("İzmir Köfte (Patatesli Sulu)", 8.8, 10.5, 7.8, 1.5, "1 porsiyon (260g)", 260),
        ("Hasanpaşa Köfte (Püreli)", 10.5, 11.5, 9.5, 1.2, "1 porsiyon (260g)", 260),
        ("Kadınbudu Köfte", 11.5, 14.0, 12.5, 0.9, "1 adet (90g)", 90),
        ("Sulu Köfte (Patatesli)", 7.5, 10.0, 5.5, 1.4, "1 porsiyon (260g)", 260),
        ("İçli Köfte (Kızartma)", 9.2, 24.5, 11.5, 2.4, "1 adet (90g)", 90),
        ("İçli Köfte (Haşlama)", 9.5, 25.0, 6.5, 2.5, "1 adet (90g)", 90),
        ("Arnavut Ciğeri (Patatesli)", 14.5, 12.0, 11.5, 1.2, "1 porsiyon (220g)", 220),
        ("Et Sote (Sebzeli)", 13.5, 5.0, 8.5, 1.0, "1 porsiyon (220g)", 220),
        ("Tavuk Sote (Sebzeli)", 14.5, 5.5, 5.5, 1.1, "1 porsiyon (220g)", 220),
        ("Köri Soslu Kremalı Tavuk", 14.0, 5.0, 9.5, 0.6, "1 porsiyon (220g)", 220),
        ("Fırın Tavuk Baget & Patates", 12.0, 11.5, 6.5, 1.5, "1 porsiyon (280g)", 280),
        ("Kuzu Tandır (Porsiyon)", 22.5, 0.5, 17.5, 0.0, "1 porsiyon (180g)", 180),
        ("Kayseri Mantısı (Yoğurtlu Soslu)", 8.5, 26.5, 7.5, 1.4, "1 porsiyon (260g)", 260),
        ("Çıtır Mantı (Yoğurtlu)", 8.2, 29.0, 11.5, 1.4, "1 porsiyon (250g)", 250),
        ("Zeytinyağlı Yaprak Sarma", 2.8, 22.5, 6.5, 2.6, "5 adet (125g)", 125),
        ("Etli Yaprak Sarma", 6.2, 16.0, 6.5, 2.0, "5 adet (140g)", 140),
        ("Zeytinyağlı Biber Dolması", 2.6, 17.5, 5.5, 2.2, "1 adet (130g)", 130),
        ("Etli Biber Dolması", 6.0, 13.5, 5.8, 1.8, "1 adet (140g)", 140),
        ("Lahana Sarması (Etli)", 6.5, 12.5, 5.5, 2.2, "1 porsiyon (220g)", 220),
        ("Kabak Mücver (Kızartma)", 5.2, 13.5, 10.5, 1.8, "1 adet (55g)", 55),
        ("Kabak Mücver (Fırında)", 5.8, 13.0, 4.5, 1.9, "1 adet (55g)", 55),
        ("Şakşuka (Zeytinyağlı)", 1.6, 9.0, 8.5, 2.4, "1 porsiyon (150g)", 150),
        ("Sebzeli Türlü (Etli)", 6.8, 8.5, 5.5, 2.4, "1 porsiyon (250g)", 250),
        ("Zeytinyağlı Taze Fasulye", 2.0, 7.5, 4.5, 2.8, "1 porsiyon (220g)", 220),
        ("Etli Bamya Yemeği", 6.5, 7.0, 4.5, 2.6, "1 porsiyon (240g)", 240),
        ("Ispanak Yemeği (Pirinçli)", 2.8, 6.5, 3.8, 2.4, "1 porsiyon (220g)", 220),
        ("Zeytinyağlı Pırasa", 1.5, 9.5, 4.2, 2.4, "1 porsiyon (220g)", 220),
        ("Zeytinyağlı Kereviz", 1.6, 9.0, 4.5, 2.5, "1 porsiyon (220g)", 220),
        ("Zeytinyağlı Enginar (Garnitürlü)", 2.5, 9.5, 4.8, 3.8, "1 adet (180g)", 180),
        ("Menemen (Sade, 2 Yumurtalı)", 6.2, 4.5, 7.5, 1.0, "1 porsiyon (220g)", 220),
        ("Menemen (Kaşarlı)", 8.5, 4.2, 10.0, 0.9, "1 porsiyon (240g)", 240),
        ("Menemen (Sucuklu)", 8.0, 4.2, 11.5, 0.9, "1 porsiyon (240g)", 240),
        ("Menemen (Kavurmalı)", 9.5, 4.0, 11.5, 0.9, "1 porsiyon (240g)", 240),
        ("Sucuklu Yumurta (Sahanda)", 14.5, 1.5, 19.5, 0.0, "1 porsiyon (160g)", 160),
        ("Pastırmalı Yumurta (Sahanda)", 17.5, 1.2, 12.5, 0.0, "1 porsiyon (150g)", 150),
        ("Kaşarlı Omlet (2 Yumurtalı)", 14.5, 1.5, 14.5, 0.0, "1 porsiyon (160g)", 160),
        ("Mıhlama / Kuymak (Karadeniz)", 10.5, 14.5, 22.0, 1.0, "1 porsiyon (180g)", 180),
        ("Çılbır (Yoğurtlu Poşe Yumurta)", 8.2, 3.8, 8.5, 0.2, "1 porsiyon (220g)", 220),
        ("Tereyağlı Şehriyeli Pirinç Pilavı", 3.2, 29.0, 5.2, 0.5, "1 porsiyon (180g)", 180),
        ("Domatesli Bulgur Pilavı", 3.6, 23.0, 3.8, 3.0, "1 porsiyon (180g)", 180),
        ("Meyhane Pilavı (Sebzeli Bulgur)", 3.8, 21.5, 4.2, 3.2, "1 porsiyon (200g)", 200),
        ("Salçalı Makarna (Esnaf)", 4.8, 28.0, 4.2, 1.6, "1 porsiyon (220g)", 220),
        ("Kıymalı Makarna", 8.2, 24.0, 6.2, 1.5, "1 porsiyon (250g)", 250),
        ("Kremalı Mantarlı Makarna", 5.5, 24.0, 8.5, 1.4, "1 porsiyon (250g)", 250),
        ("Pesto Soslu Makarna", 5.2, 25.5, 9.5, 1.6, "1 porsiyon (240g)", 240),
        ("Patates Kızartması (Esnaf / Kafe)", 3.4, 38.0, 14.5, 3.5, "1 orta tabak (150g)", 150),
        ("Patates Püresi (Sütlü Tereyağlı)", 2.2, 15.5, 4.5, 1.5, "1 porsiyon (160g)", 160),
        ("Kısır (Nar Ekşili)", 4.2, 24.0, 6.8, 3.5, "1 porsiyon (180g)", 180),
        ("Mercimek Köftesi", 6.2, 24.5, 5.2, 4.2, "3 adet (90g)", 90),
        ("Humus (Zeytinyağlı)", 7.5, 15.0, 11.5, 4.8, "1 porsiyon (100g)", 100),
        ("Haydari", 5.5, 4.2, 8.5, 0.4, "1 porsiyon (100g)", 100),
        ("Cacık", 2.2, 3.2, 1.8, 0.4, "1 kase (200g)", 200),
        ("Rus Salatası (Mayonezli)", 2.4, 11.5, 12.5, 1.8, "1 porsiyon (120g)", 120),
        ("Çoban Salata (Zeytinyağlı)", 1.0, 4.5, 3.8, 1.4, "1 porsiyon (200g)", 200),
        ("Gavurdağı Salatası (Cevizli)", 2.6, 7.5, 8.5, 2.0, "1 porsiyon (200g)", 200),
        ("Fasulye Piyazı (Yumurtalı)", 7.2, 14.5, 5.8, 4.5, "1 porsiyon (200g)", 200),
    ]
    for nm, p, c, f, fib, sl, sg in sokak_items:
        add(nm, cat_s, p, c, f, fib, sl, sg, "Esnaf / Sokak")

    # =====================================================================
    # 3. ZİNCİR RESTORAN & KAHVECİLER (zincir_restoran) — ~200+ kalem
    # =====================================================================
    cat_z = "zincir_restoran"

    zincir_items = [
        # Burger King
        ("Whopper", "Burger King", 10.5, 18.0, 14.0, 1.4, "1 adet (270g)", 270),
        ("Double Whopper", "Burger King", 13.8, 13.5, 16.5, 1.1, "1 adet (355g)", 355),
        ("Whopper Jr.", "Burger King", 10.2, 20.0, 12.5, 1.5, "1 adet (145g)", 145),
        ("Big King", "Burger King", 11.5, 21.5, 14.5, 1.4, "1 adet (215g)", 215),
        ("Big King XXL", "Burger King", 14.0, 16.5, 17.5, 1.2, "1 adet (335g)", 335),
        ("Steakhouse Burger", "Burger King", 12.2, 19.5, 15.5, 1.3, "1 adet (310g)", 310),
        ("Texas Smokehouse Burger", "Burger King", 13.0, 18.0, 16.5, 1.2, "1 adet (320g)", 320),
        ("Chicken Royale", "Burger King", 11.2, 23.0, 14.5, 1.4, "1 adet (225g)", 225),
        ("King Chicken", "Burger King", 11.0, 24.5, 12.5, 1.4, "1 adet (185g)", 185),
        ("Crispy Chicken", "Burger King", 12.0, 22.0, 13.5, 1.3, "1 adet (210g)", 210),
        ("Cheeseburger (Burger King)", "Burger King", 12.5, 25.0, 11.5, 1.3, "1 adet (120g)", 120),
        ("Patates Kızartması (Orta)", "Burger King", 3.5, 41.0, 14.5, 3.6, "1 orta boy (115g)", 115),
        ("Patates Kızartması (Büyük)", "Burger King", 3.5, 41.0, 14.5, 3.6, "1 büyük boy (155g)", 155),
        ("Soğan Halkası (8'li)", "Burger King", 4.5, 40.0, 17.5, 2.5, "8 adet (95g)", 95),
        ("King Nuggets (6'lı)", "Burger King", 14.5, 18.0, 16.5, 1.0, "6 adet (100g)", 100),
        ("King Nuggets (9'lu)", "Burger King", 14.5, 18.0, 16.5, 1.0, "9 adet (150g)", 150),
        ("Chicken Tenders (4'lü)", "Burger King", 16.5, 16.0, 13.5, 0.9, "4 adet (120g)", 120),
        ("Çikolatalı Sundae", "Burger King", 3.8, 28.0, 6.5, 0.6, "1 adet (165g)", 165),
        # McDonald's
        ("Big Mac", "McDonald's", 11.8, 20.5, 12.5, 1.5, "1 adet (215g)", 215),
        ("Quarter Pounder with Cheese", "McDonald's", 14.8, 19.5, 13.5, 1.2, "1 adet (200g)", 200),
        ("McRoyal", "McDonald's", 13.5, 18.5, 13.5, 1.3, "1 adet (225g)", 225),
        ("McChicken", "McDonald's", 10.5, 24.5, 11.5, 1.4, "1 adet (175g)", 175),
        ("Double Cheeseburger", "McDonald's", 15.0, 20.5, 14.0, 1.2, "1 adet (165g)", 165),
        ("Cheeseburger (McDonald's)", "McDonald's", 13.0, 26.5, 10.5, 1.4, "1 adet (115g)", 115),
        ("Daba Daba Burger", "McDonald's", 13.2, 22.0, 13.5, 1.3, "1 adet (205g)", 205),
        ("Spicy McCrispy", "McDonald's", 12.5, 23.0, 13.0, 1.4, "1 adet (205g)", 205),
        ("Chicken McNuggets (6'lı)", "McDonald's", 15.0, 17.5, 14.5, 0.9, "6 adet (100g)", 100),
        ("Chicken McNuggets (9'lu)", "McDonald's", 15.0, 17.5, 14.5, 0.9, "9 adet (150g)", 150),
        ("McDonald's Patates Kızartması (Orta)", "McDonald's", 3.6, 41.5, 14.0, 3.5, "1 orta boy (115g)", 115),
        ("McFlurry Oreo", "McDonald's", 4.2, 31.0, 7.5, 0.6, "1 adet (175g)", 175),
        ("Elmalı Turta", "McDonald's", 3.2, 41.0, 13.5, 2.0, "1 adet (85g)", 85),
        # KFC & Popeyes
        ("Zinger Burger", "KFC", 13.0, 23.5, 11.5, 1.4, "1 adet (205g)", 205),
        ("Twister Dürüm", "KFC", 11.5, 24.0, 10.5, 1.6, "1 adet (215g)", 215),
        ("Kemiksiz Çıtır Tavuk (3'lü)", "KFC", 18.5, 14.5, 12.5, 0.8, "3 adet (115g)", 115),
        ("Hot Wings Acılı Kanat (5'li)", "KFC", 17.5, 11.0, 16.5, 0.6, "5 adet (150g)", 150),
        ("Orijinal Tarif Tavuk But", "KFC", 19.5, 9.0, 13.5, 0.4, "1 adet (110g)", 110),
        ("Popeyes Tavukburger", "Popeyes", 12.5, 24.0, 12.5, 1.3, "1 adet (195g)", 195),
        ("Popeyes Popchicken (Orta)", "Popeyes", 16.0, 17.5, 14.5, 0.9, "1 orta boy (120g)", 120),
        ("Popeyes Cajun Patates (Orta)", "Popeyes", 3.8, 40.5, 15.0, 3.4, "1 orta boy (115g)", 115),
        ("Popeyes Biscuit", "Popeyes", 6.8, 43.0, 21.0, 1.4, "1 adet (60g)", 60),
        # Domino's & Pizza Hut
        ("Margarita Pizza (Dilim)", "Domino's", 10.5, 31.0, 9.2, 1.8, "1 dilim (95g)", 95),
        ("Bol Malzemos Pizza (Dilim)", "Domino's", 11.8, 28.5, 11.5, 1.9, "1 dilim (115g)", 115),
        ("Sucuksever Pizza (Dilim)", "Domino's", 12.0, 29.0, 12.5, 1.7, "1 dilim (110g)", 110),
        ("Karışık Pizza (Dilim)", "Domino's", 11.5, 29.0, 11.5, 1.8, "1 dilim (110g)", 110),
        ("Tavuklu BBQ Pizza (Dilim)", "Domino's", 12.5, 30.0, 9.8, 1.7, "1 dilim (110g)", 110),
        ("Pepperoni Pizza (Dilim)", "Pizza Hut", 11.8, 29.5, 13.0, 1.7, "1 dilim (110g)", 110),
        ("Dört Peynirli Pizza (Dilim)", "Pizza Hut", 12.5, 29.5, 12.5, 1.5, "1 dilim (105g)", 105),
        ("Kavurmalı Pizza (Dilim)", "Domino's", 13.0, 28.0, 13.5, 1.6, "1 dilim (115g)", 115),
        ("Ton Balıklı Pizza (Dilim)", "Domino's", 12.5, 29.0, 9.0, 1.8, "1 dilim (110g)", 110),
        ("Vejetaryen Pizza (Dilim)", "Pizza Hut", 9.5, 30.5, 8.5, 2.5, "1 dilim (105g)", 105),
        ("Sarımsaklı Ekmek (4 Dilim)", "Domino's", 8.5, 45.0, 14.5, 2.2, "4 dilim (140g)", 140),
        ("Domino's Çikolatalı Sufle", "Domino's", 6.0, 41.0, 19.0, 2.0, "1 adet (100g)", 100),
        # Tavuk Dünyası (Tam tabak = tavuk + makarna + salata)
        ("Kekiklim (Tam Tabak)", "Tavuk Dünyası", 11.5, 17.5, 7.8, 1.4, "1 tabak (480g)", 480),
        ("Şefin Tavası (Tam Tabak)", "Tavuk Dünyası", 11.2, 18.0, 8.2, 1.5, "1 tabak (480g)", 480),
        ("Barbeküs (Tam Tabak)", "Tavuk Dünyası", 11.4, 18.5, 7.5, 1.4, "1 tabak (480g)", 480),
        ("Kremantar (Tam Tabak)", "Tavuk Dünyası", 11.0, 17.0, 9.2, 1.4, "1 tabak (480g)", 480),
        ("Chili Lokum (Tam Tabak)", "Tavuk Dünyası", 11.8, 17.5, 7.8, 1.5, "1 tabak (480g)", 480),
        ("Köri Soslu Tavuk (Tam Tabak)", "Tavuk Dünyası", 11.2, 17.5, 8.8, 1.4, "1 tabak (480g)", 480),
        ("Közlüce (Tam Tabak)", "Tavuk Dünyası", 11.5, 17.5, 7.2, 1.6, "1 tabak (480g)", 480),
        ("Kafkas (Tam Tabak)", "Tavuk Dünyası", 11.5, 18.0, 8.0, 1.5, "1 tabak (480g)", 480),
        # Köfteci Yusuf
        ("Köfteci Yusuf Izgara Köfte (Porsiyon)", "Köfteci Yusuf", 18.5, 7.5, 15.5, 0.7, "1 porsiyon (200g)", 200),
        ("Köfteci Yusuf Ekmek Arası Köfte", "Köfteci Yusuf", 13.0, 27.0, 11.5, 1.5, "1 adet (230g)", 230),
        ("Köfteci Yusuf Döner Porsiyon", "Köfteci Yusuf", 22.5, 1.8, 16.5, 0.2, "1 porsiyon (150g)", 150),
        ("Köfteci Yusuf Ekmek Arası Döner", "Köfteci Yusuf", 14.0, 26.0, 12.0, 1.5, "1 adet (230g)", 230),
        ("Köfteci Yusuf Sucuk Izgara", "Köfteci Yusuf", 18.5, 2.0, 29.0, 0.0, "1 porsiyon (180g)", 180),
        ("Köfteci Yusuf Dana Antrikot", "Köfteci Yusuf", 24.5, 0.5, 14.5, 0.0, "1 porsiyon (200g)", 200),
        ("Köfteci Yusuf Kuzu Şiş", "Köfteci Yusuf", 22.0, 1.0, 14.0, 0.0, "1 porsiyon (200g)", 200),
        ("Köfteci Yusuf Ekmek Kadayıfı (Kaymaklı)", "Köfteci Yusuf", 5.2, 48.0, 14.0, 1.1, "1 porsiyon (180g)", 180),
        # Starbucks, Kahve Dünyası, EspressoLab
        ("Americano (Şekersiz)", "Starbucks", 0.1, 0.4, 0.0, 0.0, "Grande (473ml)", 473),
        ("Filtre Kahve (Şekersiz)", "Starbucks", 0.1, 0.2, 0.0, 0.0, "Grande (473ml)", 473),
        ("Cold Brew (Şekersiz)", "Starbucks", 0.1, 0.3, 0.0, 0.0, "Grande (473ml)", 473),
        ("Caffe Latte (Yarım Yağlı Süt)", "Starbucks", 2.6, 4.0, 1.3, 0.0, "Grande (473ml)", 473),
        ("Caffe Latte (Yağsız Süt)", "Starbucks", 2.8, 4.2, 0.2, 0.0, "Grande (473ml)", 473),
        ("Caffe Latte (Yulaf Sütlü)", "Starbucks", 0.8, 5.8, 1.4, 0.5, "Grande (473ml)", 473),
        ("Caffe Latte (Badem Sütlü)", "Starbucks", 0.5, 2.2, 1.0, 0.3, "Grande (473ml)", 473),
        ("Iced Caffe Latte (Yarım Yağlı)", "Starbucks", 2.0, 3.2, 1.0, 0.0, "Grande (473ml)", 473),
        ("Cappuccino (Yarım Yağlı)", "Starbucks", 2.4, 3.6, 1.2, 0.0, "Grande (473ml)", 473),
        ("Flat White", "Starbucks", 2.8, 4.2, 2.2, 0.0, "Tall (354ml)", 354),
        ("Caramel Macchiato", "Starbucks", 2.2, 9.5, 1.8, 0.0, "Grande (473ml)", 473),
        ("White Chocolate Mocha", "Starbucks", 2.6, 11.5, 3.5, 0.1, "Grande (473ml)", 473),
        ("Caffe Mocha", "Starbucks", 2.5, 9.8, 2.5, 0.4, "Grande (473ml)", 473),
        ("Chai Tea Latte", "Starbucks", 1.8, 10.5, 1.2, 0.1, "Grande (473ml)", 473),
        ("Matcha Tea Latte", "Starbucks", 2.2, 8.5, 1.4, 0.4, "Grande (473ml)", 473),
        ("Caramel Frappuccino", "Starbucks", 1.2, 13.5, 3.2, 0.0, "Grande (473ml)", 473),
        ("Java Chip Frappuccino", "Starbucks", 1.5, 14.5, 4.0, 0.5, "Grande (473ml)", 473),
        ("Starbucks Hindi Fümeli Sandviç", "Starbucks", 12.5, 26.0, 7.5, 2.0, "1 adet (190g)", 190),
        ("Starbucks Çift Kaşarlı Tost", "Starbucks", 13.5, 31.0, 13.0, 1.8, "1 adet (170g)", 170),
        ("Starbucks Limonlu Kek", "Starbucks", 5.2, 48.0, 16.5, 1.0, "1 dilim (105g)", 105),
        ("Starbucks Havuçlu Kek", "Starbucks", 5.0, 44.0, 18.0, 2.2, "1 dilim (125g)", 125),
        ("Starbucks Belçika Çikolatalı Cookie", "Starbucks", 5.5, 56.0, 22.0, 2.2, "1 adet (80g)", 80),
        ("Türk Kahvesi (Sade)", "Kahve Dünyası", 0.3, 0.8, 0.2, 0.2, "1 fincan (70ml)", 70),
        ("Türk Kahvesi (Orta Şekerli)", "Kahve Dünyası", 0.3, 7.5, 0.2, 0.2, "1 fincan (75ml)", 75),
        ("Türk Kahvesi (Şekerli)", "Kahve Dünyası", 0.3, 14.0, 0.2, 0.2, "1 fincan (80ml)", 80),
        ("Sıcak Çikolata (Kahve Dünyası)", "Kahve Dünyası", 3.5, 14.5, 4.2, 0.8, "1 fincan (250ml)", 250),
        ("Bademli Fındıklı Lavi Çikolata", "Kahve Dünyası", 7.8, 49.0, 35.0, 3.5, "1 adet (11g)", 11),
        ("EspressoLab Cortado", "EspressoLab", 2.4, 3.6, 2.0, 0.0, "1 bardak (150ml)", 150),
        ("EspressoLab San Sebastian", "EspressoLab", 6.8, 25.0, 23.0, 0.3, "1 dilim (145g)", 145),
        ("EspressoLab Brownie", "EspressoLab", 5.8, 46.5, 21.5, 2.6, "1 dilim (90g)", 90),
    ]
    for nm, br, p, c, f, fib, sl, sg in zincir_items:
        add(nm, cat_z, p, c, f, fib, sl, sg, br, is_estimated=1)

    # =====================================================================
    # 4. TEMEL BESİNLER, KAHVALTILIK, MEYVE/SEBZE, SOSLAR & FIT/SUPPLEMENT
    # =====================================================================
    # Fit & Supplement (barlar, shake'ler, pudingler, pirinç kremaları)
    fit_brands = [
        ("Proteinocean", ["Çikolatalı", "Çilekli", "Bisküvili", "Muzlu", "Karamelli", "Vanilyalı", "Fındıklı", "Birthday Cake"]),
        ("HIQ", ["Çikolatalı", "Çilekli", "Bisküvili", "Muzlu", "Vanilyalı", "Karamelli"]),
        ("Grizzone", ["Çikolatalı", "Çilekli", "Muzlu", "Bisküvili", "Karamelli", "Vanilyalı"]),
        ("BigJoy", ["Çikolatalı", "Çilekli", "Muzlu", "Bisküvili", "Karamelli"]),
        ("Hardline", ["Çikolatalı", "Çilekli", "Muzlu", "Vanilyalı"]),
        ("SSN", ["Çikolatalı", "Çilekli", "Bisküvili", "Muzlu"]),
        ("Torq Nutrition", ["Çikolatalı", "Çilekli", "Vanilyalı"]),
        ("Optimum Nutrition", ["Double Rich Chocolate", "Vanilla Ice Cream", "Strawberry"]),
    ]
    for br, flavs in fit_brands:
        for fl in flavs:
            add(f"{br} Whey Protein ({fl})", "Supplement", 76.0, 7.5, 4.5, 1.0, "1 ölçek (30g)", 30, br, is_estimated=0)
            add(f"{br} Cream of Rice ({fl})", "Supplement", 8.2, 78.0, 0.8, 1.5, "1 ölçek (50g)", 50, br, is_estimated=0)
            if fl in ("Çikolatalı", "Çilekli", "Bisküvili", "Muzlu"):
                add(f"{br} Mass Gainer ({fl})", "Supplement", 20.0, 72.0, 2.2, 1.5, "1 porsiyon (100g)", 100, br, is_estimated=0)

    fit_snacks = [
        ("Züber Protein Bar (Kakaolu)", "Züber", 26.0, 38.0, 12.0, 11.0, "1 bar (45g)", 45),
        ("Züber Protein Bar (Çilekli Kakaolu)", "Züber", 25.0, 40.0, 11.5, 10.5, "1 bar (45g)", 45),
        ("Züber Protein Bar (Yer Fıstıklı)", "Züber", 27.0, 35.0, 15.0, 10.0, "1 bar (45g)", 45),
        ("Züber Lokma (Fındıklı Kakaolu)", "Züber", 8.5, 52.0, 14.5, 9.5, "1 paket (96g)", 96),
        ("Züber Noutos Nohut Cipsi (Kajun)", "Züber", 14.5, 52.0, 15.5, 9.0, "1 paket (55g)", 55),
        ("Züber Noutos Nohut Cipsi (Fırınlanmış)", "Züber", 15.0, 53.0, 14.5, 9.2, "1 paket (55g)", 55),
        ("Fellas Protein Bar (Kakaolu Fındıklı)", "Fellas", 25.0, 39.0, 13.0, 10.5, "1 bar (45g)", 45),
        ("Fellas Protein Bar (Hindistan Cevizli)", "Fellas", 24.5, 38.0, 14.5, 10.0, "1 bar (45g)", 45),
        ("Fellas Meyve Bar (Kakaolu)", "Fellas", 6.5, 62.0, 7.5, 9.5, "1 bar (40g)", 40),
        ("Eti Lifalif Yulaf Bar (Kakaolu Fındıklı)", "Eti", 9.5, 54.0, 16.5, 7.5, "1 bar (35g)", 35),
        ("Eti Lifalif Yulaf Bar (Kırmızı Meyveli)", "Eti", 8.5, 58.0, 13.5, 7.0, "1 bar (35g)", 35),
        ("Eti Form Kepekli Bisküvi", "Eti", 11.0, 62.0, 11.5, 9.5, "1 paket (45g)", 45),
        ("Eti Gong Pops (Mısır & Pirinç Patlağı)", "Eti", 7.8, 72.0, 8.5, 3.2, "1 paket (80g)", 80),
        ("Pınar Protein Süt (Kakaolu)", "Pınar", 5.2, 5.6, 0.5, 0.4, "1 kutu (500ml)", 500),
        ("Pınar Protein Süt (Vanilyalı)", "Pınar", 5.2, 5.4, 0.5, 0.2, "1 kutu (500ml)", 500),
        ("Pınar Protein Süt (Çilekli)", "Pınar", 5.2, 5.6, 0.5, 0.2, "1 kutu (500ml)", 500),
        ("Pınar Protein Süt (Yer Fıstıklı Muzlu)", "Pınar", 5.2, 5.8, 0.8, 0.4, "1 kutu (500ml)", 500),
        ("İçim Fit Protein Süt (Kakaolu)", "İçim", 6.0, 5.8, 0.6, 0.4, "1 şişe (500ml)", 500),
        ("İçim Fit Protein Süt (Kahveli)", "İçim", 6.0, 5.5, 0.5, 0.2, "1 şişe (500ml)", 500),
        ("İçim Fit Protein Süt (Vanilyalı)", "İçim", 6.0, 5.6, 0.5, 0.2, "1 şişe (500ml)", 500),
        ("Danone Pro+ Protein Puding (Çikolatalı)", "Danone", 9.0, 7.2, 1.5, 0.6, "1 kase (180g)", 180),
        ("Danone Pro+ Protein Puding (Karamelli)", "Danone", 9.0, 7.5, 1.4, 0.2, "1 kase (180g)", 180),
        ("Danone Pro+ Protein Puding (Vanilyalı)", "Danone", 9.0, 7.0, 1.4, 0.2, "1 kase (180g)", 180),
        ("Sek Quark (Çilekli)", "Sek", 7.5, 11.0, 1.8, 0.4, "1 kase (140g)", 140),
        ("Sek Quark (Yaban Mersinli)", "Sek", 7.5, 11.2, 1.8, 0.5, "1 kase (140g)", 140),
        ("Eker Protein Yoğurt (Sade)", "Eker", 10.0, 4.5, 0.5, 0.0, "1 kase (150g)", 150),
        ("Eker Probiyotik Yoğurt (Sade)", "Eker", 4.2, 5.0, 2.5, 0.0, "1 kase (150g)", 150),
        ("Dost Yüksek Proteinli Süt (Kakaolu)", "Dost / BİM", 5.4, 5.8, 0.6, 0.4, "1 kutu (500ml)", 500),
        ("Birşah Protein Süt (Kakaolu)", "Birşah / A101", 5.2, 5.8, 0.6, 0.4, "1 kutu (500ml)", 500),
        ("Wasa Original Çavdar Gevreği", "Wasa", 9.5, 62.0, 1.5, 19.0, "1 dilim (11g)", 11),
        ("Wasa Fibre Çavdar Gevreği", "Wasa", 11.0, 56.0, 2.0, 24.0, "1 dilim (10g)", 10),
        ("Pirinç Patlağı (Sade Tuzsuz)", "Genel", 8.0, 81.0, 2.5, 3.0, "1 adet (8g)", 8),
        ("Pirinç Patlağı (Bitter Çikolatalı)", "Genel", 7.0, 68.0, 14.5, 3.5, "1 adet (16g)", 16),
        ("Mısır Patlağı (Yağsız Patlatılmış)", "Genel", 11.5, 72.0, 4.5, 13.0, "1 kase (30g)", 30),
        ("Şekersiz Fıstık Ezmesi (%100 Yer Fıstığı)", "Genel", 27.5, 13.0, 49.0, 8.0, "1 yemek kaşığı (16g)", 16),
        ("Badem Ezmesi (%100 Şekersiz)", "Genel", 21.0, 18.0, 52.0, 11.0, "1 yemek kaşığı (16g)", 16),
        ("Fındık Ezmesi (Şekersiz %100)", "Genel", 15.0, 16.0, 61.0, 9.5, "1 yemek kaşığı (16g)", 16),
        ("Kaju Ezmesi (%100)", "Genel", 18.0, 28.0, 45.0, 3.5, "1 yemek kaşığı (16g)", 16),
        ("Tahin (%100 Susam)", "Koska / Torku", 18.5, 18.0, 54.0, 9.0, "1 yemek kaşığı (15g)", 15),
        ("Üzüm Pekmezi", "Koska / Torku", 0.5, 72.0, 0.2, 0.0, "1 yemek kaşığı (18g)", 18),
        ("Harnup / Keçiboynuzu Pekmezi", "Koska", 1.2, 70.0, 0.2, 1.5, "1 yemek kaşığı (18g)", 18),
        ("Çiçek Balı (Süzme)", "Balparmak", 0.3, 81.0, 0.0, 0.0, "1 tatlı kaşığı (10g)", 10),
        ("Çam Balı", "Balparmak", 0.4, 80.5, 0.0, 0.0, "1 tatlı kaşığı (10g)", 10),
    ]
    for nm, br, p, c, f, fib, sl, sg in fit_snacks:
        add(nm, "Supplement" if "Protein" in nm or "Bar" in nm else "Atıştırmalık & Fit", p, c, f, fib, sl, sg, br, is_estimated=0)

    # Geniş Peynir, Şarküteri, Meyve, Sebze, Kuruyemiş, Bakliyat, Sos, İçecek Kataloğu
    temel_items = [
        # Peynir çeşitleri
        ("Ezine Peyniri (Koyun/İnek)", "Yumurta & Süt Ürünleri", 17.5, 1.5, 24.0, 0.0, "1 dilim (30g)", 30),
        ("Erzincan Tulum Peyniri", "Yumurta & Süt Ürünleri", 21.5, 1.5, 27.0, 0.0, "1 porsiyon (30g)", 30),
        ("İzmir Tulum Peyniri", "Yumurta & Süt Ürünleri", 23.0, 1.5, 26.0, 0.0, "1 dilim (30g)", 30),
        ("Çeçil / Tel Peyniri", "Yumurta & Süt Ürünleri", 26.5, 1.8, 16.0, 0.0, "1 porsiyon (30g)", 30),
        ("Örgü Peyniri", "Yumurta & Süt Ürünleri", 23.5, 1.8, 22.0, 0.0, "1 porsiyon (30g)", 30),
        ("Hellim Peyniri (Kıbrıs)", "Yumurta & Süt Ürünleri", 23.5, 2.0, 25.0, 0.0, "1 dilim (30g)", 30),
        ("Dil Peyniri", "Yumurta & Süt Ürünleri", 23.0, 1.8, 21.5, 0.0, "1 porsiyon (30g)", 30),
        ("Eski Kaşar Peyniri (Kars)", "Yumurta & Süt Ürünleri", 27.5, 1.5, 29.0, 0.0, "1 dilim (30g)", 30),
        ("Kars Gravyer Peyniri", "Yumurta & Süt Ürünleri", 29.0, 1.0, 31.0, 0.0, "1 dilim (30g)", 30),
        ("Mozzarella Peyniri (Taze)", "Yumurta & Süt Ürünleri", 22.0, 2.2, 20.0, 0.0, "1 porsiyon (50g)", 50),
        ("Cheddar Peyniri (Dilim)", "Yumurta & Süt Ürünleri", 24.5, 1.5, 32.5, 0.0, "1 dilim (20g)", 20),
        ("Parmesan Peyniri (Rendelenmiş)", "Yumurta & Süt Ürünleri", 35.5, 3.0, 26.0, 0.0, "1 yemek kaşığı (10g)", 10),
        ("Cottage Cheese (Süzme Lor)", "Yumurta & Süt Ürünleri", 12.0, 3.5, 4.0, 0.0, "1 kase (150g)", 150),
        ("Manda Kaymağı", "Yumurta & Süt Ürünleri", 2.5, 3.0, 60.0, 0.0, "1 yemek kaşığı (20g)", 20),
        ("Krema (Yemeklik %35 Yağlı)", "Yumurta & Süt Ürünleri", 2.2, 3.2, 35.0, 0.0, "1 yemek kaşığı (15g)", 15),
        # Meyveler
        ("Muz (Yerli / İthal)", "Meyve", 1.1, 22.8, 0.3, 2.6, "1 orta boy (120g)", 120),
        ("Elma (Kırmızı / Yeşil)", "Meyve", 0.3, 13.8, 0.2, 2.4, "1 orta boy (150g)", 150),
        ("Portakal", "Meyve", 0.9, 11.8, 0.1, 2.4, "1 orta boy (160g)", 160),
        ("Mandalina", "Meyve", 0.8, 13.3, 0.3, 1.8, "1 orta boy (90g)", 90),
        ("Greyfurt", "Meyve", 0.8, 10.7, 0.1, 1.6, "1 yarım (130g)", 130),
        ("Çilek", "Meyve", 0.7, 7.7, 0.3, 2.0, "1 kase (150g)", 150),
        ("Yaban Mersini (Blueberry)", "Meyve", 0.7, 14.5, 0.3, 2.4, "1 avuç (80g)", 80),
        ("Ahududu / Frambuaz", "Meyve", 1.2, 11.9, 0.6, 6.5, "1 avuç (80g)", 80),
        ("Böğürtlen", "Meyve", 1.4, 9.6, 0.5, 5.3, "1 avuç (80g)", 80),
        ("Kiraz", "Meyve", 1.1, 16.0, 0.2, 2.1, "1 kase (150g)", 150),
        ("Vişne", "Meyve", 1.0, 12.2, 0.3, 1.6, "1 kase (150g)", 150),
        ("Şeftali", "Meyve", 0.9, 9.5, 0.3, 1.5, "1 orta boy (150g)", 150),
        ("Nektarin", "Meyve", 1.1, 10.6, 0.3, 1.7, "1 orta boy (140g)", 140),
        ("Kayısı (Taze)", "Meyve", 1.4, 11.1, 0.4, 2.0, "3 adet (105g)", 105),
        ("Kuru Kayısı (Gün Kurusu)", "Meyve", 3.4, 62.6, 0.5, 7.3, "3 adet (30g)", 30),
        ("Kuru İncir", "Meyve", 3.3, 63.9, 0.9, 9.8, "2 adet (40g)", 40),
        ("Taze İncir", "Meyve", 0.8, 19.2, 0.3, 2.9, "2 adet (100g)", 100),
        ("Hurma (Medine / Kudüs)", "Meyve", 2.0, 75.0, 0.2, 7.0, "1 adet (18g)", 18),
        ("Kuru Üzüm", "Meyve", 3.1, 79.2, 0.5, 3.7, "1 yemek kaşığı (15g)", 15),
        ("Taze Üzüm (Çekirdeksiz)", "Meyve", 0.7, 18.1, 0.2, 0.9, "1 salkım (150g)", 150),
        ("Karpuz", "Meyve", 0.6, 7.6, 0.2, 0.4, "1 dilim (250g)", 250),
        ("Kavun", "Meyve", 0.8, 8.2, 0.2, 0.9, "1 dilim (200g)", 200),
        ("Armut", "Meyve", 0.4, 15.2, 0.1, 3.1, "1 orta boy (170g)", 170),
        ("Kivi", "Meyve", 1.1, 14.7, 0.5, 3.0, "1 adet (75g)", 75),
        ("Ananas (Taze)", "Meyve", 0.5, 13.1, 0.1, 1.4, "1 dilim (120g)", 120),
        ("Mango", "Meyve", 0.8, 15.0, 0.4, 1.6, "1 porsiyon (150g)", 150),
        ("Nar (Ayıklanmış)", "Meyve", 1.7, 18.7, 1.2, 4.0, "1 kase (150g)", 150),
        ("Yeşil Erik", "Meyve", 0.7, 11.4, 0.3, 1.4, "5 adet (100g)", 100),
        ("Ayva (Taze)", "Meyve", 0.4, 15.3, 0.1, 1.9, "1 orta boy (200g)", 200),
        ("Trabzon Hurması (Cennet Hurması)", "Meyve", 0.6, 18.6, 0.2, 3.6, "1 adet (160g)", 160),
        ("Avokado", "Meyve", 2.0, 8.5, 14.7, 6.7, "yarım adet (80g)", 80),
        # Sebzeler
        ("Domates", "Sebze", 0.9, 3.9, 0.2, 1.2, "1 orta boy (120g)", 120),
        ("Salatalık", "Sebze", 0.7, 3.6, 0.1, 0.5, "1 orta boy (120g)", 120),
        ("Yeşil Sivri Biber", "Sebze", 0.9, 4.6, 0.2, 1.7, "1 adet (35g)", 35),
        ("Kapya Kırmızı Biber", "Sebze", 1.0, 6.0, 0.3, 2.1, "1 adet (90g)", 90),
        ("Kuru Soğan", "Sebze", 1.1, 9.3, 0.1, 1.7, "1 orta boy (110g)", 110),
        ("Taze Yeşil Soğan", "Sebze", 1.8, 7.3, 0.2, 2.6, "3 dal (45g)", 45),
        ("Sarımsak", "Sebze", 6.4, 33.1, 0.5, 2.1, "1 diş (5g)", 5),
        ("Havuç", "Sebze", 0.9, 9.6, 0.2, 2.8, "1 orta boy (80g)", 80),
        ("Brokoli (Çiğ)", "Sebze", 2.8, 6.6, 0.4, 2.6, "1 porsiyon (150g)", 150),
        ("Karnabahar (Çiğ)", "Sebze", 1.9, 5.0, 0.3, 2.0, "1 porsiyon (150g)", 150),
        ("Ispanak (Çiğ)", "Sebze", 2.9, 3.6, 0.4, 2.2, "1 porsiyon (150g)", 150),
        ("Kabak (Yeşil, Çiğ)", "Sebze", 1.2, 3.1, 0.3, 1.0, "1 orta boy (180g)", 180),
        ("Patlıcan (Çiğ)", "Sebze", 1.0, 5.9, 0.2, 3.0, "1 orta boy (200g)", 200),
        ("Kültür Mantarı (Çiğ)", "Sebze", 3.1, 3.3, 0.3, 1.0, "1 porsiyon (150g)", 150),
        ("İstiridye Mantarı", "Sebze", 3.3, 6.1, 0.4, 2.3, "1 porsiyon (150g)", 150),
        ("Marul / Kıvırcık", "Sebze", 1.4, 2.9, 0.2, 1.3, "1 kase (80g)", 80),
        ("Roka", "Sebze", 2.6, 3.7, 0.7, 1.6, "1 demet (60g)", 60),
        ("Maydanoz", "Sebze", 3.0, 6.3, 0.8, 3.3, "1 tutam (20g)", 20),
        ("Mor Lahana", "Sebze", 1.4, 7.4, 0.2, 2.1, "1 kase (100g)", 100),
        ("Brüksel Lahanası", "Sebze", 3.4, 9.0, 0.3, 3.8, "1 porsiyon (150g)", 150),
        ("Kuşkonmaz", "Sebze", 2.2, 3.9, 0.1, 2.1, "1 porsiyon (120g)", 120),
        ("Kırmızı Pancar (Haşlanmış)", "Sebze", 1.7, 10.0, 0.2, 2.0, "1 orta boy (120g)", 120),
        ("Taze Fasulye (Çiğ)", "Sebze", 1.8, 7.0, 0.2, 2.7, "1 porsiyon (150g)", 150),
        ("Bezelye (Haşlanmış)", "Sebze", 5.4, 14.5, 0.4, 5.5, "1 porsiyon (120g)", 120),
        ("Tatlı Patates (Çiğ)", "Sebze", 1.6, 20.1, 0.1, 3.0, "1 orta boy (180g)", 180),
        ("Patates (Çiğ)", "Sebze", 2.0, 17.5, 0.1, 2.2, "1 orta boy (170g)", 170),
        # Kuruyemiş & Yağlar & Zeytin
        ("Çiğ Badem", "Yağ & Kuruyemiş", 21.2, 21.6, 49.9, 12.5, "1 avuç (28g)", 28),
        ("Kavrulmuş Badem", "Yağ & Kuruyemiş", 21.0, 21.0, 52.5, 11.0, "1 avuç (28g)", 28),
        ("Ceviz İçi", "Yağ & Kuruyemiş", 15.2, 13.7, 65.2, 6.7, "3 tam adet (15g)", 15),
        ("Çiğ Fındık", "Yağ & Kuruyemiş", 15.0, 16.7, 60.8, 9.7, "1 avuç (28g)", 28),
        ("Antep Fıstığı (İç)", "Yağ & Kuruyemiş", 20.2, 27.2, 45.3, 10.6, "1 avuç (28g)", 28),
        ("Kaju Fıstığı", "Yağ & Kuruyemiş", 18.2, 30.2, 43.9, 3.3, "1 avuç (28g)", 28),
        ("Yer Fıstığı (Kavrulmuş)", "Yağ & Kuruyemiş", 25.8, 16.1, 49.2, 8.5, "1 avuç (28g)", 28),
        ("Sarı Leblebi", "Yağ & Kuruyemiş", 19.5, 58.0, 5.5, 12.0, "1 avuç (30g)", 30),
        ("Beyaz Leblebi", "Yağ & Kuruyemiş", 19.0, 59.0, 5.2, 11.5, "1 avuç (30g)", 30),
        ("Kabak Çekirdeği (İç)", "Yağ & Kuruyemiş", 30.2, 10.7, 49.0, 6.0, "1 avuç (28g)", 28),
        ("Ay Çekirdeği (İç)", "Yağ & Kuruyemiş", 20.8, 20.0, 51.5, 8.6, "1 avuç (28g)", 28),
        ("Chia Tohumu", "Yağ & Kuruyemiş", 16.5, 42.1, 30.7, 34.4, "1 yemek kaşığı (12g)", 12),
        ("Keten Tohumu", "Yağ & Kuruyemiş", 18.3, 28.9, 42.2, 27.3, "1 yemek kaşığı (10g)", 10),
        ("Siyah Zeytin (Gemlik)", "Yağ & Kuruyemiş", 1.2, 6.0, 16.5, 3.2, "5 adet (20g)", 20),
        ("Yeşil Zeytin (Çizik)", "Yağ & Kuruyemiş", 1.0, 3.8, 15.0, 3.3, "5 adet (20g)", 20),
        ("Sızma Zeytinyağı", "Yağ & Kuruyemiş", 0.0, 0.0, 100.0, 0.0, "1 yemek kaşığı (10g)", 10),
        ("Tereyağı", "Yağ & Kuruyemiş", 0.8, 0.1, 82.0, 0.0, "1 tatlı kaşığı (10g)", 10),
        ("Hindistan Cevizi Yağı", "Yağ & Kuruyemiş", 0.0, 0.0, 100.0, 0.0, "1 yemek kaşığı (10g)", 10),
        # Soslar & Çeşniler
        ("Ketçap", "Sos & Çeşni", 1.3, 25.0, 0.2, 0.5, "1 yemek kaşığı (15g)", 15),
        ("Mayonez (Klasik)", "Sos & Çeşni", 1.0, 2.5, 70.0, 0.0, "1 yemek kaşığı (15g)", 15),
        ("Light Mayonez", "Sos & Çeşni", 1.0, 8.0, 28.0, 0.0, "1 yemek kaşığı (15g)", 15),
        ("Hardal (Sarı)", "Sos & Çeşni", 4.4, 5.8, 4.0, 3.3, "1 tatlı kaşığı (10g)", 10),
        ("Barbekü (BBQ) Sos", "Sos & Çeşni", 0.8, 41.0, 0.6, 0.8, "1 yemek kaşığı (18g)", 18),
        ("Ranch Sos", "Sos & Çeşni", 1.4, 6.5, 45.0, 0.2, "1 yemek kaşığı (15g)", 15),
        ("Soya Sosu", "Sos & Çeşni", 8.0, 5.0, 0.1, 0.8, "1 yemek kaşığı (15g)", 15),
        ("Nar Ekşisi (%100)", "Sos & Çeşni", 0.5, 65.0, 0.2, 0.5, "1 yemek kaşığı (15g)", 15),
        ("Domates Salçası", "Sos & Çeşni", 4.3, 18.9, 0.5, 4.1, "1 yemek kaşığı (20g)", 20),
        ("Biber Salçası", "Sos & Çeşni", 3.5, 16.5, 1.2, 4.5, "1 yemek kaşığı (20g)", 20),
        ("Acı Sriracha Sos", "Sos & Çeşni", 2.0, 19.0, 1.0, 1.5, "1 tatlı kaşığı (10g)", 10),
        ("Pesto Sos (Fesleğenli)", "Sos & Çeşni", 4.8, 5.5, 45.0, 1.8, "1 yemek kaşığı (15g)", 15),
        # İçecekler
        ("Coca-Cola (Klasik)", "İçecek", 0.0, 10.6, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Coca-Cola Zero Sugar", "İçecek", 0.0, 0.0, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Fanta Portakal", "İçecek", 0.0, 10.8, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Sprite", "İçecek", 0.0, 9.5, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Pepsi Max (Şekersiz)", "İçecek", 0.0, 0.0, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Red Bull (Klasik)", "İçecek", 0.0, 11.0, 0.0, 0.0, "1 kutu (250ml)", 250),
        ("Red Bull Sugarfree", "İçecek", 0.0, 0.0, 0.0, 0.0, "1 kutu (250ml)", 250),
        ("Monster Energy Ultra (Beyaz Şekersiz)", "İçecek", 0.0, 0.9, 0.0, 0.0, "1 kutu (500ml)", 500),
        ("Lipton Ice Tea (Şeftali)", "İçecek", 0.0, 7.0, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Lipton Ice Tea (Limon)", "İçecek", 0.0, 6.8, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Fuse Tea (Mango Ananas)", "İçecek", 0.0, 7.2, 0.0, 0.0, "1 kutu (330ml)", 330),
        ("Şalgam Suyu (Acılı / Acısız)", "İçecek", 0.3, 1.2, 0.0, 0.2, "1 su bardağı (250ml)", 250),
        ("Maden Suyu (Sade, Beypazarı / Kızılay)", "İçecek", 0.0, 0.0, 0.0, 0.0, "1 şişe (200ml)", 200),
        ("Meyveli Soda (Limonlu / Elmalı)", "İçecek", 0.0, 9.0, 0.0, 0.0, "1 şişe (200ml)", 200),
        ("Taze Sıkılmış Portakal Suyu", "İçecek", 0.7, 10.4, 0.2, 0.2, "1 su bardağı (250ml)", 250),
        ("Taze Sıkılmış Nar Suyu", "İçecek", 0.2, 13.1, 0.3, 0.1, "1 su bardağı (250ml)", 250),
        ("Limonata (Ev Yapımı)", "İçecek", 0.1, 10.5, 0.0, 0.1, "1 su bardağı (250ml)", 250),
        ("Siyah Çay (Şekersiz)", "İçecek", 0.0, 0.2, 0.0, 0.0, "1 ince belli (100ml)", 100),
        ("Yeşil Çay (Şekersiz)", "İçecek", 0.0, 0.2, 0.0, 0.0, "1 fincan (200ml)", 200),
        ("Nescafe 3ü1 Arada (Klasik)", "İçecek", 2.0, 72.0, 14.0, 1.5, "1 paket (17.5g)", 17.5),
        ("Nescafe 2si1 Arada (Şekersiz)", "İçecek", 3.5, 48.0, 26.0, 2.0, "1 paket (10g)", 10),
        ("Nescafe Gold (Sade Granül)", "İçecek", 12.0, 41.0, 0.5, 0.0, "1 tatlı kaşığı (2g)", 2),
    ]
    for nm, cat, p, c, f, fib, sl, sg in temel_items:
        add(nm, cat, p, c, f, fib, sl, sg, "Genel", is_estimated=0)

    # =====================================================================
    # 5. EK TÜRKİYE EV YEMEĞİ & KAHVALTI & MARKET ÇEŞİTLERİ (geniş kapsam)
    # =====================================================================
    # Ev yemeği çeşitlemeleri (Porsiyon/Kase/Tabak bazlı gerçekçi günlük öğünler)
    extra_home_and_cafe = [
        ("Kıymalı Ispanak Yemeği", cat_s, 6.2, 5.5, 5.2, 2.2, "1 porsiyon (240g)", 240),
        ("Kıymalı Kapuska", cat_s, 6.5, 5.8, 5.5, 2.5, "1 porsiyon (240g)", 240),
        ("Kıymalı Taze Fasulye", cat_s, 5.8, 6.8, 5.2, 2.6, "1 porsiyon (240g)", 240),
        ("Kıymalı Patates Yemeği", cat_s, 6.2, 13.5, 5.5, 1.8, "1 porsiyon (250g)", 250),
        ("Bezelye Yemeği (Etli)", cat_s, 7.8, 11.5, 5.0, 3.6, "1 porsiyon (240g)", 240),
        ("Fırında Kıymalı Makarna (Beşamel Soslu)", cat_s, 8.8, 22.5, 8.5, 1.4, "1 dilim (250g)", 250),
        ("Fırında Patates (Kaşarlı)", cat_s, 4.8, 16.5, 6.5, 1.9, "1 porsiyon (220g)", 220),
        ("Fırında Sebzeli Tavuk", cat_s, 13.5, 7.5, 5.2, 1.6, "1 porsiyon (260g)", 260),
        ("Tavuk Haşlama (Patatesli Havuçlu)", cat_s, 11.5, 8.0, 4.2, 1.3, "1 porsiyon (280g)", 280),
        ("Et Haşlama (Patatesli)", cat_s, 12.0, 7.5, 6.8, 1.2, "1 porsiyon (280g)", 280),
        ("Dana Rosto (Püreli)", cat_s, 14.5, 8.5, 7.5, 0.9, "1 porsiyon (260g)", 260),
        ("Kuzu Güveç", cat_s, 11.8, 6.5, 10.5, 1.6, "1 porsiyon (260g)", 260),
        ("Hamsi Tava (Mısır Unlu)", cat_s, 17.5, 10.5, 13.5, 0.6, "1 porsiyon (200g)", 200),
        ("Hamsi Buğulama (Sebzeli)", cat_s, 16.5, 4.0, 6.5, 0.8, "1 porsiyon (220g)", 220),
        ("Fırında Somon (Sebzeli)", cat_s, 19.5, 3.5, 12.5, 0.8, "1 porsiyon (220g)", 220),
        ("Izgara Levrek (Tam)", cat_s, 21.5, 0.5, 4.5, 0.0, "1 porsiyon (250g)", 250),
        ("Izgara Çipura (Tam)", cat_s, 22.0, 0.5, 5.5, 0.0, "1 porsiyon (250g)", 250),
        ("Kalamar Tava (Taratorlu)", cat_s, 14.5, 16.0, 14.0, 0.5, "1 porsiyon (160g)", 160),
        ("Karides Güveç (Tereyağlı Kaşarlı)", cat_s, 15.5, 4.5, 11.5, 0.6, "1 porsiyon (200g)", 200),
        ("Fellah Köftesi (Sarımsaklı Soslu)", cat_s, 5.5, 29.0, 6.2, 3.4, "1 porsiyon (220g)", 220),
        ("Analı Kızlı Çorba", cat_s, 7.2, 16.5, 4.8, 2.4, "1 kase (280g)", 280),
        ("Yuvalama (Gaziantep)", cat_s, 6.8, 13.5, 5.5, 1.5, "1 kase (280g)", 280),
        ("İskilip Dolması", cat_s, 9.8, 23.0, 8.5, 0.8, "1 porsiyon (300g)", 300),
        ("Keşkek (Etli Tereyağlı)", cat_s, 8.2, 22.0, 6.8, 2.8, "1 porsiyon (260g)", 260),
        ("Tirit (Konya / Samsun)", cat_s, 11.5, 19.5, 11.5, 1.2, "1 porsiyon (320g)", 320),
        ("Testi Kebabı (Kapadokya)", cat_s, 13.8, 5.5, 9.5, 1.2, "1 porsiyon (260g)", 260),
        ("Büryan Kebabı (Siirt/Bitlis)", cat_s, 23.0, 0.5, 19.5, 0.0, "1 porsiyon (180g)", 180),
        ("Tava Ciğer (Edirne Usulü)", cat_s, 18.5, 10.5, 12.5, 0.4, "1 porsiyon (200g)", 200),
        ("Şırdan Dolması (Adana)", cat_s, 11.5, 18.5, 9.5, 0.8, "1 adet (220g)", 220),
        ("Mumbar Dolması", cat_s, 11.0, 19.5, 11.5, 0.9, "1 porsiyon (220g)", 220),
        ("Söğüş (İzmir Usulü Dürüm)", cat_s, 13.5, 22.0, 9.5, 1.5, "1 dürüm (220g)", 220),
        ("Katmer (Sivas / Tuzlu Tereyağlı)", cat_p, 8.0, 44.0, 18.5, 2.0, "1 adet (160g)", 160),
        ("Sıkma (Peynirli Soğanlı)", cat_s, 9.5, 36.0, 10.5, 2.0, "1 adet (160g)", 160),
        ("Bici Bici (Adana Tatlısı)", cat_p, 0.5, 24.0, 0.2, 0.2, "1 kase (250g)", 250),
        ("Cezerye (Cevizli / Fıstıklı)", cat_p, 4.5, 68.0, 9.5, 4.0, "1 dilim (35g)", 35),
        ("Cevizli Sucuk (Köme)", cat_p, 6.2, 58.0, 16.5, 3.2, "1 parça (40g)", 40),
        ("Pestil (Dut / Kayısı)", cat_p, 3.2, 74.0, 1.5, 5.5, "1 parça (30g)", 30),
        ("Pişmaniye", cat_p, 3.0, 74.0, 14.0, 0.8, "1 porsiyon (40g)", 40),
        ("Lokum (Fıstıklı / Çifte Kavrulmuş)", cat_p, 3.2, 76.0, 7.5, 1.5, "2 adet (30g)", 30),
        ("Lokum (Sade / Güllü)", cat_p, 0.5, 86.0, 0.2, 0.2, "2 adet (30g)", 30),
        ("Tahin Helvası (Sade)", cat_p, 11.5, 48.0, 31.0, 4.5, "1 dilim (50g)", 50),
        ("Tahin Helvası (Kakaolu)", cat_p, 11.2, 49.0, 30.0, 5.0, "1 dilim (50g)", 50),
        ("Tahin Helvası (Antep Fıstıklı)", cat_p, 12.8, 45.0, 33.0, 5.2, "1 dilim (50g)", 50),
        ("Yaz Helvası (Cevizli)", cat_p, 8.5, 56.0, 24.0, 3.5, "1 dilim (50g)", 50),
    ]
    for nm, cat, p, c, f, fib, sl, sg in extra_home_and_cafe:
        add(nm, cat, p, c, f, fib, sl, sg, "Esnaf / Pastane", is_estimated=1)

    # Kafe & Dünya Mutfağı (Türkiye'de çok tüketilen esnaf/kafe menüleri)
    cafe_world = [
        ("Sezar Salata (Izgara Tavuklu)", cat_z, 11.5, 7.5, 9.5, 1.8, "1 kase (280g)", 280),
        ("Ton Balıklı Salata", cat_z, 10.5, 5.5, 6.5, 1.8, "1 kase (260g)", 260),
        ("Izgara Hellimli Salata", cat_z, 8.5, 6.5, 10.5, 1.8, "1 kase (260g)", 260),
        ("Kinoa & Avokadolu Bowl", cat_z, 6.5, 16.5, 8.5, 4.2, "1 kase (300g)", 300),
        ("Tavuklu Burrito / Fajita Dürüm", cat_z, 12.5, 24.0, 8.5, 2.4, "1 dürüm (280g)", 280),
        ("Etli Fajita (Tortilla ile)", cat_z, 13.5, 18.0, 9.5, 2.2, "1 porsiyon (320g)", 320),
        ("Tavuklu Quesadilla", cat_z, 13.5, 25.0, 12.5, 1.8, "1 porsiyon (240g)", 240),
        ("Tavuklu Noodle (Sebzeli)", cat_z, 8.5, 23.5, 6.5, 1.8, "1 kutu (300g)", 300),
        ("Etli Noodle (Sebzeli)", cat_z, 8.8, 22.5, 7.5, 1.8, "1 kutu (300g)", 300),
        ("Sushi California Roll (6 Parça)", cat_z, 6.5, 24.0, 5.5, 1.2, "6 parça (180g)", 180),
        ("Sushi Somon Maki (6 Parça)", cat_z, 8.5, 25.0, 3.2, 0.8, "6 parça (150g)", 150),
        ("Sushi Somon Nigiri (2 Parça)", cat_z, 10.5, 22.0, 4.0, 0.4, "2 parça (70g)", 70),
        ("Tavuk Şinitzel (Porsiyon)", cat_s, 17.5, 14.0, 12.5, 0.8, "1 porsiyon (200g)", 200),
        ("Tavuk Külbastı (Izgara)", cat_s, 23.0, 1.5, 5.5, 0.2, "1 porsiyon (200g)", 200),
        ("Dana Lokum (Izgara)", cat_s, 24.5, 0.5, 10.5, 0.0, "1 porsiyon (200g)", 200),
        ("Club Sandviç (Tavuklu Kaşarlı)", cat_z, 11.5, 25.0, 10.5, 1.8, "1 porsiyon (260g)", 260),
        ("Yulaf Bowl (Muz + Fıstık Ezmesi + Süt)", cat_z, 6.8, 22.5, 6.2, 3.4, "1 kase (300g)", 300),
        ("Granola Yoğurt Kasesi (Meyveli)", cat_z, 6.2, 24.0, 7.0, 3.0, "1 kase (250g)", 250),
        ("Smoothie (Çilek Muz Süt)", cat_z, 2.5, 14.0, 1.2, 1.4, "1 büyük bardak (350ml)", 350),
        ("Protein Smoothie (Whey + Muz + Yulaf)", cat_z, 9.5, 14.5, 2.0, 1.8, "1 büyük bardak (400ml)", 400),
    ]
    for nm, cat, p, c, f, fib, sl, sg in cafe_world:
        add(nm, cat, p, c, f, fib, sl, sg, "Kafe / Restoran", is_estimated=1)

    # =====================================================================
    # 6. EK YÖRESEL, PASTANE, KAHVALTI, TENCERE & SPORCU KASELERİ (+340 kalem)
    # =====================================================================
    # 6a. Ek Pastane & Tatlı & Fırın Çeşitleri
    extra_pastane = [
        ("Profiterol (Beyaz Çikolatalı)", 5.4, 32.5, 15.0, 0.6, "1 porsiyon (160g)", 160),
        ("Profiterol (Antep Fıstıklı)", 6.2, 30.5, 16.5, 1.4, "1 porsiyon (160g)", 160),
        ("Sütlü Nuriye (Fındıklı)", 5.8, 46.0, 17.5, 1.5, "1 dilim (50g)", 50),
        ("Sarı Burma Baklava", 6.5, 51.5, 22.0, 2.0, "1 dilim (45g)", 45),
        ("Kuru Baklava (Fıstıklı)", 7.2, 54.0, 23.0, 2.2, "1 dilim (35g)", 35),
        ("Cevizli Ev Kadayıfı", 5.8, 52.0, 17.5, 1.8, "1 dilim (130g)", 130),
        ("Kaymaklı Ekmek Kadayıfı (Vişneli)", 4.8, 50.0, 12.5, 1.4, "1 porsiyon (190g)", 190),
        ("Höşmerim (Balıkesir Peynir Tatlısı)", 7.2, 38.0, 11.5, 0.2, "1 porsiyon (150g)", 150),
        ("Hayrabolu Tatlısı (Tahinli Cevizli)", 6.2, 46.0, 14.5, 1.6, "1 adet (140g)", 140),
        ("Kıbrıs Tatlısı (Cevizli Kremalı)", 5.2, 43.0, 15.5, 2.0, "1 dilim (130g)", 130),
        ("Ağlayan Pasta (Çikolata Soslu)", 5.0, 41.0, 14.5, 1.5, "1 dilim (120g)", 120),
        ("Tiramisu (Kedi Dilli Kase)", 5.4, 29.5, 15.0, 0.7, "1 kase (150g)", 150),
        ("Cheesecake (Lotus Biscoff)", 6.0, 35.0, 20.5, 0.8, "1 dilim (135g)", 135),
        ("Cheesecake (Böğürtlenli)", 5.8, 31.0, 18.0, 1.2, "1 dilim (130g)", 130),
        ("Cheesecake (Çikolatalı)", 6.2, 32.0, 20.0, 1.5, "1 dilim (130g)", 130),
        ("Tramisu Pasta Dilimi", 5.5, 31.0, 16.0, 0.8, "1 dilim (130g)", 130),
        ("Köstebek Pasta (Muzlu)", 5.2, 39.0, 15.0, 1.5, "1 adet (110g)", 110),
        ("Rulo Pasta (Çilekli)", 5.0, 38.0, 13.5, 1.1, "1 dilim (110g)", 110),
        ("Rulo Pasta (Çikolatalı Muzlu)", 5.4, 40.0, 15.0, 1.5, "1 dilim (115g)", 115),
        ("Mille-Feuille (Milföy Pasta)", 5.2, 42.0, 19.5, 1.0, "1 dilim (120g)", 120),
        ("Tartölet (Çilekli)", 4.8, 41.0, 14.0, 1.2, "1 adet (75g)", 75),
        ("Tartölet (Limonlu Merengli)", 4.6, 44.0, 13.5, 0.8, "1 adet (80g)", 80),
        ("Elmalı Turta (Pastane)", 4.2, 44.0, 13.5, 2.2, "1 dilim (120g)", 120),
        ("Makaron (Fransız, Karışık)", 7.5, 65.0, 16.5, 2.5, "1 adet (18g)", 18),
        ("Kakaolu Puding (Ev Yapımı)", 3.8, 22.0, 3.8, 1.0, "1 kase (180g)", 180),
        ("Muzlu Puding (Ev Yapımı)", 3.5, 23.0, 3.5, 0.4, "1 kase (180g)", 180),
        ("İrmikli Sütlü Tatlı", 3.8, 25.0, 4.0, 0.6, "1 dilim (150g)", 150),
        ("Kedi Dili Muhallebili Pasta", 4.5, 31.0, 8.5, 0.4, "1 dilim (140g)", 140),
        ("Fırın Sütlaç (Fındıklı)", 4.2, 25.0, 5.2, 0.6, "1 kase (210g)", 210),
        ("Zerde (Safranlı Pirinç Tatlısı)", 1.0, 26.0, 0.2, 0.3, "1 kase (180g)", 180),
        ("Sütlü İrmik Helvası", 4.8, 42.0, 11.5, 1.2, "1 porsiyon (140g)", 140),
        ("Peynir Helvası (Çanakkale Fırın)", 8.5, 42.0, 13.5, 0.4, "1 porsiyon (130g)", 130),
        ("Pişi / Hamur Kızartması (Sade)", 7.2, 46.0, 17.5, 1.6, "1 adet (55g)", 55),
        ("Pişi (Peynirli)", 9.0, 42.0, 18.5, 1.6, "1 adet (70g)", 70),
        ("Çörek Otlu Tuzlu Kek", 7.8, 36.0, 15.0, 1.8, "1 dilim (80g)", 80),
        ("Peynirli Maydanozlu Tuzlu Kek", 9.0, 34.0, 14.5, 1.8, "1 dilim (85g)", 85),
        ("Ispanaklı Kek (Pastane)", 5.6, 43.0, 14.0, 1.6, "1 dilim (85g)", 85),
        ("Portakallı Anne Keki", 5.6, 46.0, 13.5, 1.4, "1 dilim (80g)", 80),
        ("Tarçınlı Rulo (Cinnamon Roll)", 6.2, 50.0, 17.5, 1.8, "1 adet (110g)", 110),
        ("Brioche Ekmek (Tereyağlı)", 8.8, 49.0, 12.5, 1.8, "1 dilim (45g)", 45),
        ("Focaccia (Zeytinli Biberiyeli)", 8.0, 44.0, 10.5, 2.2, "1 dilim (80g)", 80),
        ("Sarımsaklı Tereyağlı Baget", 8.5, 46.0, 14.0, 2.0, "2 dilim (70g)", 70),
        ("Çavdarlı Ekşi Mayalı Ekmek", 8.8, 45.0, 1.6, 6.5, "1 dilim (45g)", 45),
        ("Tam Tahıllı Çok Çekirdekli Ekmek", 10.2, 41.0, 5.5, 7.2, "1 dilim (45g)", 45),
        ("Cevizli Ekşi Mayalı Ekmek", 9.5, 44.0, 7.5, 3.8, "1 dilim (50g)", 50),
        ("Zeytinli Ekşi Mayalı Ekmek", 8.5, 45.0, 4.8, 3.2, "1 dilim (50g)", 50),
        ("Yulaflı Diyet Kurabiye (Şekersiz Muzlu)", 7.5, 46.0, 10.5, 6.5, "1 adet (35g)", 35),
        ("Yulaflı Kuru Üzümlü Kurabiye", 6.8, 56.0, 15.5, 4.2, "1 adet (40g)", 40),
        ("Hindistan Cevizli Coco Kurabiye", 5.8, 52.0, 24.5, 5.5, "1 adet (25g)", 25),
        ("Portakallı Anne Kurabiyesi", 6.0, 58.0, 17.0, 1.6, "1 adet (45g)", 45),
    ]
    for nm, p, c, f, fib, sl, sg in extra_pastane:
        add(nm, cat_p, p, c, f, fib, sl, sg, "Pastane / Fırın", is_estimated=1)

    # 6b. Ek Yöresel & Esnaf Lokantası & Ev Yemekleri
    extra_esnaf = [
        ("Çiğ Börek (Peynirli)", 9.5, 34.0, 17.5, 1.5, "1 adet (85g)", 85),
        ("Biberli Ekmek (Hatay)", 9.2, 44.0, 11.5, 2.8, "1 adet (130g)", 130),
        ("Tepsi Kebabı (Hatay)", 14.5, 7.5, 15.5, 1.4, "1 porsiyon (240g)", 240),
        ("Kağıt Kebabı (Hatay)", 15.5, 5.0, 15.0, 1.0, "1 porsiyon (220g)", 220),
        ("Oruk / Hatay İçli Köftesi", 9.5, 24.0, 10.5, 2.4, "1 adet (85g)", 85),
        ("Sini Köftesi", 10.5, 22.0, 11.5, 2.2, "1 dilim (160g)", 160),
        ("Belen Tava (Hatay)", 13.5, 5.5, 11.0, 1.2, "1 porsiyon (240g)", 240),
        ("Kilis Tava", 14.0, 6.5, 14.5, 1.5, "1 porsiyon (240g)", 240),
        ("Ali Nazik (Kıymalı)", 11.5, 8.0, 13.5, 1.8, "1 porsiyon (280g)", 280),
        ("Abagannuş (Etli)", 12.0, 7.5, 11.5, 2.2, "1 porsiyon (260g)", 260),
        ("Mardin Kaburga Dolması", 14.0, 16.5, 13.5, 1.2, "1 porsiyon (260g)", 260),
        ("Sembusek (Mardin Kapalı Lahmacun)", 11.0, 33.0, 11.5, 1.8, "1 adet (150g)", 150),
        ("Tantuni (Çift Lavaş Et)", 12.2, 28.0, 11.0, 1.8, "1 dürüm (240g)", 240),
        ("Tantuni (Çift Lavaş Tavuk)", 12.5, 28.5, 8.8, 1.8, "1 dürüm (240g)", 240),
        ("Adana Şalgamlı Kebap Menü (Lavaşsız)", 17.5, 4.5, 19.5, 0.8, "1 porsiyon (200g)", 200),
        ("Urfa Ciğer Kavurma", 18.5, 4.5, 12.0, 0.5, "1 porsiyon (180g)", 180),
        ("Çoban Kavurma (Dana)", 15.5, 4.0, 11.5, 0.8, "1 porsiyon (220g)", 220),
        ("Saç Kavurma (Kuzu)", 15.0, 4.5, 15.5, 0.9, "1 porsiyon (220g)", 220),
        ("Saç Kavurma (Tavuk)", 16.5, 5.0, 6.5, 0.9, "1 porsiyon (220g)", 220),
        ("Püreli Tas Kebabı", 10.5, 11.5, 7.5, 1.2, "1 porsiyon (280g)", 280),
        ("Patates Oturtma (Kıymalı)", 7.2, 13.5, 6.8, 1.8, "1 porsiyon (250g)", 250),
        ("Kabak Sandal (Kıymalı Kaşarlı)", 8.5, 5.5, 6.8, 1.5, "1 adet (200g)", 200),
        ("Fırında Karnabahar (Beşamel Kaşarlı)", 5.8, 8.5, 7.5, 2.2, "1 porsiyon (240g)", 240),
        ("Fırında Brokoli (Kaşarlı)", 6.5, 7.5, 6.2, 2.6, "1 porsiyon (220g)", 220),
        ("Etli Kuru Patlıcan Dolması", 6.2, 18.0, 6.5, 3.0, "4 adet (180g)", 180),
        ("Zeytinyağlı Kuru Patlıcan Dolması", 2.8, 22.0, 6.8, 3.4, "4 adet (180g)", 180),
        ("Kuru Biber Dolması (Etli)", 6.0, 17.5, 6.5, 2.8, "4 adet (180g)", 180),
        ("Kabak Çiçeği Dolması", 2.5, 19.0, 5.5, 1.8, "5 adet (140g)", 140),
        ("Pazı Sarması (Etli)", 6.5, 13.0, 5.5, 2.2, "5 adet (160g)", 160),
        ("Karalahana Sarması (Karadeniz)", 6.2, 14.5, 5.8, 2.8, "5 adet (160g)", 160),
        ("Karalahana Çorbası (Mısırlı Fasulyeli)", 3.5, 10.5, 3.2, 3.2, "1 kase (260g)", 260),
        ("Hamsili Pilav", 8.5, 25.5, 7.2, 1.0, "1 porsiyon (240g)", 240),
        ("Akçaabat Piyazı (Yumurtasız)", 6.2, 16.0, 5.0, 4.8, "1 porsiyon (180g)", 180),
        ("Antalya Tahinli Piyaz", 7.8, 14.5, 11.5, 4.5, "1 porsiyon (200g)", 200),
        ("Sivas Köftesi (Izgara)", 20.5, 2.0, 15.5, 0.2, "1 porsiyon (200g)", 200),
        ("Tire Şiş Köfte (Tereyağlı Yoğurtlu)", 14.5, 6.5, 15.5, 0.5, "1 porsiyon (250g)", 250),
        ("Pideli Köfte (Bursa)", 11.8, 21.5, 13.5, 1.2, "1 porsiyon (340g)", 340),
        ("İslama Köfte (Adapazarı)", 13.0, 23.0, 12.5, 1.3, "1 porsiyon (300g)", 300),
        ("Satır Et (Keşan)", 20.5, 1.0, 17.5, 0.0, "1 porsiyon (200g)", 200),
        ("Kuzu Küşleme (Izgara)", 23.5, 0.0, 12.5, 0.0, "1 porsiyon (180g)", 180),
        ("Dana Şaşlık (Izgara)", 22.5, 2.5, 13.5, 0.4, "1 porsiyon (200g)", 200),
        ("Tavuk Pirzola (Izgara, Kemiksiz)", 22.5, 0.5, 9.5, 0.0, "1 porsiyon (200g)", 200),
        ("Tavuk Göğsü Izgara (Esnaf / Lokanta)", 27.5, 0.5, 3.5, 0.0, "1 porsiyon (180g)", 180),
        ("Izgara Köfte Dürüm", 13.5, 24.5, 11.5, 1.6, "1 dürüm (220g)", 220),
        ("Tantuni Yoğurtsuz Açık Ekmek", 12.0, 25.0, 11.0, 1.6, "1 porsiyon (210g)", 210),
        ("Erişte (Cevizli Peynirli)", 8.5, 29.0, 10.5, 2.0, "1 porsiyon (220g)", 220),
        ("Erişte (Tereyağlı Sade)", 5.5, 31.0, 6.5, 1.8, "1 porsiyon (200g)", 200),
        ("Sosyete Mantısı (Kıymalı)", 9.2, 27.0, 10.5, 1.4, "1 porsiyon (240g)", 240),
        ("Hingel (Patatesli Çerkez Mantısı)", 6.5, 31.0, 6.5, 1.8, "1 porsiyon (240g)", 240),
        ("Yağlama (Kayseri Şebit Kıymalı)", 9.8, 26.0, 11.0, 1.6, "1 porsiyon (280g)", 280),
        ("Kırık Buğday / Firik Pilavı", 4.5, 24.0, 4.2, 4.0, "1 porsiyon (180g)", 180),
        ("İç Pilav (Kuşüzümlü Fıstıklı)", 3.8, 30.0, 7.5, 1.2, "1 porsiyon (180g)", 180),
        ("Sebzeli Pirinç Pilavı", 3.0, 25.0, 4.2, 1.4, "1 porsiyon (180g)", 180),
        ("Mercimekli Bulgur Pilavı (Müceddere)", 5.8, 22.0, 4.0, 4.2, "1 porsiyon (200g)", 200),
        ("Patlıcanlı Pilav", 3.2, 23.5, 6.5, 1.8, "1 porsiyon (200g)", 200),
        ("Arpa Şehriye Pilavı", 4.2, 27.5, 4.8, 1.2, "1 porsiyon (180g)", 180),
        ("Kuskus Pilavı (Tereyağlı)", 4.8, 28.0, 4.5, 1.4, "1 porsiyon (180g)", 180),
        ("Yoğurtlu Semizotu Salatası", 3.2, 4.2, 3.5, 1.2, "1 kase (180g)", 180),
        ("Yoğurtlu Havuç Tarator", 3.5, 7.5, 5.5, 1.8, "1 porsiyon (120g)", 120),
        ("Yoğurtlu Kabak Tarator (Cevizli)", 3.8, 5.0, 6.5, 1.2, "1 porsiyon (120g)", 120),
        ("Yoğurtlu Patlıcan Ezmesi", 3.2, 6.0, 4.5, 2.0, "1 porsiyon (120g)", 120),
        ("Acılı Ezme (Lokanta)", 1.5, 7.5, 4.2, 1.8, "1 porsiyon (80g)", 80),
        ("Muhammara / Acuka (Cevizli)", 5.8, 18.0, 18.5, 3.5, "1 yemek kaşığı (25g)", 25),
        ("Babagannuş (Tahinli)", 3.2, 8.5, 9.5, 2.6, "1 porsiyon (100g)", 100),
        ("Atom Meze (Süzme Yoğurt + Tereyağı)", 5.2, 4.5, 11.5, 0.5, "1 porsiyon (100g)", 100),
        ("Fava (Zeytinyağlı Bakla Ezmesi)", 7.2, 16.5, 5.8, 5.2, "1 porsiyon (100g)", 100),
        ("Deniz Börülcesi (Zeytinyağlı)", 1.8, 4.5, 6.5, 2.2, "1 porsiyon (100g)", 100),
        ("Köpoğlu Mancası", 2.8, 8.0, 7.5, 2.0, "1 porsiyon (140g)", 140),
        ("Şehriyeli Tavuk Salatası", 8.5, 16.0, 5.5, 1.2, "1 kase (200g)", 200),
        ("Patates Salatası (Zeytinyağlı Limonlu)", 2.2, 16.5, 5.0, 2.2, "1 porsiyon (180g)", 180),
        ("Amerikan / Garnitür Salatası", 2.5, 11.0, 12.0, 1.8, "1 porsiyon (120g)", 120),
        ("Çerkez Tavuğu", 13.5, 6.5, 18.5, 1.6, "1 porsiyon (120g)", 120),
        ("Közlenmiş Patlıcan Biber Salatası", 1.2, 7.0, 4.5, 2.4, "1 porsiyon (150g)", 150),
        ("Pancar Salatası (Süzme Yoğurtlu)", 3.5, 8.5, 3.8, 1.8, "1 porsiyon (150g)", 150),
        ("Roka Domates Parmesan Salatası", 3.2, 4.5, 6.5, 1.5, "1 porsiyon (180g)", 180),
        ("Mevsim Salata (Zeytinyağlı)", 1.2, 5.0, 3.5, 1.8, "1 kase (200g)", 200),
        ("Akdeniz Yeşillikleri Salatası (Beyaz Peynirli)", 4.2, 4.5, 7.5, 1.8, "1 kase (220g)", 220),
        ("Sahanda 2 Yumurta (Tereyağlı)", 11.5, 0.8, 14.5, 0.0, "2 yumurta (130g)", 130),
        ("Haşlanmış Yumurta (Katı / Rafadan)", 12.6, 1.1, 10.6, 0.0, "1 adet (55g)", 55),
        ("Sebzeli Omlet (2 Yumurtalı)", 9.5, 3.2, 8.5, 0.8, "1 porsiyon (180g)", 180),
        ("Ispanaklı Beyaz Peynirli Omlet", 11.5, 2.5, 9.5, 1.2, "1 porsiyon (190g)", 190),
        ("Mantarlı Kaşarlı Omlet", 12.0, 2.2, 11.5, 0.6, "1 porsiyon (190g)", 190),
        ("Kavurmalı Yumurta (Sahanda)", 16.5, 1.0, 18.0, 0.0, "1 porsiyon (160g)", 160),
        ("Patatesli Yumurta (Tava)", 6.5, 12.5, 9.5, 1.4, "1 porsiyon (200g)", 200),
        ("Yumurtalı Ekmek (Kızartma)", 8.5, 32.0, 13.5, 1.5, "1 dilim (75g)", 75),
        ("Peynirli Lavaş Tost", 11.5, 34.0, 10.5, 1.8, "1 adet (150g)", 150),
        ("Hindi Fümeli Kaşarlı Tost", 14.5, 29.0, 10.0, 1.8, "1 adet (170g)", 170),
        ("Kavurmalı Bazlama Tost", 14.5, 30.0, 15.5, 1.8, "1 adet (250g)", 250),
        ("Fıstık Ezmeli Muzlu Tost (Tam Buğday)", 9.5, 36.0, 13.5, 4.5, "1 adet (160g)", 160),
        ("Avokadolu Poşe Yumurta Ekşi Mayalı Ekmek", 7.8, 19.5, 10.5, 3.5, "1 porsiyon (210g)", 210),
    ]
    for nm, p, c, f, fib, sl, sg in extra_esnaf:
        add(nm, cat_s, p, c, f, fib, sl, sg, "Esnaf / Ev Yemeği", is_estimated=1)

    # 6c. Ek Sporcu Öğün Kombinasyonları & Hazır Kaseler (Fitness / Cutting / Bulking)
    sporcu_meals = [
        ("Tavuk Göğsü + Basmati Pilavı (Sporcu Tabağı)", 14.5, 20.5, 2.2, 0.6, "1 tabak (350g)", 350),
        ("Tavuk Göğsü + Bulgur Pilavı (Sporcu Tabağı)", 14.2, 18.0, 2.5, 2.4, "1 tabak (350g)", 350),
        ("Dana Kıyma (%5) + Pirinç Pilavı (Sporcu Tabağı)", 13.8, 20.5, 4.2, 0.5, "1 tabak (350g)", 350),
        ("Ton Balıklı Tam Buğday Makarna (Sporcu)", 12.5, 22.0, 2.2, 2.8, "1 tabak (320g)", 320),
        ("Yulaf Lapası (Sütlü, Sade)", 4.8, 16.5, 2.5, 2.4, "1 kase (280g)", 280),
        ("Proteinli Yulaf Lapası (Whey + Yulaf + Su)", 12.5, 14.5, 2.2, 2.4, "1 kase (280g)", 280),
        ("Overnight Oats (Yulaf + Chia + Yoğurt)", 6.5, 18.0, 4.5, 4.2, "1 kavanoz (260g)", 260),
        ("Yulaflı Muzlu Fit Pankek (Yumurtalı)", 9.5, 24.0, 5.5, 3.2, "1 porsiyon / 3 adet (160g)", 160),
        ("Lor Peynirli Yulaf Omleti", 14.5, 12.5, 6.2, 1.8, "1 porsiyon (200g)", 200),
        ("Fırınlanmış Baharatlı Tatlı Patates", 2.0, 24.0, 3.5, 3.5, "1 porsiyon (200g)", 200),
        ("Airfryer Çıtır Patates (Az Yağlı)", 2.8, 26.0, 3.5, 2.8, "1 porsiyon (200g)", 200),
        ("Airfryer Çıtır Tavuk Göğsü (Mısır Gevrekli)", 24.0, 12.0, 4.0, 0.8, "1 porsiyon (200g)", 200),
        ("Izgara Somon + Haşlanmış Brokoli", 13.5, 3.5, 7.5, 1.5, "1 tabak (300g)", 300),
        ("Izgara Hindi Göğsü + Kinoa Salatası", 15.0, 14.5, 2.5, 2.2, "1 tabak (320g)", 320),
        ("Yüksek Proteinli Tavuklu Sandviç (Tam Buğday)", 15.5, 24.0, 4.5, 3.2, "1 adet (220g)", 220),
        ("Ton Balıklı Kepekli Sandviç", 13.5, 23.0, 3.5, 3.0, "1 adet (210g)", 210),
        ("Hindi Fümeli Lorlu Lavaş Dürüm", 14.0, 22.0, 3.8, 2.0, "1 dürüm (180g)", 180),
        ("Cream of Rice + Whey Protein Kasesi (Pişmiş)", 10.5, 19.0, 1.0, 0.5, "1 kase (280g)", 280),
        ("Süzme Yoğurt + Bal + Ceviz Kasesi", 6.5, 13.5, 10.5, 0.8, "1 kase (200g)", 200),
        ("Süzme Yoğurt + Çilek + Chia Kasesi", 5.8, 9.5, 4.5, 3.2, "1 kase (220g)", 220),
        ("Quark + Yaban Mersini + Granola", 8.5, 16.5, 3.5, 2.2, "1 kase (200g)", 200),
        ("Haşlanmış Nohut (Baharatlı Atıştırmalık)", 8.9, 27.4, 2.6, 7.6, "1 kase (150g)", 150),
        ("Haşlanmış Edamame (Tuzlu)", 11.9, 8.9, 5.2, 5.2, "1 kase (120g)", 120),
        ("Fırınlanmış Nohut Cipsi (Ev Yapımı)", 17.5, 54.0, 8.5, 14.0, "1 kase (60g)", 60),
        ("Proteinli Muzlu Süt Shake", 8.5, 11.5, 1.5, 0.8, "1 shaker (350ml)", 350),
    ]
    for nm, p, c, f, fib, sl, sg in sporcu_meals:
        add(nm, "Fit & Sporcu Öğünleri", p, c, f, fib, sl, sg, "Ev / Sporcu", is_estimated=1)

    # 6d. Ek Zincir & Kafe İçecek/Tatlı Çeşitleri (Tall/Venti/Özel)
    extra_chains = [
        ("Iced White Chocolate Mocha", "Starbucks", 2.2, 10.5, 3.0, 0.1, "Grande (473ml)", 473),
        ("Iced Caramel Macchiato", "Starbucks", 2.0, 8.5, 1.6, 0.0, "Grande (473ml)", 473),
        ("Iced Americano (Şekersiz)", "Starbucks", 0.1, 0.3, 0.0, 0.0, "Grande (473ml)", 473),
        ("Pumpkin Spice Latte", "Starbucks", 2.6, 10.8, 2.8, 0.2, "Grande (473ml)", 473),
        ("Toffee Nut Latte", "Starbucks", 2.5, 10.2, 2.6, 0.1, "Grande (473ml)", 473),
        ("Berry Hibiscus Refresha", "Starbucks", 0.1, 7.5, 0.0, 0.2, "Grande (473ml)", 473),
        ("Cool Lime Refresha", "Starbucks", 0.0, 6.8, 0.0, 0.1, "Grande (473ml)", 473),
        ("Mango Dragonfruit Refresha", "Starbucks", 0.1, 7.8, 0.0, 0.2, "Grande (473ml)", 473),
        ("Starbucks Çikolatalı Kruvasan", "Starbucks", 8.0, 47.0, 23.5, 2.4, "1 adet (80g)", 80),
        ("Starbucks Peynirli Simit Sandviç", "Starbucks", 11.5, 44.0, 11.5, 2.4, "1 adet (160g)", 160),
        ("Kahve Dünyası Filtre Kahve", "Kahve Dünyası", 0.1, 0.2, 0.0, 0.0, "Orta (350ml)", 350),
        ("Kahve Dünyası Buzlu Latte", "Kahve Dünyası", 2.2, 3.5, 1.2, 0.0, "Orta (350ml)", 350),
        ("Kahve Dünyası Frappe (Klasik)", "Kahve Dünyası", 1.8, 12.0, 2.2, 0.0, "Orta (350ml)", 350),
        ("Kahve Dünyası Gofrik (Antep Fıstıklı)", "Kahve Dünyası", 9.0, 48.0, 32.0, 3.5, "1 adet (33g)", 33),
        ("Popeyes Deluxe Burger", "Popeyes", 13.0, 23.0, 13.0, 1.3, "1 adet (220g)", 220),
        ("Popeyes 4'lü Tenders", "Popeyes", 17.5, 16.0, 13.0, 0.8, "4 adet (120g)", 120),
        ("KFC Gamer Box (Ortalama)", "KFC", 13.0, 25.0, 13.0, 1.5, "1 menü (360g)", 360),
        ("Arby's Classic Roast Beef", "Arby's", 14.5, 22.0, 9.5, 1.2, "1 adet (160g)", 160),
        ("Arby's Beef 'n Cheddar", "Arby's", 13.5, 23.5, 11.5, 1.2, "1 adet (195g)", 195),
        ("Arby's Kıvırcık Patates (Orta)", "Arby's", 3.6, 39.0, 16.5, 3.5, "1 orta boy (120g)", 120),
        ("Subway Tavuk Teriyaki (15cm Tam Buğday)", "Subway", 11.5, 24.5, 3.5, 2.5, "15cm (225g)", 225),
        ("Subway Hindi Füme (15cm Tam Buğday)", "Subway", 10.5, 22.5, 2.8, 2.5, "15cm (215g)", 215),
        ("Subway Ton Balıklı (15cm)", "Subway", 10.2, 21.0, 10.5, 2.2, "15cm (230g)", 230),
        ("Subway İtalyan BMT (15cm)", "Subway", 11.2, 22.0, 8.8, 2.2, "15cm (220g)", 220),
        ("Little Caesars Pepperoni Pizza (Dilim)", "Little Caesars", 11.5, 30.0, 11.5, 1.8, "1 dilim (105g)", 105),
        ("Terra Pizza Karışık (Dilim)", "Terra Pizza", 11.2, 29.5, 11.0, 1.8, "1 dilim (110g)", 110),
        ("Baydöner Tek İskender", "Baydöner", 12.5, 19.5, 15.0, 1.2, "1 porsiyon (360g)", 360),
        ("HD İskender (1 Porsiyon)", "HD İskender", 12.5, 19.5, 15.5, 1.2, "1 porsiyon (370g)", 370),
        ("Öncü Döner Tavuk Zurna Dürüm", "Öncü Döner", 11.8, 27.5, 11.2, 1.7, "1 zurna (320g)", 320),
        ("Maydonoz Döner Tavuk Dürüm", "Maydonoz Döner", 12.2, 26.5, 10.5, 1.7, "1 dürüm (280g)", 280),
        ("Komagene Çiğ Köfte Dürüm", "Komagene", 5.6, 36.5, 5.5, 3.8, "1 dürüm (185g)", 185),
        ("Oses Çiğ Köfte Dürüm", "Oses", 5.6, 36.0, 5.5, 3.8, "1 dürüm (185g)", 185),
        ("Simit Sarayı Simit Burger", "Simit Sarayı", 12.0, 34.0, 11.5, 2.2, "1 adet (190g)", 190),
        ("Simit Sarayı Kaşarlı Simit", "Simit Sarayı", 11.8, 48.0, 11.5, 2.6, "1 adet (130g)", 130),
        ("Simit Sarayı Peynirli Su Böreği", "Simit Sarayı", 10.2, 31.0, 14.5, 1.4, "1 porsiyon (160g)", 160),
        ("Mado Maraş Kesme Dondurma (Sade)", "Mado", 4.4, 24.5, 9.0, 0.2, "1 porsiyon (120g)", 120),
        ("Mado Fıstıklı Baklava (Porsiyon)", "Mado", 6.8, 52.0, 22.0, 2.2, "1 porsiyon (160g)", 160),
        ("Özsüt Kazandibi", "Özsüt", 4.2, 28.0, 4.2, 0.2, "1 porsiyon (170g)", 170),
        ("Özsüt Profiterol", "Özsüt", 5.5, 31.0, 14.5, 1.2, "1 porsiyon (170g)", 170),
        ("Midpoint Tavuk Şinitzel (Patatesli)", "Midpoint", 12.5, 22.0, 12.5, 1.6, "1 tabak (340g)", 340),
        ("BigChefs Izgara Tavuklu Kinoa Bowl", "BigChefs", 11.5, 15.5, 6.5, 3.2, "1 kase (320g)", 320),
        ("Happy Moon's Tavuklu Penne Alfredo", "Happy Moon's", 9.5, 22.0, 9.5, 1.4, "1 tabak (340g)", 340),
        ("Dürümle Adana Dürüm", "Dürümle", 13.8, 24.5, 13.5, 1.6, "1 dürüm (240g)", 240),
        ("Dürümle Tavuk Şiş Dürüm", "Dürümle", 15.0, 23.5, 6.8, 1.6, "1 dürüm (240g)", 240),
        ("Dürümle Cheddarlı Et Dürüm", "Dürümle", 14.5, 23.0, 13.5, 1.5, "1 dürüm (250g)", 250),
    ]
    for nm, br, p, c, f, fib, sl, sg in extra_chains:
        add(nm, cat_z, p, c, f, fib, sl, sg, br, is_estimated=1)

    return items


# ---------------------------------------------------------------------------
# PART 2: Open Food Facts TR Real Market Products (Barcoded!)
# ---------------------------------------------------------------------------

def _map_off_category(tags: list[str], name_norm: str) -> str:
    joined = " ".join(tags).lower()
    if any(k in joined or k in name_norm for k in ("protein", "whey", "supplement", "amino", "creatine", "kreatin")):
        return "Supplement"
    if any(k in joined or k in name_norm for k in ("chocolate", "cikolata", "biscuit", "biskuvi", "wafer", "gofret", "cake", "kek", "candy", "seker", "chips", "cips", "kraker", "cookie", "bar", "halva", "helva", "lokum")):
        return "Tatlı & Atıştırmalık"
    if any(k in joined or k in name_norm for k in ("beverage", "drink", "soda", "cola", "juice", "meyve suyu", "tea", "cay", "coffee", "kahve", "water", "maden suyu", "ayran", "kefir", "energy")):
        return "İçecek"
    if any(k in joined or k in name_norm for k in ("dairy", "milk", "sut", "yogurt", "yogurt", "cheese", "peynir", "butter", "tereyag", "egg", "yumurta", "labne", "kaymak", "lor")):
        return "Yumurta & Süt Ürünleri"
    if any(k in joined or k in name_norm for k in ("meat", "poultry", "chicken", "tavuk", "beef", "dana", "sucuk", "salam", "sosis", "hindi", "pastirma", "kavurma", "kofte")):
        return "Et & Tavuk"
    if any(k in joined or k in name_norm for k in ("fish", "seafood", "tuna", "ton balig", "somon", "hamsi", "sardalya")):
        return "Balık & Deniz Ürünleri"
    if any(k in joined or k in name_norm for k in ("bread", "ekmek", "bakery", "lavas", "simit", "borek", "galeta", "grissini", "tortilla", "yufka")):
        return "Ekmek & Hamur İşi"
    if any(k in joined or k in name_norm for k in ("pasta", "makarna", "rice", "pirinc", "bulgur", "oat", "yulaf", "cereal", "gevrek", "granola", "flour", "un", "lentil", "mercimek", "nohut", "fasulye", "noodle")):
        return "Tahıl & Bakliyat"
    if any(k in joined or k in name_norm for k in ("nut", "badem", "findik", "fistik", "ceviz", "kaju", "cekirdek", "olive", "zeytin", "oil", "yag", "tahin", "ezme", "peanut")):
        return "Yağ & Kuruyemiş"
    if any(k in joined or k in name_norm for k in ("sauce", "sos", "ketcap", "mayonez", "salca", "hardal", "sirke", "baharat", "recel", "bal", "pekmez")):
        return "Sos & Çeşni"
    if any(k in joined or k in name_norm for k in ("fruit", "meyve", "hurma", "incir", "kayisi", "uzum")):
        return "Meyve"
    if any(k in joined or k in name_norm for k in ("vegetable", "sebze", "tursu", "konserve", "corba", "soup")):
        return "Sebze"
    return "Market Ürünleri"


def _parse_serving(serving_size: Any, serving_quantity: Any) -> tuple[str, float]:
    sg = 100.0
    if serving_quantity is not None:
        try:
            val = float(serving_quantity)
            if 1.0 <= val <= 2000.0:
                sg = round(val, 1)
        except (ValueError, TypeError):
            pass

    raw_label = str(serving_size or "").strip()
    if sg == 100.0 and raw_label:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:g|gr|gram|ml)\b", raw_label, flags=re.IGNORECASE)
        if m:
            try:
                val = float(m.group(1).replace(",", "."))
                if 1.0 <= val <= 2000.0:
                    sg = round(val, 1)
            except ValueError:
                pass

    if raw_label and len(raw_label) <= 45:
        label = raw_label
    elif sg != 100.0:
        label = f"1 porsiyon ({int(round(sg))}g)"
    else:
        label = "100g"
    return label, sg


def _is_clean_product_name(name: str) -> bool:
    if not name or len(name) < 3 or len(name) > 88:
        return False
    low = name.lower()
    if "http://" in low or "https://" in low or "<" in low:
        return False
    if any(bad in low for bad in ("fake product", "test product", "dummy", "asdf", "qwerty")):
        return False
    # Reject names that are mostly non-Latin scripts (Arabic/Cyrillic/CJK/etc.)
    letters = [ch for ch in name if ch.isalpha()]
    if len(letters) < 3:
        return False
    latin_letters = sum(1 for ch in letters if ord(ch) < 0x0250)
    if latin_letters / len(letters) < 0.85:
        return False
    # Reject garbage all-digit or repeated-punctuation names
    if re.fullmatch(r"[\d\W_]+", name):
        return False
    return True


def _clean_brand(raw_brands: Any) -> str:
    if isinstance(raw_brands, list):
        candidates = [str(b) for b in raw_brands if b]
    elif isinstance(raw_brands, str):
        candidates = [b.strip() for b in raw_brands.split(",") if b.strip()]
    else:
        return ""
    for b in candidates:
        b = b.strip()
        if ":" in b:
            prefix, rest = b.split(":", 1)
            if len(prefix) <= 3:
                b = rest.strip()
        if not b or len(b) < 2 or len(b) > 40:
            continue
        low = b.lower()
        if any(bad in low for bad in ("fake", "test", "unknown", "none")):
            continue
        if _is_clean_product_name(b):
            return b.title() if b.islower() else b
    return ""


def _extract_off_product(prod: dict[str, Any]) -> dict[str, Any] | None:
    name = (prod.get("product_name_tr") or prod.get("product_name") or "").strip()
    name = re.sub(r"\s+", " ", name)
    if not _is_clean_product_name(name):
        return None

    brand = _clean_brand(prod.get("brands"))
    # Prepend brand if not already in name and brand is clean
    if brand and len(brand) >= 2 and normalize_tr(brand) not in normalize_tr(name):
        if len(name) + len(brand) + 1 <= 88:
            full_name = f"{brand} {name}"
        else:
            full_name = name
    else:
        full_name = name

    nut = prod.get("nutriments") or {}
    if not isinstance(nut, dict):
        return None

    kcal_raw = nut.get("energy-kcal_100g")
    if kcal_raw is None:
        kj = nut.get("energy-kj_100g") or nut.get("energy_100g")
        if kj is not None:
            try:
                kcal_raw = float(kj) / 4.184
            except (ValueError, TypeError):
                return None
    p_raw = nut.get("proteins_100g")
    c_raw = nut.get("carbohydrates_100g")
    f_raw = nut.get("fat_100g")
    fib_raw = nut.get("fiber_100g", 0.0)

    if kcal_raw is None or p_raw is None or c_raw is None or f_raw is None:
        return None

    try:
        kcal = float(kcal_raw)
        p = float(p_raw)
        c = float(c_raw)
        f = float(f_raw)
        fib = float(fib_raw) if fib_raw is not None else 0.0
    except (ValueError, TypeError):
        return None

    if not atwater_ok(kcal, p, c, f, fib):
        return None

    barcode = re.sub(r"\D", "", str(prod.get("code") or ""))
    if len(barcode) < 8 or len(barcode) > 14:
        barcode = ""

    tags = prod.get("categories_tags") or []
    if not isinstance(tags, list):
        tags = []
    category = _map_off_category([str(t) for t in tags], normalize_tr(full_name))
    serving_label, serving_grams = _parse_serving(prod.get("serving_size"), prod.get("serving_quantity"))

    return make_item(
        name=full_name,
        category=category,
        kcal=kcal,
        protein=p,
        carbs=c,
        fat=f,
        fiber=fib,
        brand=brand,
        barcode=barcode,
        serving_label=serving_label,
        serving_grams=serving_grams,
        is_estimated=0,
        source="openfoodfacts_tr",
    )


def fetch_openfoodfacts_turkey(target_count: int = 2300) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    seen_barcodes: set[str] = set()

    # Load any previously fetched OFF items from existing JSON to avoid losing work
    if OUTPUT_PATH.exists():
        try:
            prev = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
            for it in prev:
                if it.get("source") == "openfoodfacts_tr" and atwater_ok(
                    it["kcal"], it["protein"], it["carbs"], it["fat"], it.get("fiber", 0.0)
                ):
                    norm = normalize_tr(it["name"])
                    if norm and norm not in seen_names:
                        seen_names.add(norm)
                        if it.get("barcode"):
                            seen_barcodes.add(it["barcode"])
                        collected.append(it)
            if collected:
                print(f"  [CACHE] Reused {len(collected)} verified OFF TR items", flush=True)
        except Exception:
            pass

    fields = "code,product_name,brands,categories_tags,nutriments,serving_size,serving_quantity"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    queries = [
        ('tr-all', 'countries:"en:turkey" AND states_tags:"en:nutrition-facts-completed"', 40),
    ]

    with httpx.Client(headers=headers, timeout=25.0, follow_redirects=True) as client:
        for label, q_str, max_pages in queries:
            for page in range(1, max_pages + 1):
                if len(collected) >= target_count:
                    break
                data = None
                for attempt in range(3):
                    try:
                        resp = client.get(
                            "https://search.openfoodfacts.org/search",
                            params={
                                "q": q_str,
                                "sort_by": "-unique_scans_n",
                                "page": page,
                                "page_size": 100,
                                "fields": fields,
                            },
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            break
                        if resp.status_code == 429:
                            time.sleep(2.5 * (attempt + 1))
                        else:
                            time.sleep(0.8)
                    except Exception:
                        time.sleep(1.0)
                if not data:
                    print(f"  [WARN] SAL {label} page {page} skipped", flush=True)
                    continue

                hits = data.get("hits") or []
                if not hits:
                    break

                added_this_page = 0
                for prod in hits:
                    item = _extract_off_product(prod)
                    if not item:
                        continue
                    norm = normalize_tr(item["name"])
                    if norm in seen_names:
                        continue
                    if item["barcode"] and item["barcode"] in seen_barcodes:
                        continue
                    seen_names.add(norm)
                    if item["barcode"]:
                        seen_barcodes.add(item["barcode"])
                    collected.append(item)
                    added_this_page += 1

                print(f"  [SAL {label}] page {page:02d}: +{added_this_page} (total={len(collected)})", flush=True)
                if len(hits) < 50:
                    break
                time.sleep(0.15)

    return collected


def load_existing_seed_names() -> set[str]:
    """Read existing SEED_FOODS names so we don't duplicate them unnecessarily."""
    sys.path.insert(0, str(PROJECT_ROOT / "backend"))
    try:
        from app.seed_foods import SEED_FOODS  # type: ignore

        return {normalize_tr(row[0]) for row in SEED_FOODS if row and row[0]}
    except Exception:
        return set()


def main() -> int:
    print("=== Building Kalori Takip 3,000+ Turkish Foods Catalog ===", flush=True)
    existing_seed_names = load_existing_seed_names()
    print(f"Existing seed_foods.py items: {len(existing_seed_names)}", flush=True)

    curated = build_curated_turkish_foods()
    print(f"Curated Turkish pastane/sokak/esnaf/zincir/fit items built: {len(curated)}", flush=True)

    print("Fetching real Turkey market products from Open Food Facts TR API...", flush=True)
    off_items = fetch_openfoodfacts_turkey(target_count=2350)
    print(f"Open Food Facts TR clean items fetched: {len(off_items)}", flush=True)

    # Merge: Curated first (high priority Turkish unmeasurable & everyday foods), then OFF TR
    final_items: list[dict[str, Any]] = []
    seen_norms: set[str] = set()
    seen_barcodes: set[str] = set()

    for item in curated + off_items:
        norm = normalize_tr(item["name"])
        if not norm or norm in seen_norms:
            continue
        # Validate Atwater strictly
        if not atwater_ok(item["kcal"], item["protein"], item["carbs"], item["fat"], item["fiber"]):
            continue
        bc = item.get("barcode", "")
        if bc and bc in seen_barcodes:
            item = {**item, "barcode": ""}
        elif bc:
            seen_barcodes.add(bc)
        seen_norms.add(norm)
        final_items.append(item)

    # Stats
    by_cat: dict[str, int] = {}
    by_src: dict[str, int] = {}
    estimated_cnt = 0
    barcoded_cnt = 0
    for it in final_items:
        by_cat[it["category"]] = by_cat.get(it["category"], 0) + 1
        by_src[it["source"]] = by_src.get(it["source"], 0) + 1
        if it["is_estimated"]:
            estimated_cnt += 1
        if it["barcode"]:
            barcoded_cnt += 1

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(final_items, ensure_ascii=False, indent=2), encoding="utf-8")

    unique_with_seed = len(seen_norms | existing_seed_names)
    print("\n=== CATALOG SUMMARY ===")
    print(f"Output file        : {OUTPUT_PATH}")
    print(f"JSON item count    : {len(final_items)}")
    print(f"Combined w/ seed   : {unique_with_seed} unique items")
    print(f"By source          : {by_src}")
    print(f"Estimated (esnaf)  : {estimated_cnt}")
    print(f"Barcoded (EAN)     : {barcoded_cnt}")
    print("By category:")
    for cat, cnt in sorted(by_cat.items(), key=lambda x: -x[1]):
        print(f"  {cat:<26}: {cnt}")

    if len(final_items) < 3000:
        print(f"[ERROR] JSON item count {len(final_items)} < 3000!", file=sys.stderr)
        return 1
    print("\n[PASS] >= 3,000 validated Turkish food items generated cleanly!")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
