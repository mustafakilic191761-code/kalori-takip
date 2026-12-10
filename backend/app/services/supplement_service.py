"""Supplements & vitamins catalog search, per-user stack management, daily logs, meal-trigger engine & AI context."""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Any

from fastapi import HTTPException

from app.utils import matches_tr_query, normalize_tr, now_iso, today_iso

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")

TIMING_RULE_LABELS: dict[str, str] = {
    "yagli_ogunle": "Yağlı Öğünle",
    "herhangi_ogun": "Herhangi Öğün",
    "ac_karnina": "Aç Karnına",
    "antrenman_oncesi": "Antrenman Öncesi",
    "antrenman_sonrasi": "Antrenman Sonrası",
    "gece_yatmadan": "Yatmadan Önce",
}


def _parse_hhmm(raw: str | None, default_h: int = 13, default_m: int = 0) -> tuple[int, int]:
    m = _TIME_RE.match((raw or "").strip())
    if not m:
        return default_h, default_m
    h, mn = int(m.group(1)), int(m.group(2))
    if 0 <= h <= 23 and 0 <= mn <= 59:
        return h, mn
    return default_h, default_m


def _add_hours_hhmm(raw: str | None, hours: int = 2) -> str:
    h, m = _parse_hhmm(raw)
    total_min = ((h * 60 + m) + hours * 60) % (24 * 60)
    return f"{total_min // 60:02d}:{total_min % 60:02d}"


def _format_catalog_row(r: Any) -> dict[str, Any]:
    return {
        "id": int(r["id"]),
        "name": str(r["name"]),
        "brand": str(r["brand"] or ""),
        "category": str(r["category"] or "genel"),
        "serving_size": str(r["serving_size"] or ""),
        "key_ingredients": str(r["key_ingredients"] or ""),
        "timing_rule": str(r["timing_rule"] or "herhangi_ogun"),
        "default_time": str(r["default_time"] or "09:00"),
        "meal_trigger_tip": str(r["meal_trigger_tip"] or ""),
        "interaction_warning": str(r["interaction_warning"] or ""),
        "evidence_grade": str(r["evidence_grade"] or "B - Orta Kanıt"),
    }


def list_supplement_catalog(
    conn: Any,
    q: str = "",
    category: str = "",
    brand: str = "",
    limit: int = 60,
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM supplement_catalog ORDER BY brand ASC, name ASC"
    ).fetchall()

    all_brands = sorted({str(r["brand"]) for r in rows if str(r["brand"] or "").strip()})
    all_categories = sorted({str(r["category"]) for r in rows if str(r["category"] or "").strip()})

    cat_norm = normalize_tr(category)
    brand_norm = normalize_tr(brand)
    q_norm = normalize_tr(q)

    matched: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        if cat_norm and cat_norm != normalize_tr(r["category"]):
            continue
        if brand_norm and brand_norm not in normalize_tr(r["brand"]):
            continue
        if q_norm and not matches_tr_query(
            [r["name"], r["brand"], r["category"], r["key_ingredients"], r["meal_trigger_tip"]],
            q,
        ):
            continue
        score = 0
        if q_norm:
            nm = normalize_tr(r["name"])
            if nm.startswith(q_norm):
                score = -3
            elif q_norm in nm:
                score = -2
            else:
                score = -1
        matched.append((score, _format_catalog_row(r)))

    if q_norm:
        matched.sort(key=lambda x: (x[0], x[1]["brand"], x[1]["name"]))

    total = len(matched)
    lim = max(1, min(limit, 500))
    return {
        "items": [item for _, item in matched[:lim]],
        "total": total,
        "brands": all_brands,
        "categories": all_categories,
    }


