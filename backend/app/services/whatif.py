"""What-If simulator, dynamic planned-meal rebalancer, scale/water warning & craving rescue."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from app.services.nutrition_calc import compute_food_macros
from app.services.nutrition_service import (
    create_nutrition_entry,
    get_day_summary,
    get_food_by_id,
    get_profile_dict,
    patch_nutrition_entry,
)
from app.utils import normalize_tr, r1, r2


def _round_grams(grams: float, current_grams: float) -> float:
    if grams <= 0:
        return 0.0
    if current_grams <= 25:
        return float(round(grams))
    return float(round(grams / 5.0) * 5.0)


def _classify_trim_tier(entry: dict[str, Any], food_category: str) -> tuple[int, float, str]:
    """Return (priority_tier, max_trim_fraction, reason_template).

    Lower tier number = trimmed FIRST so muscle-preserving protein stays intact!
    """
    cal = max(float(entry["calories"]), 1.0)
    pro_ratio = (float(entry["protein_g"]) * 4.0) / cal
    carb_ratio = (float(entry["carbs_g"]) * 4.0) / cal
    fat_ratio = (float(entry["fat_g"]) * 9.0) / cal
    cat_norm = normalize_tr(food_category)
    name_norm = normalize_tr(entry["food_name"])

    # Tier 1: Pure fats, oils, nuts, sweets, sauces, high-fat snacks
    if (
        fat_ratio >= 0.55
        and pro_ratio < 0.22
        or any(k in cat_norm for k in ("yag", "kuruyemis", "tatli", "atistirmalik"))
        or any(k in name_norm for k in ("zeytinyagi", "tereyagi", "mayonez", "fistik ezmesi", "badem", "ceviz", "findik"))
    ):
        return (
            1,
            0.85,
            "Yüksek yağlı/yoğun kalorili planlı kalemden kısarak protein hedefini neredeyse hiç etkilemeden dengeledik.",
        )

    # Tier 2: High-carb staples (rice, pasta, bulgur, potato, oats, bread, lavash)
    if (
        carb_ratio >= 0.45
        and pro_ratio < 0.25
        or any(k in cat_norm for k in ("tahil", "ekmek", "hamur"))
        or any(
            k in name_norm
            for k in ("pirinc", "bulgur", "makarna", "patates", "yulaf", "ekmek", "lavas", "pilav")
        )
    ):
        return (
            2,
            0.78,
            "Yüksek karbonhidratlı planlı kalemden düşerek günlük protein hedefini koruyup fazlayı dengeledik.",
        )

    # Tier 3: Mixed dishes, dairy, fruits, legumes
    if pro_ratio < 0.45:
        return (
            3,
            0.55,
            "Karma/orta proteinli planlı öğünden makul gramaj kısarak kalan kalori açığını kapattık.",
        )

    # Tier 4: Lean high-protein sources (chicken breast, turkey, egg whites, lean beef, whey)
    return (
        4,
        0.30,
        "Karbonhidrat ve yağ kısıntısı tek başına yetmediği için protein hedefini bozmadan sınırlı oranda ayarladık.",
    )


def _compute_water_retention(
    extra_carbs_g: float, extra_sodium_mg: float, extra_grams: float
) -> float:
    """Estimate next-morning transient scale bump (kg) from glycogen water + sodium + GI mass."""
    # ~3g water per gram of stored glycogen (partial storage factor for single meal)
    glycogen_water_kg = (max(0.0, extra_carbs_g) * 2.8) / 1000.0
    # Sodium extracellular pull when meal adds significant salt (>400mg)
    sodium_water_kg = 0.0
    if extra_sodium_mg >= 400:
        sodium_water_kg = min(0.75, ((extra_sodium_mg - 200.0) / 1000.0) * 0.26)
    # Small physical gut content component for large meals
    gi_mass_kg = min(0.30, (max(0.0, extra_grams) / 1000.0) * 0.35)
    total = glycogen_water_kg + sodium_water_kg + gi_mass_kg
    return r2(min(2.2, max(0.0, total)))


def simulate_whatif(
    conn: Any,
    user_id: int,
    payload: dict[str, Any],
    ai_comment_fn: Any = None,
) -> dict[str, Any]:
    target_date = payload["date"]
    profile = get_profile_dict(conn, user_id)
    day = get_day_summary(conn, user_id, target_date)

    food_id = payload.get("food_id")
    unit_count = payload.get("unit_count")
    grams = payload.get("grams")
    state = payload.get("state")

    if food_id is not None:
        food = get_food_by_id(conn, int(food_id), user_id=user_id)
        active_state = state or food["default_state"] or "raw"
        if grams is None:
            if unit_count is not None:
                grams = float(unit_count) * float(food["unit_grams"] or 100.0)
            else:
                grams = float(food["unit_grams"] or 100.0)
        macros = compute_food_macros(food, float(grams), active_state)
        extra_cal = macros["calories"]
        extra_pro = macros["protein_g"]
        extra_carb = macros["carbs_g"]
        extra_fat = macros["fat_g"]
        extra_sodium = macros["sodium_mg"]
        if unit_count is not None:
            u_str = f"{unit_count:g} {food['unit_name']}, {round(grams)}g"
        else:
            u_str = f"{round(grams)}g"
        food_label = f"{food['name']} ({u_str})"
    else:
        custom_name = (payload.get("custom_name") or "Plansız Öğün").strip()
        grams = float(grams or 150.0)
        extra_cal = r1(payload.get("custom_calories") or 0.0)
        extra_pro = r1(payload.get("custom_protein_g") or 0.0)
        extra_carb = r1(payload.get("custom_carbs_g") or 0.0)
        extra_fat = r1(payload.get("custom_fat_g") or 0.0)
        extra_sodium = r1(payload.get("custom_sodium_mg") or (extra_cal * 1.4))
        # Derive calories from macros if user entered macros without calories
        if extra_cal <= 0 and (extra_pro > 0 or extra_carb > 0 or extra_fat > 0):
            extra_cal = r1(extra_pro * 4.0 + extra_carb * 4.0 + extra_fat * 9.0)
        food_label = f"{custom_name} ({round(grams)}g)" if payload.get("grams") else custom_name

    extra_macros = {
        "calories": r1(extra_cal),
        "protein_g": r1(extra_pro),
        "carbs_g": r1(extra_carb),
        "fat_g": r1(extra_fat),
        "sodium_mg": r1(extra_sodium),
    }

    targets = day["targets"]
    totals_all = day["totals_all"]

    # Budget considers everything already eaten + planned for today!
    before_remaining = {
        "calories": r1(targets["calories"] - totals_all["calories"]),
        "protein_g": r1(targets["protein_g"] - totals_all["protein_g"]),
        "carbs_g": r1(targets["carbs_g"] - totals_all["carbs_g"]),
        "fat_g": r1(targets["fat_g"] - totals_all["fat_g"]),
    }

    after_remaining = {
        "calories": r1(before_remaining["calories"] - extra_macros["calories"]),
        "protein_g": r1(before_remaining["protein_g"] - extra_macros["protein_g"]),
        "carbs_g": r1(before_remaining["carbs_g"] - extra_macros["carbs_g"]),
        "fat_g": r1(before_remaining["fat_g"] - extra_macros["fat_g"]),
    }

    overshoot_kcal = max(0.0, -after_remaining["calories"])
    theoretical_fat_g = r1(overshoot_kcal / 7.7) if overshoot_kcal > 0 else 0.0
    predicted_water_kg = _compute_water_retention(
        extra_macros["carbs_g"], extra_macros["sodium_mg"], float(grams)
    )

    projected_total_kcal = totals_all["calories"] + extra_macros["calories"]
    tdee = float(profile["tdee"] or 2500)
    still_below_tdee = projected_total_kcal <= tdee

    if overshoot_kcal <= 0:
        scale_warning = (
            f"Harika haber: {food_label} zaten bugünkü kalori hedefinin içinde kalıyor (aşım yok, 0 g teorik yağ artışı). "
            f"Yine de {round(extra_macros['carbs_g'])} g karbonhidrat ve ~{round(extra_macros['sodium_mg'])} mg sodyum "
            f"yüzünden yarın sabah tartıda +{predicted_water_kg:.2f} kg civarı geçici su tutumu görebilirsin — bu kesinlikle yağ değil!"
        )
    else:
        tdee_note = (
            f"Üstelik toplam {round(projected_total_kcal)} kcal hâlâ bakım kalorinin ({round(tdee)} kcal) altında; yani gerçek yağ depolanması neredeyse sıfır, sadece bugünkü kalori açığın azalıyor."
            if still_below_tdee
            else f"Bu aşımın tamamı yağa dönse bile teorik üst sınır en fazla ~{theoretical_fat_g:.0f} g yağ karşılığıdır."
        )
        scale_warning = (
            f"Bugünkü planın üstüne çıkıldığında {round(overshoot_kcal)} kcal aşım oluşuyor (teorik karşılık: {theoretical_fat_g:.1f} g yağ). "
            f"{tdee_note} Ancak {round(extra_macros['carbs_g'])} g karbonhidrat (glikojen suyu) + {round(extra_macros['sodium_mg'])} mg sodyum nedeniyle "
            f"yarın sabah tartıda +{predicted_water_kg:.2f} kg civarı geçici su artışı çıkabilir — sakın panik yapma, 2–3 günde iner!"
        )

    # ---------- Dynamic Plan Rebalancing Algorithm ----------
    rebalance_suggestions: list[dict[str, Any]] = []
    saved_tot = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}

    if overshoot_kcal > 15:
        planned_entries = [
            e for e in day["entries"] if e["status"] == "planned" and e["calories"] > 10 and e["grams"] > 0
        ]
        # Fetch food categories for planned entries
        food_cats: dict[int, str] = {}
        fids = [e["food_id"] for e in planned_entries if e["food_id"] is not None]
        if fids:
            placeholders = ",".join("?" for _ in fids)
            for row in conn.execute(
                f"SELECT id, category FROM foods WHERE id IN ({placeholders})", fids
            ).fetchall():
                food_cats[row["id"]] = row["category"]

        # Sort by (tier ASC, calories DESC) so largest carb/fat items get trimmed cleanly first
        ranked: list[tuple[int, float, float, str, dict[str, Any]]] = []
        for e in planned_entries:
            cat = food_cats.get(e["food_id"], "") if e["food_id"] else ""
            tier, max_frac, reason = _classify_trim_tier(e, cat)
            ranked.append((tier, -float(e["calories"]), max_frac, reason, e))
        ranked.sort(key=lambda x: (x[0], x[1]))

        kcal_left_to_save = overshoot_kcal
        # Track minimum protein floor (protect at least 80% of daily protein target if possible)
        projected_protein = totals_all["protein_g"] + extra_macros["protein_g"]
        protein_floor = targets["protein_g"] * 0.80

        for tier, _neg_cal, max_frac, reason, entry in ranked:
            if kcal_left_to_save <= 15:
                break

            cur_grams = float(entry["grams"])
            cur_cal = float(entry["calories"])
            cur_pro = float(entry["protein_g"])
            cur_carb = float(entry["carbs_g"])
            cur_fat = float(entry["fat_g"])

            cal_per_g = cur_cal / cur_grams
            if cal_per_g <= 0:
                continue

            max_trimmable_grams = cur_grams * max_frac
            # On tier 4 (lean protein), guard daily protein floor
            if tier == 4:
                spare_protein = max(0.0, projected_protein - saved_tot["protein_g"] - protein_floor)
                if cur_pro > 0:
                    pro_per_g = cur_pro / cur_grams
                    max_by_protein = spare_protein / max(pro_per_g, 0.01)
                    max_trimmable_grams = min(max_trimmable_grams, max_by_protein)
                if max_trimmable_grams < 10:
                    continue

            needed_grams = kcal_left_to_save / cal_per_g
            trim_grams = min(needed_grams, max_trimmable_grams)
            suggested_grams = _round_grams(cur_grams - trim_grams, cur_grams)

            # Avoid tiny meaningless 1-2g trims
            actual_trim = cur_grams - suggested_grams
            if actual_trim < (3.0 if cur_grams <= 25 else 5.0):
                continue

            frac = actual_trim / cur_grams
            s_cal = r1(cur_cal * frac)
            s_pro = r1(cur_pro * frac)
            s_carb = r1(cur_carb * frac)
            s_fat = r1(cur_fat * frac)

            rebalance_suggestions.append(
                {
                    "entry_id": entry["id"],
                    "food_name": entry["food_name"],
                    "meal_type": entry["meal_type"],
                    "current_grams": r1(cur_grams),
                    "suggested_grams": r1(suggested_grams),
                    "delta_grams": r1(-actual_trim),
                    "saved_calories": s_cal,
                    "saved_protein_g": s_pro,
                    "saved_carbs_g": s_carb,
                    "saved_fat_g": s_fat,
                    "reason": reason,
                }
            )
            saved_tot["calories"] += s_cal
            saved_tot["protein_g"] += s_pro
            saved_tot["carbs_g"] += s_carb
            saved_tot["fat_g"] += s_fat
            kcal_left_to_save = max(0.0, kcal_left_to_save - s_cal)

    post_rebalance_remaining = {
        "calories": r1(after_remaining["calories"] + saved_tot["calories"]),
        "protein_g": r1(after_remaining["protein_g"] + saved_tot["protein_g"]),
        "carbs_g": r1(after_remaining["carbs_g"] + saved_tot["carbs_g"]),
        "fat_g": r1(after_remaining["fat_g"] + saved_tot["fat_g"]),
    }

    # Next-day banking / walking equivalent option (consistent with carry_over_kcal!)
    weight_kg = float(profile["current_weight_kg"] or 80.0)
    kcal_per_walk_min = max(3.5, weight_kg * 0.058)  # brisk walk ~4.7 kcal/min for 82kg
    unbalanced_after_plan = max(0.0, -post_rebalance_remaining["calories"])
    ref_kcal_for_walk = overshoot_kcal if overshoot_kcal > 0 else 0.0

    if overshoot_kcal <= 0:
        banking_explanation = (
            "Bugünkü bütçen zaten kurtarıyor, yarına herhangi bir kalori aktarman veya ekstra yürüyüş yapman gerekmiyor."
        )
        carry_over = 0
        walk_minutes = 0
    elif rebalance_suggestions and unbalanced_after_plan <= 40:
        carry_over = int(round(overshoot_kcal))
        walk_minutes = int(round(ref_kcal_for_walk / kcal_per_walk_min))
        banking_explanation = (
            f"Yukarıdaki planlı öğün revizyonunu tek tıkla uygularsan bugün sıfır aşım ile kapanır! "
            f"Eğer planlı öğünlerine hiç dokunmak istemezsen yarın veya önümüzdeki 2 günde toplam ~{carry_over} kcal "
            f"(günde ~{round(carry_over/2)} kcal) azaltabilir ya da ~{walk_minutes} dk tempolu yürüyüş ekleyebilirsin."
        )
    else:
        carry_over = int(round(unbalanced_after_plan if rebalance_suggestions else overshoot_kcal))
        walk_minutes = int(round(carry_over / kcal_per_walk_min))
        banking_explanation = (
            f"Kalan {carry_over} kcal fazlayı telafi etmek için yarın kendini aç bırakma; önümüzdeki 2 güne bölüp "
            f"günlük ~{round(carry_over/2)} kcal karbonhidrattan kısabilir veya ~{walk_minutes} dk ek tempolu yürüyüş "
            f"(yaklaşık +{round(walk_minutes * 105):,} adım) ile haftalık ortalamanı tamamen dengeleyebilirsin."
        )

    next_day_banking_option = {
        "carry_over_kcal": carry_over,
        "walk_minutes_equivalent": walk_minutes,
        "explanation": banking_explanation,
    }

    # Default warm coach commentary (LLM enhancement happens outside DB lock in router/wrapper!)
    ai_commentary = _build_default_whatif_commentary(
        profile=profile,
        food_label=food_label,
        extra_macros=extra_macros,
        overshoot_kcal=overshoot_kcal,
        theoretical_fat_g=theoretical_fat_g,
        predicted_water_kg=predicted_water_kg,
        rebalance_suggestions=rebalance_suggestions,
        post_rebalance_remaining=post_rebalance_remaining,
    )
    model_used = "default-template"
    fallback_reason: str | None = None

    if payload.get("include_ai_comment", True) and ai_comment_fn is not None:
        try:
            res = ai_comment_fn(
                conn=conn,
                food_label=food_label,
                extra_macros=extra_macros,
                overshoot_kcal=overshoot_kcal,
                theoretical_fat_g=theoretical_fat_g,
                predicted_water_kg=predicted_water_kg,
                rebalance_suggestions=rebalance_suggestions,
                post_rebalance_remaining=post_rebalance_remaining,
            )
            if isinstance(res, tuple):
                llm_text, llm_model, llm_err = res
                if llm_text:
                    ai_commentary = llm_text
                    model_used = llm_model
                else:
                    fallback_reason = llm_err
            elif res:
                ai_commentary = res
                model_used = "llm"
        except Exception as exc:
            fallback_reason = str(exc)

    return {
        "food_label": food_label,
        "extra_macros": extra_macros,
        "before_remaining": before_remaining,
        "after_remaining": after_remaining,
        "theoretical_fat_g": theoretical_fat_g,
        "predicted_water_retention_kg": predicted_water_kg,
        "scale_warning": scale_warning,
        "rebalance_suggestions": rebalance_suggestions,
        "post_rebalance_remaining": post_rebalance_remaining,
        "next_day_banking_option": next_day_banking_option,
        "ai_commentary": ai_commentary,
        "model_used": model_used,
        "fallback_reason": fallback_reason,
    }


def _build_default_whatif_commentary(
    profile: dict[str, Any],
    food_label: str,
    extra_macros: dict[str, float],
    overshoot_kcal: float,
    theoretical_fat_g: float,
    predicted_water_kg: float,
    rebalance_suggestions: list[dict[str, Any]],
    post_rebalance_remaining: dict[str, float],
) -> str:
    name = profile.get("name") or "Dostum"
    if overshoot_kcal <= 0:
        return (
            f"Abiciğim {name}, gönlün rahat olsun: {food_label} (~{round(extra_macros['calories'])} kcal) "
            f"zaten bugünkü bütçenin içinde kalıyor! Keyfini çıkar, yarın tartı +{predicted_water_kg:.2f} kg "
            f"su tutsa bile gülüp geç; yağ yakımın aynen devam ediyor."
        )
    if rebalance_suggestions:
        parts = [
            f"{s['food_name']} ({round(s['current_grams'])}g → {round(s['suggested_grams'])}g)"
            for s in rebalance_suggestions[:3]
        ]
        summary_str = ", ".join(parts)
        return (
            f"Abiciğim {name}, {food_label} yemek istiyorsan hiç stres yapma — bunu planın içine tereyağından kıl çeker gibi oturtabiliriz! "
            f"Kalan planlı öğünlerinden {summary_str} şeklinde ufak bir ayarlama yaparsan gün sonu kalan bütçen "
            f"{round(post_rebalance_remaining['calories']):+d} kcal civarında tertemiz kapanır ve protein hedefin korunur. "
            f"Yarın sabah tartıda +{predicted_water_kg:.2f} kg civarı glikojen/tuz suyu görürsen sakın moralini bozma, gerçek yağ artışı değil; suyunu içip devam!"
        )
    return (
        f"Abiciğim {name}, bugün kalan planlı öğün olmadığı için {food_label} seni hedefin {round(overshoot_kcal)} kcal "
        f"üzerine çıkarıyor (teorik en fazla {theoretical_fat_g:.0f} g yağ karşılığı, yani bir şey kaybetmezsin!). "
        f"Canın çok istiyorsa ye keyfine bak, sakın 'bozdum' deyip ipin ucunu kaçırma; yarın +20–30 dk yürüyüş veya "
        f"ertesi 2 gün pirinçten hafif kısıntıyla haftalık ortalamanı tertemiz dengeleriz."
    )


def apply_whatif_plan(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    target_date = payload["date"]
    extra = payload["extra_entry"]
    adjustments = payload.get("adjustments", [])

    # Security & atomicity guard: verify ALL target planned entries belong to THIS user first!
    for adj in adjustments:
        entry_id = int(adj["entry_id"])
        row = conn.execute(
            "SELECT id FROM nutrition_entries WHERE id = ? AND user_id = ? AND date = ? AND status = 'planned'",
            (entry_id, user_id, target_date),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=404,
                detail=f"Planlı öğün bulunamadı veya bu kullanıcıya ait değil (id={entry_id}).",
            )

    # Preserve estimated sodium for custom entries if client omitted sodium_mg
    sodium_mg = extra.get("sodium_mg")
    if sodium_mg is None and extra.get("food_id") is None:
        cal_est = float(extra.get("calories") or 0.0)
        sodium_mg = r1(cal_est * 1.4) if cal_est > 0 else 0.0

    added = create_nutrition_entry(
        conn,
        user_id,
        {
            "date": target_date,
            "meal_type": extra.get("meal_type") or "ara_ogun",
            "status": "eaten",
            "food_id": extra.get("food_id"),
            "custom_name": extra.get("custom_name"),
            "grams": extra.get("grams") or 100.0,
            "state": extra.get("state"),
            "calories": extra.get("calories"),
            "protein_g": extra.get("protein_g"),
            "carbs_g": extra.get("carbs_g"),
            "fat_g": extra.get("fat_g"),
            "sodium_mg": sodium_mg,
            "notes": extra.get("notes") or "What-If dinamik dengeleme ile eklendi",
        },
    )

    adjusted = 0
    for adj in adjustments:
        entry_id = int(adj["entry_id"])
        new_grams = float(adj["new_grams"])
        if new_grams <= 0:
            conn.execute(
                "DELETE FROM nutrition_entries WHERE id = ? AND user_id = ? AND date = ? AND status = 'planned'",
                (entry_id, user_id, target_date),
            )
        else:
            patch_nutrition_entry(conn, user_id, entry_id, {"grams": new_grams})
        adjusted += 1

    updated_day = get_day_summary(conn, user_id, target_date)
    return {
        "status": "ok",
        "added_entry_id": added["id"],
        "applied_adjustments_count": adjusted,
        "day": updated_day,
    }


_RESCUE_SNACKS: list[dict[str, Any]] = [
    {
        "name": "Sade Maden Suyu + Limon + Tarçınlı Yeşil Çay",
        "portion": "1 şişe + 1 kupa",
        "calories": 5,
        "protein_g": 0,
        "carbs_g": 1,
        "fat_g": 0,
        "why_good": "Sıfıra yakın kaloriyle mide dolgunluğu, elektrolit desteği ve tatlı isteğini kırma.",
    },
    {
        "name": "Büyük Kase Salatalık + Domates + Limon & Az Tuz",
        "portion": "250 g sebze",
        "calories": 42,
        "protein_g": 2,
        "carbs_g": 9,
        "fat_g": 0.4,
        "why_good": "Çok yüksek hacim ve çıtır çiğneme hissi ile gece atıştırma krizini neredeyse bedavaya bastırır.",
    },
    {
        "name": "1 Orta Boy Elma + Tarçın",
        "portion": "160 g",
        "calories": 83,
        "protein_g": 0.5,
        "carbs_g": 22,
        "fat_g": 0.3,
        "why_good": "Pektin lifi ve doğal tatlılık sayesinde tatlı krizini yüksek hacimle çözer.",
    },
    {
        "name": "Yağsız Hava Patlatma Patlamış Mısır",
        "portion": "30 g (devasa kase)",
        "calories": 116,
        "protein_g": 3.9,
        "carbs_g": 23.3,
        "fat_g": 1.4,
        "why_good": "30 gramı koca bir kase doldurur; 4.4 g lif ile film/dizi karşısı cips krizinin en iyi kurtarıcısı.",
    },
    {
        "name": "Sek Quark Sade / Skyr + 100g Çilek + Tarçın",
        "portion": "1 kutu (165g) + 100g çilek",
        "calories": 161,
        "protein_g": 17.5,
        "carbs_g": 14.6,
        "fat_g": 3.6,
        "why_good": "Yüksek yavaş sindirilen kazein proteini + tatlı meyve aromasıyla gece boyu tok tutar ve kası korur.",
    },
    {
        "name": "Tuzsuz Yağsız Lor Peyniri + Domates/Salatalık",
        "portion": "150 g lor + 150 g sebze",
        "calories": 162,
        "protein_g": 27.3,
        "carbs_g": 9.5,
        "fat_g": 2.0,
        "why_good": "BİM/A101 dostu en ekonomik yüksek proteinli gece kurtarıcısı — kazein içeriğiyle gece kas onarımı sağlar.",
    },
    {
        "name": "1 Ölçek Whey Protein + Su (veya Yarım Muz)",
        "portion": "30 g whey (+60g muz)",
        "calories": 168,
        "protein_g": 23.5,
        "carbs_g": 16.0,
        "fat_g": 1.8,
        "why_good": "Çikolata/vanilya aromasıyla tatlı krizini doğrudan keserken 23+ g yüksek kaliteli protein ekler.",
    },
    {
        "name": "Yarım Yağlı Süzme Yoğurt + 1 Tatlı Kaşığı Kakao + Çilek",
        "portion": "180 g yoğurt + 100 g çilek",
        "calories": 185,
        "protein_g": 14.8,
        "carbs_g": 20.0,
        "fat_g": 6.0,
        "why_good": "Puding kıvamında çikolatalı tatlı hissi verir; klasik tatlıların üçte biri kaloride.",
    },
    {
        "name": "Haşlanmış Patates + Baharat + 100g Yoğurt",
        "portion": "200 g patates + 100 g yoğurt",
        "calories": 228,
        "protein_g": 7.6,
        "carbs_g": 44.7,
        "fat_g": 2.2,
        "why_good": "Bilimsel Tokluk İndeksi birincisi! Potasyumu yüksek olduğu için sodyum kaynaklı ödemi de dengeler.",
    },
    {
        "name": "Suda Ton Balığı + Bol Yeşillik & Limon",
        "portion": "1 kutu (112g süzülmüş) + salata",
        "calories": 155,
        "protein_g": 29.0,
        "carbs_g": 6.0,
        "fat_g": 1.2,
        "why_good": "Kalan protein açığın büyükse en düşük kaloride 29 g saf protein basar.",
    },
    {
        "name": "Fellas / Züber Şekersiz Protein Bar",
        "portion": "1 adet (50g)",
        "calories": 173,
        "protein_g": 15.0,
        "carbs_g": 16.0,
        "fat_g": 5.5,
        "why_good": "Dışarıda pratik tatlı krizi kurtarıcısı; şekersiz ve yüksek lifli.",
    },
    {
        "name": "BİM/Migros Protein Puding (Kakaolu)",
        "portion": "1 kase (200g)",
        "calories": 164,
        "protein_g": 20.0,
        "carbs_g": 13.0,
        "fat_g": 3.2,
        "why_good": "Gerçek tatlı hissi verirken 20 g protein sağlar ve akşam açlığını anında kapatır.",
    },
]


def get_craving_rescue(conn: Any, user_id: int, target_date: str) -> dict[str, Any]:
    day = get_day_summary(conn, user_id, target_date)
    rem_cal = r1(day["targets"]["calories"] - day["totals_all"]["calories"])
    rem_pro = r1(day["targets"]["protein_g"] - day["totals_all"]["protein_g"])
    # Also consider remaining vs eaten only if planned == 0
    if day["totals_planned"]["calories"] == 0:
        rem_cal = day["remaining"]["calories"]
        rem_pro = day["remaining"]["protein_g"]

    budget = max(0.0, rem_cal)
    # Choose options fitting inside budget (always include ultra-low cal items)
    fitting = [s for s in _RESCUE_SNACKS if s["calories"] <= max(budget + 15, 50)]
    # Sort to prioritize higher protein if protein is still missing
    if rem_pro >= 20:
        fitting.sort(key=lambda s: (-s["protein_g"], abs(s["calories"] - budget)))
    else:
        fitting.sort(key=lambda s: abs(s["calories"] - min(budget, 180)))

    if not fitting:
        fitting = _RESCUE_SNACKS[:3]
    selected = fitting[:6]

    # Scientific Calorie Banking Analysis (Mustafa's exact 180 kcal -> tomorrow potatoes question!)
    if rem_cal <= 40:
        can_bank = False
        verdict = "Bugün aktarılacak belirgin bir bütçe kalmamış — hedefine zaten ulaşmışsın."
        explanation = (
            "Bugünkü kalori bütçen neredeyse tamamlanmış. Ekstra açlık hissediyorsan sıfır/düşük kalorili "
            "maden suyu, bitki çayı veya salatalık gibi hacimli seçeneklerle geceyi kapatıp yarın taze bütçeyle devam et."
        )
    elif rem_cal <= 350:
        potato_grams = int(round((rem_cal / 77.0) * 100.0))
        rice_grams = int(round((rem_cal / 356.0) * 100.0))
        if rem_pro >= 30:
            can_bank = True
            verdict = (
                f"Kısmen evet ({round(rem_cal)} kcal aktarılabilir) ama bugün {round(rem_pro)} g protein açığın var — "
                "önce proteini kapatman kas koruma için daha doğru!"
            )
            explanation = (
                f"Bilimsel olarak yağ yakımı 24 saatte sıfırlanan bir kronometre değil, haftalık ortalama enerji dengesine göre çalışır; "
                f"dolayısıyla Calorie Banking (kalori bankacılığı) fizyolojik olarak geçerlidir. "
                f"Ancak bugün protein hedefinden {round(rem_pro)} g eksikte kaldığın için bu {round(rem_cal)} kcal'in en azından "
                f"bir kısmını bugün lor/whey/quark gibi saf proteinle kapatman kas protein sentezini (MPS) daha iyi korur. "
                f"Proteinini tamamladıktan sonra kalan kaloriyi yarın antrenman öncesi ~{potato_grams} g patates veya ~{rice_grams} g çiğ pirinç "
                f"olarak eklemek harika bir stratejidir."
            )
        else:
            can_bank = True
            verdict = (
                f"EVET, bilimsel olarak tamamen doğru! Kalan {round(rem_cal)} kcal'i yarına ~{potato_grams} g patates "
                f"(veya ~{rice_grams} g çiğ pirinç) olarak aktarabilirsin."
            )
            explanation = (
                f"Vücut saat 00:00'da metabolik defteri sıfırlamaz; yağ kaybı haftalık toplam kalori açığının sonucudur. "
                f"Protein hedefine zaten çok yakın olduğun için (kalan protein: {round(rem_pro)} g), bugün zorla yemek yerine "
                f"bu {round(rem_cal)} kcal'i yarına aktarıp özellikle ağırlık antrenmanından 2–3 saat önce ~{potato_grams} g haşlanmış patates "
                f"veya ~{rice_grams} g çiğ pirinç olarak tüketmek (Calorie Banking) hem kas glikojenini yükseltir hem antrenman performansını güçlendirir "
                f"hem de haftalık yağ yakım hızını milimetrik korur."
            )
    else:
        can_bank = False
        verdict = (
            f"Dikkat: {round(rem_cal)} kcal tek günden yarına aktarmak için fazla büyük bir açık — bugün bir kısmını mutlaka ye!"
        )
        explanation = (
            f"Calorie Banking 150–300 kcal bandında çok etkilidir; ancak tek günde {round(rem_cal)} kcal eksik bırakmak "
            f"uyku kalitesini bozabilir, kortizolü yükseltebilir, kas korumasını riske atabilir ve ertesi gün aşırı yeme (binge) "
            f"krizini tetikleyebilir. Bugün en azından protein ve temel enerjini tamamlayıp en fazla 200–250 kcal'ini yarına bırak."
        )

    return {
        "remaining_calories": rem_cal,
        "remaining_protein_g": rem_pro,
        "snack_options": selected,
        "banking_analysis": {
            "can_bank": can_bank,
            "verdict": verdict,
            "explanation": explanation,
        },
    }
