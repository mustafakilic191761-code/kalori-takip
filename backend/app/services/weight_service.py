"""Per-user weight tracking, 7-day rolling average, O(1)-query water retention & 10-14d plateau detector."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.services.nutrition_service import get_profile_dict
from app.utils import now_iso, r1, r2


def log_weight(
    conn: Any, user_id: int, log_date: str, weight_kg: float, notes: str = ""
) -> dict[str, Any]:
    now = now_iso()
    conn.execute(
        """
        INSERT INTO weight_logs (user_id, date, weight_kg, notes, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, date) DO UPDATE SET
            weight_kg = excluded.weight_kg,
            notes = excluded.notes
        """,
        (user_id, log_date, round(float(weight_kg), 2), notes or "", now),
    )

    latest = conn.execute(
        "SELECT date, weight_kg FROM weight_logs WHERE user_id = ? ORDER BY date DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if latest and latest["date"] == log_date:
        conn.execute(
            "UPDATE profiles SET current_weight_kg = ?, updated_at = ? WHERE user_id = ?",
            (round(float(weight_kg), 2), now, user_id),
        )

    row = conn.execute(
        "SELECT * FROM weight_logs WHERE user_id = ? AND date = ?",
        (user_id, log_date),
    ).fetchone()
    return dict(row)


def sync_profile_weight_from_logs(conn: Any, user_id: int) -> None:
    """Re-sync profiles.current_weight_kg to this user's latest remaining weight_logs row."""
    latest = conn.execute(
        "SELECT weight_kg FROM weight_logs WHERE user_id = ? ORDER BY date DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if latest is not None:
        conn.execute(
            "UPDATE profiles SET current_weight_kg = ?, updated_at = ? WHERE user_id = ?",
            (round(float(latest["weight_kg"]), 2), now_iso(), user_id),
        )


def _bulk_load_triggers_maps(
    conn: Any, user_id: int
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, float]]]:
    """Load daily_metrics and per-day eaten carbs/sodium for user_id in 2 bulk SQL queries."""
    metrics_map: dict[str, dict[str, Any]] = {}
    for m in conn.execute(
        "SELECT date, salt_level, sleep_hours, stress_level FROM daily_metrics WHERE user_id = ?",
        (user_id,),
    ).fetchall():
        metrics_map[m["date"]] = {
            "salt_level": m["salt_level"] or "normal",
            "sleep_hours": m["sleep_hours"],
            "stress_level": m["stress_level"],
        }

    nutrition_map: dict[str, dict[str, float]] = {}
    for n in conn.execute(
        """
        SELECT date, COALESCE(SUM(carbs_g), 0) AS carbs, COALESCE(SUM(sodium_mg), 0) AS sodium
        FROM nutrition_entries
        WHERE user_id = ? AND status = 'eaten'
        GROUP BY date
        """,
        (user_id,),
    ).fetchall():
        nutrition_map[n["date"]] = {
            "carbs": float(n["carbs"] or 0.0),
            "sodium": float(n["sodium"] or 0.0),
        }

    return metrics_map, nutrition_map


def _triggers_for_date(
    target_date: str,
    target_carbs: float,
    metrics_map: dict[str, dict[str, Any]],
    nutrition_map: dict[str, dict[str, float]],
) -> list[str]:
    dt = date.fromisoformat(target_date)
    prev = (dt - timedelta(days=1)).isoformat()
    triggers: list[str] = []

    for d_key in (prev, target_date):
        m = metrics_map.get(d_key)
        if not m:
            continue
        if m["salt_level"] == "high":
            triggers.append("yüksek tuz/sodyum")
        if m["sleep_hours"] is not None and float(m["sleep_hours"]) < 6.0:
            triggers.append(f"kısa uyku ({r1(m['sleep_hours'])} saat)")
        if m["stress_level"] is not None and int(m["stress_level"]) >= 4:
            triggers.append("yüksek stres/kortizol")

    n = nutrition_map.get(prev)
    if n:
        if n["carbs"] > max(target_carbs * 1.2, target_carbs + 50):
            triggers.append(f"dün yüksek karbonhidrat ({round(n['carbs'])}g → glikojen suyu)")
        if n["sodium"] >= 3200:
            triggers.append(f"dün yüksek sodyum ({round(n['sodium'])} mg)")

    return list(dict.fromkeys(triggers))