def get_user_supplements_day(
    conn: Any, user_id: int, target_date: str | None = None
) -> dict[str, Any]:
    day = target_date or today_iso()
    rows = conn.execute(
        """
        SELECT us.*,
               sc.meal_trigger_tip,
               sc.interaction_warning,
               sc.evidence_grade,
               sc.key_ingredients
        FROM user_supplements us
        LEFT JOIN supplement_catalog sc ON sc.id = us.catalog_id
        WHERE us.user_id = ?
        ORDER BY us.is_active DESC, us.reminder_time ASC, us.id ASC
        """,
        (user_id,),
    ).fetchall()

    log_rows = conn.execute(
        """
        SELECT user_supplement_id, taken_at, meal_context
        FROM supplement_logs
        WHERE user_id = ? AND log_date = ?
        """,
        (user_id, day),
    ).fetchall()
    logs_by_sid = {int(lr["user_supplement_id"]): dict(lr) for lr in log_rows}

    items: list[dict[str, Any]] = []
    active_cnt = 0
    taken_active_cnt = 0
    for r in rows:
        sid = int(r["id"])
        is_active = bool(r["is_active"])
        log_info = logs_by_sid.get(sid)
        taken_today = log_info is not None
        if is_active:
            active_cnt += 1
            if taken_today:
                taken_active_cnt += 1
        items.append(
            {
                "id": sid,
                "catalog_id": int(r["catalog_id"]) if r["catalog_id"] is not None else None,
                "name": str(r["name"]),
                "brand": str(r["brand"] or ""),
                "category": str(r["category"] or "genel"),
                "dose": str(r["dose"] or ""),
                "timing_rule": str(r["timing_rule"] or "herhangi_ogun"),
                "timing_label": TIMING_RULE_LABELS.get(str(r["timing_rule"] or ""), "Herhangi Öğün"),
                "reminder_time": str(r["reminder_time"] or "09:00"),
                "notes": str(r["notes"] or ""),
                "is_active": is_active,
                "taken_today": taken_today,
                "taken_at": str(log_info["taken_at"]) if log_info else None,
                "meal_context": str(log_info["meal_context"]) if log_info else "",
                "meal_trigger_tip": str(r.get("meal_trigger_tip") or ""),
                "interaction_warning": str(r.get("interaction_warning") or ""),
                "evidence_grade": str(r.get("evidence_grade") or ""),
                "key_ingredients": str(r.get("key_ingredients") or ""),
                "created_at": str(r["created_at"] or ""),
            }
        )

    adherence_pct = round((taken_active_cnt / active_cnt) * 100.0, 1) if active_cnt > 0 else 0.0
    return {
        "date": day,
        "items": items,
        "summary": {
            "total_active": active_cnt,
            "taken_count": taken_active_cnt,
            "remaining_count": max(0, active_cnt - taken_active_cnt),
            "adherence_pct": adherence_pct,
        },
    }


