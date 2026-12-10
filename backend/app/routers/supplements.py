"""Supplements & vitamins catalog, per-user tracking, meal-trigger reminders & AI stack review."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import (
    MealSupplementTriggerRequest,
    SupplementLogCreate,
    UserSupplementCreate,
    UserSupplementUpdate,
    validate_iso_date,
)
from app.services.ai_coach import (
    STRICT_LANGUAGE_RULE,
    TONE_INSTRUCTIONS,
    _call_llm_safe,
    get_merged_runtime_settings,
)
from app.services.auth_service import (
    finalize_ai_usage_slot,
    get_current_user,
    reserve_ai_usage_slot,
)
from app.services.nutrition_service import get_profile_dict
from app.services.supplement_service import (
    add_user_supplement,
    delete_user_supplement,
    evaluate_meal_trigger,
    get_7d_supplement_adherence,
    get_user_supplements_day,
    list_supplement_catalog,
    log_supplement_taken,
    unlog_supplement_taken,
    update_user_supplement,
)
from app.utils import today_iso

router = APIRouter(prefix="/api/supplements", tags=["supplements"])


def _check_date_param(d: str | None) -> str:
    target = d or today_iso()
    try:
        validate_iso_date(target)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return target


@router.get("/catalog")
def supplements_catalog(
    q: str = Query(default=""),
    category: str = Query(default=""),
    brand: str = Query(default=""),
    limit: int = Query(default=60, ge=1, le=500),
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return list_supplement_catalog(conn, q=q, category=category, brand=brand, limit=limit)


@router.get("/my")
def my_supplements(
    date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    target = _check_date_param(date)
    with get_conn() as conn:
        return get_user_supplements_day(conn, int(current_user["id"]), target)


@router.post("/my", status_code=201)
def create_my_supplement(
    payload: UserSupplementCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return add_user_supplement(conn, int(current_user["id"]), payload.model_dump())


@router.patch("/my/{item_id}")
def patch_my_supplement(
    item_id: int,
    payload: UserSupplementUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return update_user_supplement(
            conn, int(current_user["id"]), item_id, payload.model_dump(exclude_unset=True)
        )


@router.delete("/my/{item_id}")
def remove_my_supplement(
    item_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return delete_user_supplement(conn, int(current_user["id"]), item_id)


@router.post("/log")
def create_supplement_log(
    payload: SupplementLogCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return log_supplement_taken(
            conn,
            user_id=int(current_user["id"]),
            user_supplement_id=payload.user_supplement_id,
            log_date=payload.date,
            meal_context=payload.meal_context,
        )


@router.delete("/log/{user_supplement_id}")
def remove_supplement_log(
    user_supplement_id: int,
    date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    target = _check_date_param(date)
    with get_conn() as conn:
        return unlog_supplement_taken(conn, int(current_user["id"]), user_supplement_id, target)


@router.post("/meal-trigger")
def meal_trigger_supplements(
    payload: MealSupplementTriggerRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return evaluate_meal_trigger(conn, int(current_user["id"]), payload.model_dump())


def _build_offline_supplement_review(
    profile: dict[str, Any],
    active_items: list[dict[str, Any]],
    adherence_7d: dict[str, Any],
) -> str:
    name = profile.get("name") or "Sporcu"
    if not active_items:
        return (
            f"**{name} için Takviye Değerlendirmesi**\n\n"
            "Aktif takviye listen şu an boş. Bilimsel kanıt düzeyi en yüksek (A sınıfı - ISSN) temel başlangıç:\n"
            "- **Kreatin Monohidrat (5g/gün):** Güç ve kas koruması için her gün herhangi bir öğünle.\n"
            "- **Vitamin D3+K2 & Omega-3:** Yağ içeren ana öğünle birlikte.\n"
            "- **Whey Protein:** Günlük protein hedefin (hedef: "
            f"{profile.get('target_protein_g', 160)}g) besinlerle dolmadığında pratik destek."
        )

    lines = [
        f"**{name} — Bilimsel Takviye Stack Analizi (7 Günlük Uyum: %{adherence_7d['adherence_7d_pct']:.0f})**",
        "",
        f"Aktif **{len(active_items)} takviye** takip ediyorsun:",
    ]
    warnings: list[str] = []
    for it in active_items:
        grade = f" [{it['evidence_grade']}]" if it.get("evidence_grade") else ""
        lines.append(f"- **{it['name']}** ({it['dose']}) — Zamanlama: *{it['timing_label']}* ({it['reminder_time']}){grade}")
        if it.get("interaction_warning"):
            warnings.append(f"{it['name']}: {it['interaction_warning']}")

    lines.append("")
    lines.append("**Zamanlama & Emilim Önerileri:**")
    lines.append("- Yağda çözünen vitaminleri (D3+K2, Omega-3) mutlaka en az 5-10g yağ içeren öğünle al.")
    lines.append("- Demir/B12 gibi aç karnına alınan takviyeleri çay/kahve ve süt ürünlerinden en az 2 saat ayır.")
    lines.append("- Kreatin zamanlaması esnektir; her gün aynı öğünle bol suyla almak istikrar sağlar.")
    if warnings:
        lines.append("")
        lines.append("**Etkileşim Uyarıları:**")
        for w in warnings[:5]:
            lines.append(f"- {w}")
    return "\n".join(lines)


@router.post("/ai-review")
def ai_review_supplements(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Lock-free, quota-enforced AI scientific review of user's active supplement stack."""
    user_id = int(current_user["id"])
    today = today_iso()

    with get_conn() as conn:
        usage_log_id, _ = reserve_ai_usage_slot(
            conn, current_user, endpoint="supplement_review", raise_on_limit=True
        )
        profile = get_profile_dict(conn, user_id)
        day_data = get_user_supplements_day(conn, user_id, today)
        adherence_7d = get_7d_supplement_adherence(conn, user_id, today)
        settings = get_merged_runtime_settings(conn, user_id)

    active_items = [it for it in day_data["items"] if it["is_active"]]
    stack_desc = "\n".join(
        f"- {it['name']} ({it['brand'] or 'Özel'}, doz: {it['dose']}, kural: {it['timing_label']}, "
        f"saat: {it['reminder_time']}, bugün alındı: {'Evet' if it['taken_today'] else 'Hayır'}, "
        f"kanıt: {it['evidence_grade'] or 'Genel'}, uyarı: {it['interaction_warning'] or 'yok'})"
        for it in active_items
    ) or "- Henüz aktif takviye eklenmemiş."

    tone = settings.get("tone") or "samimi"
    user_name = profile.get("name") or "Kullanıcı"
    system_prompt = (
        f"Sen {user_name} için spor beslenmesi, farmakoloji/emilim ve kanıta dayalı takviye koçusun.\n"
        f"{STRICT_LANGUAGE_RULE}\n"
        f"{TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS['samimi'])}\n"
        "GÖREV: Kullanıcının aktif takviye listesini, profil hedefini ve 7 günlük uyumunu analiz et:\n"
        "1) Kanıt düzeyini ve gereksiz/çakışan takviye olup olmadığını değerlendir,\n"
        "2) Öğün/yağ/kafein/uyku zamanlamasını optimize et,\n"
        "3) 2-3 net aksiyon maddesi ver (160-260 kelime, Türkçe, tıbbi teşhis koymadan)."
    )
    user_prompt = (
        f"Kullanıcı: {user_name} | {profile['current_weight_kg']}kg -> hedef {profile['target_weight_kg']}kg | "
        f"Kalori hedefi: {profile['target_calories']} kcal, Protein: {profile['target_protein_g']}g, "
        f"Haftada {profile['training_days_per_week']} gün antrenman.\n"
        f"7 günlük takviye uyumu: %{adherence_7d['adherence_7d_pct']} ({adherence_7d['logs_7d']} kayıt).\n"
        f"Aktif Takviyeler:\n{stack_desc}"
    )

    try:
        llm_reply, model_used, fallback_reason = _call_llm_safe(
            settings,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            timeout=60.0,
            max_tokens=700,
        )
    except Exception:
        with get_conn() as conn:
            finalize_ai_usage_slot(conn, usage_log_id, None)
        raise

    if not llm_reply:
        model_used = "offline-rag"
        fallback_reason = fallback_reason or "Yerel/API LLM erişilemedi."
        llm_reply = _build_offline_supplement_review(profile, active_items, adherence_7d)

    with get_conn() as conn:
        finalize_ai_usage_slot(conn, usage_log_id, model_used)

    return {
        "review": llm_reply,
        "model_used": model_used,
        "fallback_reason": fallback_reason,
        "active_count": len(active_items),
        "adherence_7d": adherence_7d,
    }