def get_weight_analytics(
    conn: Any,
    user_id: int,
    days: int = 60,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    profile = get_profile_dict(conn, user_id)
    target_carbs = float(profile["target_carbs_g"] or 200)
    target_weight = float(profile["target_weight_kg"] or 74.0)

    if as_of_date is not None:
        all_rows = conn.execute(
            "SELECT * FROM weight_logs WHERE user_id = ? AND date <= ? ORDER BY date ASC",
            (user_id, as_of_date),
        ).fetchall()
    else:
        all_rows = conn.execute(
            "SELECT * FROM weight_logs WHERE user_id = ? ORDER BY date ASC",
            (user_id,),
        ).fetchall()

    if not all_rows:
        return {
            "logs": [],
            "latest_weight": profile["current_weight_kg"],
            "rolling_7d_avg": None,
            "change_7d_kg": None,
            "change_14d_kg": None,
            "weekly_rate_kg": None,
            "plateau_detected": False,
            "plateau_days": 0,
            "plateau_reason": "",
            "plateau_suggestions": [],
            "water_retention_analysis": (
                "Henüz tartı kaydı yok. Her sabah aç karnına tuvalet sonrası tartılıp kaydedersen "
                "7 günlük hareketli ortalama ve su tutumu analizini otomatik hesaplayacağım."
            ),
        }

    metrics_map, nutrition_map = _bulk_load_triggers_maps(conn, user_id)

    enriched: list[dict[str, Any]] = []
    parsed_dates = [date.fromisoformat(r["date"]) for r in all_rows]
    weights = [float(r["weight_kg"]) for r in all_rows]

    latest_triggers: list[str] = []

    for i, r in enumerate(all_rows):
        cur_dt = parsed_dates[i]
        win_start = cur_dt - timedelta(days=6)
        win_vals = [weights[j] for j in range(i + 1) if parsed_dates[j] >= win_start]
        avg_7 = sum(win_vals) / len(win_vals)

        prev_delta = weights[i] - weights[i - 1] if i > 0 else 0.0
        avg_delta = weights[i] - avg_7
        triggers = _triggers_for_date(r["date"], target_carbs, metrics_map, nutrition_map)
        if i == len(all_rows) - 1:
            latest_triggers = triggers

        water_flag = bool(
            prev_delta >= 0.5
            or avg_delta >= 0.6
            or (prev_delta >= 0.3 and len(triggers) > 0)
        )

        enriched.append(
            {
                "id": r["id"],
                "date": r["date"],
                "weight_kg": r2(weights[i]),
                "rolling_7d_avg": r2(avg_7),
                "water_flag": water_flag,
                "notes": r["notes"] or "",
            }
        )

    latest_dt = parsed_dates[-1]
    ref_end_dt = date.fromisoformat(as_of_date) if as_of_date else min(date.today(), latest_dt)
    display_cutoff = (ref_end_dt - timedelta(days=max(days, 1))).isoformat()
    visible_logs = [item for item in enriched if item["date"] >= display_cutoff]
    if not visible_logs:
        visible_logs = enriched[-days:]

    latest_entry = enriched[-1]
    latest_weight = latest_entry["weight_kg"]
    latest_avg = latest_entry["rolling_7d_avg"]

    def _closest_avg_days_ago(target_days: int, min_days: int, max_days: int) -> tuple[float | None, int | None]:
        best_idx = None
        best_err = 999
        for idx in range(len(enriched) - 1):
            diff = (latest_dt - parsed_dates[idx]).days
            if min_days <= diff <= max_days:
                err = abs(diff - target_days)
                if err < best_err:
                    best_err = err
                    best_idx = idx
        if best_idx is None:
            return None, None
        return enriched[best_idx]["rolling_7d_avg"], (latest_dt - parsed_dates[best_idx]).days

    avg_7d_ago, span_7 = _closest_avg_days_ago(7, 5, 10)
    avg_14d_ago, span_14 = _closest_avg_days_ago(14, 10, 18)

    change_7d_kg = r2(latest_avg - avg_7d_ago) if avg_7d_ago is not None else None
    change_14d_kg = r2(latest_avg - avg_14d_ago) if avg_14d_ago is not None else None

    weekly_rate_kg: float | None = None
    if change_14d_kg is not None and span_14:
        weekly_rate_kg = r2((change_14d_kg / span_14) * 7.0)
    elif change_7d_kg is not None and span_7:
        weekly_rate_kg = r2((change_7d_kg / span_7) * 7.0)
    elif len(enriched) >= 2:
        total_days = (parsed_dates[-1] - parsed_dates[0]).days
        if total_days >= 3:
            weekly_rate_kg = r2(((latest_avg - enriched[0]["rolling_7d_avg"]) / total_days) * 7.0)

    plateau_detected = False
    plateau_days = 0
    plateau_reason = ""
    plateau_suggestions: list[str] = []

    is_cutting_goal = float(profile["weekly_loss_target_kg"] or 0) > 0 and latest_weight > target_weight + 0.5
    if is_cutting_goal and len(enriched) >= 5:
        anchor_idx = None
        for idx in range(len(enriched) - 1, -1, -1):
            diff = (latest_dt - parsed_dates[idx]).days
            if 10 <= diff <= 16:
                anchor_idx = idx
                break
        if anchor_idx is not None:
            span_days = (latest_dt - parsed_dates[anchor_idx]).days
            window_count = len(enriched) - anchor_idx
            avg_change = latest_avg - enriched[anchor_idx]["rolling_7d_avg"]
            if window_count >= 5 and avg_change >= -0.15:
                plateau_detected = True
                plateau_days = span_days
                if latest_triggers:
                    plateau_reason = (
                        f"Son {span_days} günde 7 günlük hareketli ortalaman {avg_change:+.2f} kg ile yatay seyretti. "
                        f"Ancak son günlerde tespit edilen {', '.join(latest_triggers)} faktörleri gerçek yağ kaybını su tutumuyla maskeliyor olabilir."
                    )
                else:
                    plateau_reason = (
                        f"Son {span_days} günde 7 günlük hareketli ortalaman {avg_change:+.2f} kg değişti "
                        f"(hedef haftalık -{profile['weekly_loss_target_kg']} kg). Bu durum gizli kalori/porsiyon kayması, "
                        f"günlük adım (NEAT) düşüşü veya metabolik adaptasyon kaynaklı gerçek bir plato olabilir."
                    )
                plateau_suggestions = [
                    "3 gün boyunca zeytinyağı, sos, kuruyemiş ve atıştırmalıkları hassas çiğ gramajla tartarak gizli kalori kontrolü yap.",
                    f"Günlük adım hedefini +1.500 ile +2.000 adım artır (şu an hedef: {profile['daily_step_goal']:,} adım).",
                    "Bel çevreni mezura ile ölç ve son 1 haftadaki uyku/tuz düzenini gözden geçir (kortizol ödemi yağ yakımını gizleyebilir).",
                    "Ölçümler ve adımlar 4-5 gün daha kusursuz olduğu halde ortalama düşmezse günlük hedeften 100–150 kcal (karb/yağ) revize et veya 8+ haftadır kesimdeysen 2 günlük bakım kalorili temiz refeed düşün.",
                ]

    prev_delta_latest = r2(weights[-1] - weights[-2]) if len(weights) >= 2 else 0.0
    if latest_entry["water_flag"]:
        reason_str = (
            f"Olası tetikleyiciler: {', '.join(latest_triggers)}."
            if latest_triggers
            else "Büyük ihtimalle kas glikojeni, sodyum, bağırsak içeriği veya antrenman sonrası kas içi sıvı artışı kaynaklı."
        )
        water_analysis = (
            f"Son tartında {prev_delta_latest:+.2f} kg ani sıçrama görünüyor (7 günlük ortalama: {latest_avg} kg). "
            f"Bu bir gecede yağlanma değil, geçici SU TUTUMU işaretidir. {reason_str} "
            f"Panik yapıp kaloriyi kısma; normal planına sadık kalıp suyunu ({profile['target_water_ml']} ml) tamamla, 2–3 günde iner."
        )
    elif latest_triggers:
        water_analysis = (
            f"Son 24-48 saatte {', '.join(latest_triggers)} kaydı görünüyor; yarın sabah tartıda +0.4/+0.8 kg geçici "
            f"su tutumu görürsen şaşırma, 7 günlük ortalamana ({latest_avg} kg) güvenmeye devam et."
        )
    else:
        if weekly_rate_kg is not None and weekly_rate_kg < -0.15:
            water_analysis = (
                f"Tartı trendin stabil ve temiz ilerliyor (7 günlük ortalama: {latest_avg} kg, "
                f"haftalık hız: {weekly_rate_kg:+.2f} kg/hafta). Belirgin bir ödem/su tutumu alarmı yok."
            )
        else:
            water_analysis = (
                f"Güncel 7 günlük hareketli ortalaman {latest_avg} kg. Günlük ±0.3–0.6 kg dalgalanmalar normal su ve "
                f"glikojen hareketidir; kararlarını daima 7 günlük trende göre ver."
            )

    return {
        "logs": visible_logs,
        "latest_weight": latest_weight,
        "rolling_7d_avg": latest_avg,
        "change_7d_kg": change_7d_kg,
        "change_14d_kg": change_14d_kg,
        "weekly_rate_kg": weekly_rate_kg,
        "plateau_detected": plateau_detected,
        "plateau_days": plateau_days,
        "plateau_reason": plateau_reason,
        "plateau_suggestions": plateau_suggestions,
        "water_retention_analysis": water_analysis,
    }