def add_user_supplement(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    catalog_id = payload.get("catalog_id")
    cat_row = None
    if catalog_id is not None:
        cat_row = conn.execute(
            "SELECT * FROM supplement_catalog WHERE id = ?", (int(catalog_id),)
        ).fetchone()
        if cat_row is None:
            raise HTTPException(status_code=404, detail=f"Katalog takviyesi bulunamadı (id={catalog_id}).")

    name = (payload.get("name") or (cat_row["name"] if cat_row else "") or "").strip()[:200]
    if not name:
        raise HTTPException(status_code=422, detail="Takviye adı boş olamaz.")

    brand = (payload.get("brand") or (cat_row["brand"] if cat_row else "") or "").strip()[:80]
    category = (payload.get("category") or (cat_row["category"] if cat_row else "genel") or "genel").strip()[:60]
    dose = (payload.get("dose") or (cat_row["serving_size"] if cat_row else "") or "1 porsiyon").strip()[:80]
    timing_rule = payload.get("timing_rule") or (cat_row["timing_rule"] if cat_row else "herhangi_ogun")
    reminder_time = (payload.get("reminder_time") or (cat_row["default_time"] if cat_row else "09:00")).strip()[:10]
    notes = (payload.get("notes") or "").strip()[:400]
    now = now_iso()

    cur = conn.execute(
        """
        INSERT INTO user_supplements (
            user_id, catalog_id, name, brand, category, dose,
            timing_rule, reminder_time, notes, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            user_id,
            int(catalog_id) if catalog_id is not None else None,
            name,
            brand,
            category,
            dose,
            timing_rule,
            reminder_time,
            notes,
            now,
        ),
    )
    new_id = int(cur.lastrowid)
    day_data = get_user_supplements_day(conn, user_id)
    return next(it for it in day_data["items"] if it["id"] == new_id)


def update_user_supplement(
    conn: Any, user_id: int, item_id: int, patch: dict[str, Any]
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM user_supplements WHERE id = ? AND user_id = ?",
        (item_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Takviye kaydı bulunamadı (id={item_id}).")

    cur = dict(row)
    for k in ("name", "brand", "category", "dose", "timing_rule", "reminder_time", "notes"):
        if k in patch and patch[k] is not None:
            cur[k] = str(patch[k]).strip()
    if "is_active" in patch and patch["is_active"] is not None:
        cur["is_active"] = 1 if patch["is_active"] else 0

    conn.execute(
        """
        UPDATE user_supplements
        SET name = ?, brand = ?, category = ?, dose = ?,
            timing_rule = ?, reminder_time = ?, notes = ?, is_active = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            cur["name"],
            cur["brand"],
            cur["category"],
            cur["dose"],
            cur["timing_rule"],
            cur["reminder_time"],
            cur["notes"],
            int(cur["is_active"]),
            item_id,
            user_id,
        ),
    )
    day_data = get_user_supplements_day(conn, user_id)
    return next(it for it in day_data["items"] if it["id"] == item_id)


def delete_user_supplement(conn: Any, user_id: int, item_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id FROM user_supplements WHERE id = ? AND user_id = ?",
        (item_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Takviye kaydı bulunamadı (id={item_id}).")
    conn.execute(
        "DELETE FROM supplement_logs WHERE user_id = ? AND user_supplement_id = ?",
        (user_id, item_id),
    )
    conn.execute("DELETE FROM user_supplements WHERE id = ? AND user_id = ?", (item_id, user_id))
    return {"status": "deleted", "id": item_id}


def log_supplement_taken(
    conn: Any,
    user_id: int,
    user_supplement_id: int,
    log_date: str | None = None,
    meal_context: str = "",
) -> dict[str, Any]:
    owner = conn.execute(
        "SELECT id, name FROM user_supplements WHERE id = ? AND user_id = ?",
        (user_supplement_id, user_id),
    ).fetchone()
    if owner is None:
        raise HTTPException(status_code=404, detail=f"Takviye kaydı bulunamadı (id={user_supplement_id}).")

    day = log_date or today_iso()
    now = now_iso()
    existing = conn.execute(
        """
        SELECT * FROM supplement_logs
        WHERE user_id = ? AND user_supplement_id = ? AND log_date = ?
        LIMIT 1
        """,
        (user_id, user_supplement_id, day),
    ).fetchone()
    if existing is not None:
        if meal_context:
            conn.execute(
                "UPDATE supplement_logs SET meal_context = ? WHERE id = ?",
                (meal_context[:120], int(existing["id"])),
            )
        return {
            "ok": True,
            "id": int(existing["id"]),
            "user_supplement_id": user_supplement_id,
            "date": day,
            "taken_at": str(existing["taken_at"]),
            "meal_context": meal_context or str(existing["meal_context"] or ""),
        }

    cur = conn.execute(
        """
        INSERT INTO supplement_logs (user_id, user_supplement_id, log_date, taken_at, meal_context, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, user_supplement_id, day, now, (meal_context or "")[:120], now),
    )
    return {
        "ok": True,
        "id": int(cur.lastrowid),
        "user_supplement_id": user_supplement_id,
        "date": day,
        "taken_at": now,
        "meal_context": (meal_context or "")[:120],
    }


def unlog_supplement_taken(
    conn: Any, user_id: int, user_supplement_id: int, log_date: str | None = None
) -> dict[str, Any]:
    owner = conn.execute(
        "SELECT id FROM user_supplements WHERE id = ? AND user_id = ?",
        (user_supplement_id, user_id),
    ).fetchone()
    if owner is None:
        raise HTTPException(status_code=404, detail=f"Takviye kaydı bulunamadı (id={user_supplement_id}).")
    day = log_date or today_iso()
    conn.execute(
        "DELETE FROM supplement_logs WHERE user_id = ? AND user_supplement_id = ? AND log_date = ?",
        (user_id, user_supplement_id, day),
    )
    return {"ok": True, "user_supplement_id": user_supplement_id, "date": day}


def evaluate_meal_trigger(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    day = payload.get("date") or today_iso()
    meal_time = str(payload.get("meal_time") or "13:00").strip()
    meal_type = str(payload.get("meal_type") or "ogle").strip()
    meal_fat_g = float(payload.get("meal_fat_g") or 0.0)
    meal_carbs_g = float(payload.get("meal_carbs_g") or 0.0)
    has_caffeine_or_dairy = bool(payload.get("has_caffeine_or_dairy", False))

    hour, _ = _parse_hhmm(meal_time)
    delayed_2h = _add_hours_hhmm(meal_time, hours=2)

    day_data = get_user_supplements_day(conn, user_id, day)
    untaken_active = [it for it in day_data["items"] if it["is_active"] and not it["taken_today"]]

    reminders: list[dict[str, Any]] = []
    take_now_cnt = 0
    delayed_cnt = 0

    for item in untaken_active:
        rule = item["timing_rule"]
        tip = item["meal_trigger_tip"]
        warn = item["interaction_warning"]

        if rule == "yagli_ogunle":
            if meal_fat_g >= 5.0:
                action = "take_now"
                suggested_time = meal_time
                reason = (
                    f"Bu öğünde {meal_fat_g:.0f}g yağ var — yağda çözünen {item['name']} için "
                    f"emilim şu an ideal! Hemen öğünle birlikte alabilirsin."
                )
                take_now_cnt += 1
            else:
                action = "take_with_fatty_meal"
                suggested_time = item["reminder_time"] or "19:00"
                reason = (
                    f"Bu öğünde yağ düşük ({meal_fat_g:.1f}g < 5g). {item['name']} yağda çözünen bir takviye "
                    f"olduğu için en az 5-10g sağlıklı yağ (zeytinyağı/yumurta/kuruyemiş) içeren bir sonraki öğünle al."
                )
        elif rule == "herhangi_ogun":
            action = "take_now"
            suggested_time = meal_time
            carb_bonus = (
                " Öğündeki karbonhidrat insülin tepkisiyle hücre içi taşınımı da destekler."
                if meal_carbs_g >= 30 and item["category"] == "kreatin"
                else ""
            )
            reason = f"Bu öğünle birlikte bol suyla alabilirsin.{carb_bonus}"
            take_now_cnt += 1
        elif rule == "ac_karnina":
            action = "delay"
            suggested_time = delayed_2h
            caff_note = (
                " Dikkat: Öğünde kahve/çay veya süt ürünü varsa demir/mineral emilimini ciddi düşürür; mutlaka en az 2 saat bekle!"
                if has_caffeine_or_dairy
                else ""
            )
            reason = (
                f"Şu an öğün yediğin için {item['name']} takviyesini aç karnına emilim için "
                f"{delayed_2h} civarına (+2 saat sonrasına) ertele.{caff_note}"
            )
            delayed_cnt += 1
        elif rule == "gece_yatmadan":
            action = "tonight"
            suggested_time = item["reminder_time"] or "22:30"
            if hour >= 20:
                reason = f"Akşam saatindesin — uyku ve toparlanma için yatmadan 30-60 dk önce ({suggested_time}) alabilirsin."
            else:
                reason = f"Bu takviye gece toparlanması içindir; akşam yatmadan önce ({suggested_time}) al."
        elif rule == "antrenman_oncesi":
            action = "around_workout"
            suggested_time = item["reminder_time"] or "17:00"
            reason = f"Antrenmandan 20-30 dakika önce alman performans açısından en verimlisi ({suggested_time})."
        else:  # antrenman_sonrasi
            action = "around_workout"
            suggested_time = item["reminder_time"] or "19:00"
            reason = f"Antrenman sonrası öğününle veya hemen sonrasında ({suggested_time}) alabilirsin."

        reminders.append(
            {
                "user_supplement_id": item["id"],
                "name": item["name"],
                "brand": item["brand"],
                "category": item["category"],
                "dose": item["dose"],
                "timing_rule": rule,
                "timing_label": item["timing_label"],
                "action": action,
                "suggested_time": suggested_time,
                "reason": reason,
                "meal_trigger_tip": tip,
                "interaction_warning": warn,
            }
        )

    # Sort take_now first, then delay, then take_with_fatty_meal, then tonight/around_workout
    order = {"take_now": 0, "delay": 1, "take_with_fatty_meal": 2, "around_workout": 3, "tonight": 4}
    reminders.sort(key=lambda x: (order.get(x["action"], 9), x["name"]))

    if not reminders:
        summary = "Bugünkü tüm aktif takviyelerini zaten almışsın veya listen boş — harika disiplin!"
    elif take_now_cnt > 0:
        summary = f"Bu öğünle birlikte şimdi alabileceğin {take_now_cnt} takviye var."
    elif delayed_cnt > 0:
        summary = f"Öğün sonrası emilim için {delayed_cnt} takviyeyi {delayed_2h} saatine erteledik."
    else:
        summary = f"Bugün kalan {len(reminders)} takviyen için en uygun zamanları listeledik."

    return {
        "date": day,
        "meal_time": meal_time,
        "meal_type": meal_type,
        "reminders": reminders,
        "take_now_count": take_now_cnt,
        "delayed_count": delayed_cnt,
        "summary": summary,
    }


def get_7d_supplement_adherence(conn: Any, user_id: int, end_date: str | None = None) -> dict[str, Any]:
    end_d = date.fromisoformat(end_date) if end_date else date.today()
    start_d = end_d - timedelta(days=6)
    active_cnt = int(
        conn.execute(
            "SELECT COUNT(*) FROM user_supplements WHERE user_id = ? AND is_active = 1",
            (user_id,),
        ).fetchone()[0]
    )
    logs_cnt = int(
        conn.execute(
            """
            SELECT COUNT(*) FROM supplement_logs
            WHERE user_id = ? AND log_date >= ? AND log_date <= ?
            """,
            (user_id, start_d.isoformat(), end_d.isoformat()),
        ).fetchone()[0]
    )
    possible = active_cnt * 7
    pct = round(min(100.0, (logs_cnt / possible) * 100.0), 1) if possible > 0 else 0.0
    return {
        "days": 7,
        "active_supplements": active_cnt,
        "logs_7d": logs_cnt,
        "adherence_7d_pct": pct,
    }


def get_ai_supplements_context_line(conn: Any, user_id: int, target_date: str) -> str:
    """Concise Turkish summary of user's active & untaken supplements for AI Coach live context."""
    day_data = get_user_supplements_day(conn, user_id, target_date)
    active = [it for it in day_data["items"] if it["is_active"]]
    if not active:
        return ""
    taken = [f"{it['name']} ({it['dose']})" for it in active if it["taken_today"]]
    untaken = [
        f"{it['name']} ({it['dose']}, kural: {it['timing_label']}, saat: {it['reminder_time']})"
        for it in active
        if not it["taken_today"]
    ]
    parts = [f"AKTİF TAKVİYELER ({len(taken)}/{len(active)} bugün alındı):"]
    if taken:
        parts.append("Alınanlar: " + ", ".join(taken[:6]) + ".")
    if untaken:
        parts.append("Bugün henüz alınmayanlar: " + "; ".join(untaken[:8]) + ".")
    return " ".join(parts)
