"""Persistent-memory AI Fitness Coach with pluggable Ollama/OpenAI-compat/Gemini + RAG + LoRA export."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import date, timedelta
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import get_lora_export_path
from app.services.nutrition_service import get_day_summary, get_profile_dict
from app.services.rag import find_relevant_coach_refs, search_knowledge
from app.services.web_search import search_live_sources
from app.services.weight_service import get_weight_analytics
from app.services.workout_service import get_workout_detail, list_workouts
from app.utils import normalize_tr, now_iso, today_iso

TONE_INSTRUCTIONS: dict[str, str] = {
    "samimi": (
        "ÜSLUP: Samimi, sıcak, yargılamayan ama spor fizyolojisini çok derin bilen bir koç ve abi gibi konuş. "
        "Doğal Türkçe kullan; yerine göre 'abiciğim' veya 'dostum' gibi samimi hitaplar kullanabilirsin ama "
        "asla yapmacık olma. Kullanıcı kaçamak yaptıysa asla suçlama: önce psikolojik rahatlama ver, sonra "
        "somut gramaj/kalori planıyla çözüm sun. Dünkü verilerinde dikkat çeken bir şey varsa doğalca hatırlat."
    ),
    "dengeli": (
        "ÜSLUP: Dengeli, net, motive edici ve profesyonel bir kişisel antrenör gibi konuş. "
        "Verileri somut rakamlarla özetle, pratik aksiyon adımları ver ve bilimsel gerekçeleri sade Türkçe ile açıkla."
    ),
    "akademik": (
        "ÜSLUP: Kanıta dayalı spor bilimleri ve insan fizyolojisi uzmanı gibi konuş. "
        "Mekanizmaları (glikojen, lipoliz, aldosteron, kortizol, MPS, NEAT, RPE) ve literatür konsensüsünü net referanslarla açıkla, "
        "ardından kullanıcının kendi sayısal verilerine uyarla."
    ),
}


def get_ai_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
    if row is None:
        return {
            "provider": "ollama",
            "ollama_url": "http://127.0.0.1:11434",
            "ollama_model": "qwen2.5:7b",
            "api_base_url": "",
            "api_key": "",
            "api_model": "",
            "tone": "samimi",
            "temperature": 0.65,
            "enable_auto_web_search": False,
            "coach_persona_notes": "",
        }
    d = dict(row)
    d["enable_auto_web_search"] = bool(d["enable_auto_web_search"])
    return d


def update_ai_settings(conn: sqlite3.Connection, patch: dict[str, Any]) -> dict[str, Any]:
    cur = get_ai_settings(conn)
    for k in (
        "provider",
        "ollama_url",
        "ollama_model",
        "api_base_url",
        "api_key",
        "api_model",
        "tone",
        "temperature",
        "enable_auto_web_search",
        "coach_persona_notes",
    ):
        if k in patch and patch[k] is not None:
            cur[k] = patch[k]

    conn.execute(
        """
        UPDATE ai_settings
        SET provider = ?, ollama_url = ?, ollama_model = ?,
            api_base_url = ?, api_key = ?, api_model = ?,
            tone = ?, temperature = ?, enable_auto_web_search = ?,
            coach_persona_notes = ?, updated_at = ?
        WHERE id = 1
        """,
        (
            cur["provider"],
            (cur["ollama_url"] or "http://127.0.0.1:11434").rstrip("/"),
            cur["ollama_model"] or "qwen2.5:7b",
            (cur["api_base_url"] or "").rstrip("/"),
            cur["api_key"] or "",
            cur["api_model"] or "",
            cur["tone"] or "samimi",
            float(cur["temperature"]),
            1 if cur["enable_auto_web_search"] else 0,
            cur["coach_persona_notes"] or "",
            now_iso(),
        ),
    )
    return get_ai_settings(conn)


def check_ollama_status(ollama_url: str, timeout: float = 1.5) -> tuple[bool, list[str]]:
    base = (ollama_url or "http://127.0.0.1:11434").rstrip("/")
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(f"{base}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return True, models
    except Exception:
        return False, []


def test_ai_connection(
    conn: sqlite3.Connection, override: dict[str, Any] | None = None
) -> dict[str, Any]:
    settings = get_ai_settings(conn)
    if override:
        for k, v in override.items():
            if v is not None:
                settings[k] = v

    provider = settings["provider"]
    t0 = time.perf_counter()

    if provider == "ollama":
        url = (settings["ollama_url"] or "http://127.0.0.1:11434").rstrip("/")
        model = settings["ollama_model"] or "qwen2.5:7b"
        connected, models = check_ollama_status(url, timeout=3.0)
        ms = round((time.perf_counter() - t0) * 1000)
        if not connected:
            return {
                "ok": False,
                "provider": "ollama",
                "model": model,
                "latency_ms": ms,
                "message": f"Ollama sunucusuna ({url}) ulaşılamadı. Ollama'nın çalıştığından emin olun.",
                "available_models": [],
            }
        has_model = any(m == model or m.startswith(model.split(":")[0]) for m in models)
        msg = (
            f"Ollama bağlantısı başarılı! Seçili model ({model}) hazır."
            if has_model
            else f"Ollama bağlı ancak '{model}' yüklü modeller arasında görünmüyor (Mevcut: {', '.join(models) or 'yok'})."
        )
        return {
            "ok": has_model or len(models) > 0,
            "provider": "ollama",
            "model": model,
            "latency_ms": ms,
            "message": msg,
            "available_models": models,
        }

    if provider == "openai_compat":
        base = (settings["api_base_url"] or "https://api.openai.com/v1").rstrip("/")
        key = settings["api_key"] or ""
        model = settings["api_model"] or "gpt-4o-mini"
        if not key:
            return {
                "ok": False,
                "provider": "openai_compat",
                "model": model,
                "latency_ms": 0,
                "message": "API anahtarı (api_key) boş.",
                "available_models": [],
            }
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.get(
                    f"{base}/models",
                    headers={"Authorization": f"Bearer {key}"},
                )
                ms = round((time.perf_counter() - t0) * 1000)
                if r.status_code < 400:
                    models = [m.get("id", "") for m in r.json().get("data", [])[:25] if m.get("id")]
                    return {
                        "ok": True,
                        "provider": "openai_compat",
                        "model": model,
                        "latency_ms": ms,
                        "message": "OpenAI-uyumlu API bağlantısı başarılı!",
                        "available_models": models,
                    }
                return {
                    "ok": False,
                    "provider": "openai_compat",
                    "model": model,
                    "latency_ms": ms,
                    "message": f"API hata kodu döndü: HTTP {r.status_code}",
                    "available_models": [],
                }
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000)
            return {
                "ok": False,
                "provider": "openai_compat",
                "model": model,
                "latency_ms": ms,
                "message": f"Bağlantı hatası: {exc}",
                "available_models": [],
            }

    if provider == "gemini":
        key = settings["api_key"] or ""
        model = settings["api_model"] or "gemini-2.0-flash"
        if not key:
            return {
                "ok": False,
                "provider": "gemini",
                "model": model,
                "latency_ms": 0,
                "message": "Gemini API anahtarı (api_key) boş.",
                "available_models": [],
            }
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.get(
                    f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"
                )
                ms = round((time.perf_counter() - t0) * 1000)
                if r.status_code < 400:
                    models = [
                        m.get("name", "").replace("models/", "")
                        for m in r.json().get("models", [])[:25]
                        if m.get("name")
                    ]
                    return {
                        "ok": True,
                        "provider": "gemini",
                        "model": model,
                        "latency_ms": ms,
                        "message": "Google Gemini API bağlantısı başarılı!",
                        "available_models": models,
                    }
                return {
                    "ok": False,
                    "provider": "gemini",
                    "model": model,
                    "latency_ms": ms,
                    "message": f"Gemini API hata döndü: HTTP {r.status_code}",
                    "available_models": [],
                }
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000)
            return {
                "ok": False,
                "provider": "gemini",
                "model": model,
                "latency_ms": ms,
                "message": f"Gemini bağlantı hatası: {exc}",
                "available_models": [],
            }

    return {
        "ok": False,
        "provider": provider,
        "model": "",
        "latency_ms": 0,
        "message": f"Bilinmeyen sağlayıcı: {provider}",
        "available_models": [],
    }


def build_live_user_context(
    conn: sqlite3.Connection, workout_id: int | None = None
) -> dict[str, Any]:
    """Assemble live snapshot of profile, today, yesterday, weight trend, workouts & memory."""
    today = today_iso()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    profile = get_profile_dict(conn)
    day_today = get_day_summary(conn, today)
    day_yesterday = get_day_summary(conn, yesterday)
    weight = get_weight_analytics(conn, days=21)
    recent_workouts = list_workouts(conn, days=14)[:3]
    focused_workout = None
    if workout_id is not None:
        try:
            focused_workout = get_workout_detail(conn, workout_id)
        except HTTPException:
            focused_workout = None

    memories = [
        dict(r)
        for r in conn.execute("SELECT * FROM ai_memory ORDER BY id DESC LIMIT 25").fetchall()
    ]

    # Build concise textual context block for system prompt
    lines: list[str] = []
    lines.append(
        f"KULLANICI PROFİLİ: {profile['name']} | {profile['age']} yaş, {profile['gender']}, "
        f"{profile['height_cm']} cm, güncel {profile['current_weight_kg']} kg → hedef {profile['target_weight_kg']} kg "
        f"(haftalık hedef: -{profile['weekly_loss_target_kg']} kg, haftada {profile['training_days_per_week']} gün antrenman, "
        f"adım hedefi: {profile['daily_step_goal']})."
    )
    lines.append(
        f"GÜNLÜK HEDEFLER: BMR={profile['bmr']} kcal, TDEE={profile['tdee']} kcal | "
        f"Hedef={profile['target_calories']} kcal (Protein {profile['target_protein_g']}g, "
        f"Karb {profile['target_carbs_g']}g, Yağ {profile['target_fat_g']}g, Lif {profile['target_fiber_g']}g, "
        f"Su {profile['target_water_ml']} ml). Takviyeler: {profile['supplements'] or 'belirtilmedi'}."
    )

    e_tot = day_today["totals_eaten"]
    p_tot = day_today["totals_planned"]
    rem = day_today["remaining"]
    m_today = day_today["metrics"]
    eaten_names = [f"{e['food_name']} ({e['grams']:g}g)" for e in day_today["entries"] if e["status"] == "eaten"]
    planned_names = [f"{e['food_name']} ({e['grams']:g}g)" for e in day_today["entries"] if e["status"] == "planned"]
    lines.append(
        f"BUGÜN ({today}): Yenilen={e_tot['calories']} kcal (P:{e_tot['protein_g']}g K:{e_tot['carbs_g']}g Y:{e_tot['fat_g']}g Sodyum:{e_tot['sodium_mg']}mg) | "
        f"Planlı={p_tot['calories']} kcal | Kalan(yenilene göre)={rem['calories']} kcal (P:{rem['protein_g']}g) | "
        f"Su:{m_today['water_ml']}ml, Adım:{m_today['steps']}, Uyku:{m_today['sleep_hours'] or '-'}s, Tuz:{m_today['salt_level']}."
    )
    if eaten_names:
        lines.append("  Bugün yenilenler: " + ", ".join(eaten_names[:10]))
    if planned_names:
        lines.append("  Bugün henüz yenmemiş planlılar: " + ", ".join(planned_names[:10]))

    y_tot = day_yesterday["totals_eaten"]
    y_eaten = [f"{e['food_name']} ({e['grams']:g}g, {round(e['calories'])} kcal)" for e in day_yesterday["entries"] if e["status"] == "eaten"]
    if y_tot["calories"] > 0:
        y_diff = round(y_tot["calories"] - profile["target_calories"])
        lines.append(
            f"DÜN ({yesterday}): Toplam {y_tot['calories']} kcal (hedefe göre {y_diff:+d} kcal, "
            f"P:{y_tot['protein_g']}g, K:{y_tot['carbs_g']}g, Y:{y_tot['fat_g']}g, Sodyum:{y_tot['sodium_mg']}mg). "
            f"Yenilenler: {', '.join(y_eaten[:8])}."
        )

    if weight["rolling_7d_avg"] is not None:
        lines.append(
            f"TARTI TRENDİ: Son={weight['latest_weight']} kg, 7g Ort={weight['rolling_7d_avg']} kg, "
            f"7g Değişim={weight['change_7d_kg']} kg, 14g Değişim={weight['change_14d_kg']} kg, "
            f"Haftalık Hız={weight['weekly_rate_kg']} kg/hafta, Plato={weight['plateau_detected']}."
        )

    if recent_workouts:
        w_str = "; ".join(
            f"{w['date']} {w['title']} ({w['working_sets']} set, hacim {w['total_volume']} kg, enerji {w['energy_score'] or '-'}/5)"
            for w in recent_workouts
        )
        lines.append(f"SON ANTRENMANLAR: {w_str}.")

    if focused_workout:
        pw = focused_workout["pre_workout_nutrition"]
        comp_str = "; ".join(
            f"{c['exercise_name']}: maks {c['top_weight_kg']}kg (1RM {c['best_est_1rm']}kg)"
            + (f", 1h fark {c['vs_1w_ago']['weight_diff_kg']:+g}kg" if c["vs_1w_ago"] else "")
            + (f", 2h fark {c['vs_2w_ago']['weight_diff_kg']:+g}kg" if c["vs_2w_ago"] else "")
            for c in focused_workout["comparisons"][:6]
        )
        lines.append(
            f"ODAK ANTRENMAN ({focused_workout['date']} {focused_workout['start_time']} - {focused_workout['title']}): "
            f"Öncesi yakıt={pw['total_calories']} kcal (Karb:{pw['total_carbs_g']}g, P:{pw['total_protein_g']}g, Sodyum:{pw['total_sodium_mg']}mg), "
            f"Uyku={pw['sleep_hours'] or '-'}s, Son 3g ort açık={pw['last_3d_avg_deficit_kcal']} kcal. "
            f"Hareketler: {comp_str}."
        )

    if memories:
        mem_str = " | ".join(f"[{m['category']}] {m['fact']}" for m in memories[:15])
        lines.append(f"KALICI HAFIZA (Kullanıcı hakkında hatırladıkların): {mem_str}")

    return {
        "profile": profile,
        "today": day_today,
        "yesterday": day_yesterday,
        "weight": weight,
        "recent_workouts": recent_workouts,
        "focused_workout": focused_workout,
        "memories": memories,
        "context_text": "\n".join(lines),
    }


# Heuristic personal-fact patterns for persistent AI memory
_MEMORY_RULES: list[tuple[str, str, str]] = [
    (r"(sabah.*ac.*kardiyo|ac karnina.*kardiyo|sabah.*yuruyus).*(seviyorum|yapiyorum|tercih|iyi geliyor)", "alişkanlik", "Sabah aç karnına kardiyo/yürüyüş yapmayı seviyor ve tercih ediyor."),
    (r"(su tutumu|odem).*(hassas|cok tutuyorum|hemen sisiyorum|tarti.*artiyor)", "fizyoloji", "Su tutumu ve ödem dalgalanmalarına karşı hassas; tartı sıçramalarında glikojen/sodyum hatırlatması faydalı."),
    (r"(laktoz|sut|peynir).*(dokunuyor|hassas|sisiriyor|gaz yapiyor)", "beslenme", "Süt ürünleri/laktoza hassasiyeti var; laktozsuz veya alternatif protein seçenekleri öncelenmeli."),
    (r"(tatli krizi|gece.*acikiyorum|gece.*tatli|aksam.*aclik)", "beslenme", "Akşam/gece saatlerinde tatlı veya açlık krizi yaşayabiliyor; yüksek hacimli düşük kalorili çözümler önemli."),
    (r"(diz|bel|omuz|dirsek|bilek).*(agri|sakat|zorlan)", "saglik", ""),  # dynamic snippet
    (r"(dun|gece).*(lahmacun|baklava|pizza|burger|doner|iskender|kebap|cips|cikolata|kacamak).*(yedim|kacirdim|bozdum)", "beslenme_olayi", ""),
    (r"(yesil cay|siyah cay|kahve).*(seviyorum|iciyorum|tercih)", "beslenme", ""),
    (r"(pirinc|tavuk|patates|yulaf|lor).*(sevmiyorum|yiyemiyorum|biktim|seviyorum)", "tercih", ""),
    (r"(saat\s*\d{1,2}(:\d{2})?.*(antrenman|spor|salon)|aksam.*spor|sabah.*spor)", "rutin", ""),
]


def extract_and_save_memories(conn: sqlite3.Connection, user_message: str) -> list[str]:
    """Extract notable durable facts from user's message and persist deduplicated memories."""
    msg = user_message.strip()
    if len(msg) < 12:
        return []
    norm = normalize_tr(msg)

    existing_norms = [
        normalize_tr(r["fact"])
        for r in conn.execute("SELECT fact FROM ai_memory").fetchall()
    ]

    candidates: list[tuple[str, str]] = []
    for pattern, category, fixed_fact in _MEMORY_RULES:
        if re.search(pattern, norm):
            if fixed_fact:
                candidates.append((category, fixed_fact))
            else:
                snippet = msg[:160].strip()
                if category == "beslenme_olayi":
                    snippet = f"({today_iso()}) Kullanıcı bildirimi: {snippet}"
                candidates.append((category, snippet))

    # Explicit "unutma / hatırla / aklında tut" cues
    if re.search(r"(unutma|hatirla|aklinda tut|not al)", norm):
        candidates.append(("kullanici_notu", msg[:180].strip()))

    saved: list[str] = []
    now = now_iso()
    for cat, fact in candidates[:2]:
        f_norm = normalize_tr(fact)
        if any(f_norm in ex or ex in f_norm for ex in existing_norms if len(ex) >= 12):
            continue
        conn.execute(
            "INSERT INTO ai_memory (category, fact, source, created_at) VALUES (?, ?, 'auto', ?)",
            (cat, fact, now),
        )
        existing_norms.append(f_norm)
        saved.append(fact)
    return saved


def _call_llm(
    settings: dict[str, Any],
    messages: list[dict[str, str]],
    timeout: float = 90.0,
    max_tokens: int | None = None,
) -> tuple[str | None, str]:
    """Call configured provider (ollama / openai_compat / gemini). Returns (text, model_used)."""
    provider = settings.get("provider") or "ollama"
    temp = float(settings.get("temperature", 0.65))
    num_predict = int(max_tokens) if max_tokens is not None else 450

    if provider == "ollama":
        base = (settings.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        model = settings.get("ollama_model") or "qwen2.5:7b"
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{base}/api/chat",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": False,
                        "keep_alive": "15m",
                        "options": {
                            "temperature": temp,
                            "num_ctx": 4096,
                            "num_predict": num_predict,
                        },
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = (data.get("message", {}).get("content") or "").strip()
                if text:
                    return text, f"ollama/{model}"
        except Exception:
            return None, "offline-rag"

    elif provider == "openai_compat":
        base = (settings.get("api_base_url") or "https://api.openai.com/v1").rstrip("/")
        key = settings.get("api_key") or ""
        model = settings.get("api_model") or "gpt-4o-mini"
        if not key:
            return None, "offline-rag"
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{base}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "messages": messages,
                        "temperature": temp,
                        "max_tokens": num_predict,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = (
                    data.get("choices", [{}])[0].get("message", {}).get("content") or ""
                ).strip()
                if text:
                    return text, f"openai_compat/{model}"
        except Exception:
            return None, "offline-rag"

    elif provider == "gemini":
        key = settings.get("api_key") or ""
        model = settings.get("api_model") or "gemini-2.0-flash"
        if not key:
            return None, "offline-rag"
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        contents = []
        for m in messages:
            if m["role"] == "system":
                continue
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temp, "maxOutputTokens": num_predict},
        }
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json=body,
                )
                resp.raise_for_status()
                data = resp.json()
                cands = data.get("candidates") or []
                if cands:
                    parts = cands[0].get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    if text:
                        return text, f"gemini/{model}"
        except Exception:
            return None, "offline-rag"

    return None, "offline-rag"


def _build_offline_coach_reply(
    user_message: str,
    live_ctx: dict[str, Any],
    rag_docs: list[dict[str, Any]],
    coach_refs: list[dict[str, Any]],
    web_sources: list[dict[str, Any]],
    tone: str,
) -> str:
    """Rich, warm, numbers-backed offline reply when no LLM backend is reachable."""
    profile = live_ctx["profile"]
    name = profile["name"]
    today_rem = live_ctx["today"]["remaining"]
    today_eaten = live_ctx["today"]["totals_eaten"]
    yest_eaten = live_ctx["yesterday"]["totals_eaten"]
    weight = live_ctx["weight"]

    if tone == "samimi":
        opener = f"Abiciğim {name}, soruna hem senin güncel rakamların hem de fizyoloji verileriyle net bir cevap vereyim:"
        closer = "İstersen bunu bugünkü planına göre tek tek gramajına kadar da ayarlayalım!"
    elif tone == "akademik":
        opener = f"{name}, mevcut biyometrik ve beslenme verilerin ile kanıta dayalı spor fizyolojisi çerçevesinde değerlendirme:"
        closer = "Daha spesifik makro veya antrenman parametresi paylaşmak istersen detaya inebiliriz."
    else:
        opener = f"Merhaba {name}, güncel verilerin ve bilimsel bilgiler ışığında cevabım:"
        closer = "Başka bir detay veya alternatif plan istersen hemen yazabilirsin."

    sections: list[str] = [opener]

    # Live data snapshot relevant to today/yesterday
    status_line = (
        f"**Güncel Durumun:** Bugün şu ana kadar **{today_eaten['calories']:.0f} kcal** "
        f"(Protein: {today_eaten['protein_g']:.0f}g, Karb: {today_eaten['carbs_g']:.0f}g, Yağ: {today_eaten['fat_g']:.0f}g) aldın; "
        f"hedefine kalan **{today_rem['calories']:.0f} kcal** (Protein kalan: {today_rem['protein_g']:.0f}g)."
    )
    if yest_eaten["calories"] > 0:
        diff_y = round(yest_eaten["calories"] - profile["target_calories"])
        status_line += f" Dünü ise {yest_eaten['calories']:.0f} kcal ({diff_y:+d} kcal) ile kapattın."
    if weight.get("rolling_7d_avg") is not None:
        status_line += f" 7 günlük tartı ortalaman **{weight['rolling_7d_avg']} kg**."
    sections.append(status_line)

    # RAG scientific knowledge
    if rag_docs:
        rag_bullets = []
        for doc in rag_docs[:2]:
            rag_bullets.append(f"- **{doc['title']}:** {doc['summary']}\n  {doc['content'][:340]}...")
        sections.append("**Fizyoloji & Bilimsel Çerçeve:**\n" + "\n".join(rag_bullets))

    # Turkish coach perspectives
    if coach_refs:
        coach_bullets = [
            f"- **{c['coach_name']}** ({c['stance']}): {c['summary']}"
            for c in coach_refs[:3]
        ]
        sections.append("**Türk Sporcu / Koç Ekollerinden Bakış:**\n" + "\n".join(coach_bullets))

    # Live web / PubMed sources if fetched
    if web_sources:
        web_bullets = [
            f"- [{w['source']}] **{w['title']}**: {w['snippet']}"
            for w in web_sources[:3]
        ]
        sections.append("**Güncel Makale / Web Bulguları:**\n" + "\n".join(web_bullets))

    sections.append(closer)
    return "\n\n".join(sections)


def _compose_system_prompt(
    live_ctx: dict[str, Any],
    settings: dict[str, Any],
    rag_docs: list[dict[str, Any]],
    coach_refs: list[dict[str, Any]],
    web_sources: list[dict[str, Any]],
    context_mode: str,
) -> str:
    tone = settings.get("tone") or "samimi"
    tone_instr = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["samimi"])
    persona_extra = (settings.get("coach_persona_notes") or "").strip()

    parts = [
        "Sen Mustafa'nın kişisel yapay zeka beslenme, kilo kesme (cutting), antrenman ve insan fizyolojisi koçusun.",
        "Her zaman Türkçe cevap ver. Somut, dürüst, bilimsel olarak tutarlı ve uygulanabilir ol; asla uydurma rakam yazma, aşağıdaki canlı verileri kullan.",
        "Gereksiz uzatmadan, net, somut ve okunması kolay (en fazla ~250-350 kelime) cevap ver.",
        tone_instr,
    ]
    if persona_extra:
        parts.append(f"EK KİŞİLİK NOTU: {persona_extra}")
    if context_mode != "general":
        parts.append(f"AKTİF BAĞLAM MODU: {context_mode}")

    parts.append("=== KULLANICININ CANLI VERİLERİ ===\n" + live_ctx["context_text"])

    if rag_docs:
        rag_text = "\n\n".join(
            f"[{d['title']} | Kaynak: {d['source_ref']}]\n{d['content']}"
            for d in rag_docs
        )
        parts.append("=== BİLİMSEL FİZYOLOJİ BİLGİ BANKASI (RAG) ===\n" + rag_text)

    if coach_refs:
        coach_text = "\n".join(
            f"- {c['coach_name']} ({c['school']} | {c['stance']}): {c['detail']}"
            for c in coach_refs
        )
        parts.append("=== İLGİLİ TÜRK SPORCU & KOÇ GÖRÜŞLERİ ===\n" + coach_text)

    if web_sources:
        web_text = "\n".join(
            f"- [{w['source']}] {w['title']} ({w['url']}): {w['snippet']}"
            for w in web_sources
        )
        parts.append("=== CANLI WEB / PUBMED MAKALE SONUÇLARI ===\n" + web_text)

    return "\n\n".join(parts)


def create_chat_session(conn: sqlite3.Connection, title: str | None = None) -> dict[str, Any]:
    now = now_iso()
    clean_title = (title or "Yeni Koç Sohbeti").strip()[:80]
    cur = conn.execute(
        "INSERT INTO chat_sessions (title, created_at, updated_at) VALUES (?, ?, ?)",
        (clean_title, now, now),
    )
    row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_chat_sessions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT cs.*, COUNT(cm.id) AS message_count
        FROM chat_sessions cs
        LEFT JOIN chat_messages cm ON cm.session_id = cs.id
        GROUP BY cs.id
        ORDER BY cs.updated_at DESC, cs.id DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def _format_message_row(r: sqlite3.Row) -> dict[str, Any]:
    keys = r.keys()
    return {
        "id": r["id"],
        "session_id": r["session_id"],
        "role": r["role"],
        "content": r["content"],
        "created_at": r["created_at"],
        "model_used": r["model_used"] or "",
        "rag_sources": json.loads(r["rag_sources_json"] or "[]"),
        "coach_refs": json.loads(r["coach_refs_json"] or "[]"),
        "web_sources": json.loads(r["web_sources_json"] or "[]"),
        "memory_updates": json.loads(r["memory_updates_json"] or "[]"),
        "rating": r["rating"] if "rating" in keys else None,
    }


def get_session_messages(conn: sqlite3.Connection, session_id: int) -> list[dict[str, Any]]:
    sess = conn.execute("SELECT id FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
    if sess is None:
        raise HTTPException(status_code=404, detail=f"Sohbet oturumu bulunamadı (id={session_id}).")
    rows = conn.execute(
        """
        SELECT cm.*, lf.rating AS rating
        FROM chat_messages cm
        LEFT JOIN lora_feedback lf ON lf.message_id = cm.id
        WHERE cm.session_id = ?
        ORDER BY cm.id ASC
        """,
        (session_id,),
    ).fetchall()
    return [_format_message_row(r) for r in rows]


def send_chat_message(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    session_id = payload.get("session_id")
    message_text = payload["message"].strip()
    use_web = bool(payload.get("use_web_search", False))
    context_mode = payload.get("context_mode") or "general"
    workout_id = payload.get("workout_id")

    if session_id is None:
        auto_title = message_text[:48] + ("..." if len(message_text) > 48 else "")
        sess = create_chat_session(conn, auto_title)
        session_id = sess["id"]
    else:
        existing = conn.execute("SELECT id FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Sohbet oturumu bulunamadı (id={session_id}).")

    settings = get_ai_settings(conn)
    now = now_iso()

    # 1. Save user message
    cur_u = conn.execute(
        """
        INSERT INTO chat_messages (session_id, role, content, created_at)
        VALUES (?, 'user', ?, ?)
        """,
        (session_id, message_text, now),
    )
    user_msg_row = conn.execute(
        "SELECT * FROM chat_messages WHERE id = ?", (cur_u.lastrowid,)
    ).fetchone()

    # 2. Extract durable memories automatically
    memory_updates = extract_and_save_memories(conn, message_text)

    # 3. Gather RAG + Coach refs + optional Web/PubMed + Live Context
    rag_docs = search_knowledge(conn, message_text, limit=4)
    coach_refs = find_relevant_coach_refs(conn, message_text, limit=3)

    web_sources: list[dict[str, Any]] = []
    if use_web or (settings.get("enable_auto_web_search") and len(rag_docs) < 2):
        web_sources = search_live_sources(message_text, max_total=4)

    live_ctx = build_live_user_context(conn, workout_id=workout_id)
    system_prompt = _compose_system_prompt(
        live_ctx=live_ctx,
        settings=settings,
        rag_docs=rag_docs,
        coach_refs=coach_refs,
        web_sources=web_sources,
        context_mode=context_mode,
    )

    # Load last 8 prior messages in this session for conversational continuity
    history_rows = conn.execute(
        """
        SELECT role, content FROM chat_messages
        WHERE session_id = ? AND id < ?
        ORDER BY id DESC LIMIT 8
        """,
        (session_id, user_msg_row["id"]),
    ).fetchall()
    llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for hr in reversed(history_rows):
        llm_messages.append({"role": hr["role"], "content": hr["content"]})
    llm_messages.append({"role": "user", "content": message_text})

    # 4. Call LLM with graceful offline RAG fallback
    reply_text, model_used = _call_llm(settings, llm_messages, timeout=90.0, max_tokens=450)
    if not reply_text:
        reply_text = _build_offline_coach_reply(
            user_message=message_text,
            live_ctx=live_ctx,
            rag_docs=rag_docs,
            coach_refs=coach_refs,
            web_sources=web_sources,
            tone=settings.get("tone") or "samimi",
        )
        model_used = "offline-rag"

    rag_meta = [
        {"id": d["id"], "title": d["title"], "category": d["category"], "source_ref": d["source_ref"]}
        for d in rag_docs
    ]
    coach_meta = [
        {"coach_id": c["coach_id"], "coach_name": c["coach_name"], "topic": c["topic"], "stance": c["stance"]}
        for c in coach_refs
    ]

    # 5. Persist assistant message
    now_a = now_iso()
    cur_a = conn.execute(
        """
        INSERT INTO chat_messages (
            session_id, role, content, model_used,
            rag_sources_json, coach_refs_json, web_sources_json,
            memory_updates_json, context_snapshot, created_at
        ) VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session_id,
            reply_text,
            model_used,
            json.dumps(rag_meta, ensure_ascii=False),
            json.dumps(coach_meta, ensure_ascii=False),
            json.dumps(web_sources, ensure_ascii=False),
            json.dumps(memory_updates, ensure_ascii=False),
            live_ctx["context_text"][:2000],
            now_a,
        ),
    )
    conn.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (now_a, session_id))
    assistant_msg_row = conn.execute(
        "SELECT * FROM chat_messages WHERE id = ?", (cur_a.lastrowid,)
    ).fetchone()

    return {
        "session_id": session_id,
        "user_message": _format_message_row(user_msg_row),
        "assistant_message": _format_message_row(assistant_msg_row),
    }


def generate_whatif_ai_comment(
    conn: sqlite3.Connection,
    food_label: str,
    extra_macros: dict[str, float],
    overshoot_kcal: float,
    theoretical_fat_g: float,
    predicted_water_kg: float,
    rebalance_suggestions: list[dict[str, Any]],
    post_rebalance_remaining: dict[str, float],
) -> str | None:
    """Short-timeout LLM commentary for What-If screen; returns None on timeout so default kicks in."""
    settings = get_ai_settings(conn)
    if settings["provider"] == "ollama":
        ok, _ = check_ollama_status(settings["ollama_url"], timeout=1.0)
        if not ok:
            return None

    profile = get_profile_dict(conn)
    rebal_str = (
        "; ".join(
            f"{s['food_name']}: {s['current_grams']:g}g -> {s['suggested_grams']:g}g (-{s['saved_calories']:.0f} kcal)"
            for s in rebalance_suggestions[:3]
        )
        or "Planlı öğün değişikliği gerekmiyor/mevcut değil."
    )
    prompt = (
        f"Kullanıcı ({profile['name']}) bugün dışarıda/plansız olarak '{food_label}' "
        f"({extra_macros['calories']:.0f} kcal, P:{extra_macros['protein_g']}g, K:{extra_macros['carbs_g']}g, "
        f"Y:{extra_macros['fat_g']}g, Sodyum:{extra_macros['sodium_mg']:.0f}mg) yemeyi düşünüyor.\n"
        f"Aşım: {overshoot_kcal:.0f} kcal (teorik max {theoretical_fat_g:.1f}g yağ), beklenen geçici tartı/su artışı: +{predicted_water_kg:.2f} kg.\n"
        f"Önerilen planlı öğün dengelemesi: {rebal_str}.\n"
        f"Dengeleme sonrası kalan: {post_rebalance_remaining['calories']:.0f} kcal.\n"
        f"3-4 cümlede samimi, motive edici, panik önleyici Türkçe koç yorumu yaz."
    )
    text, _ = _call_llm(
        settings,
        [
            {"role": "system", "content": TONE_INSTRUCTIONS.get(settings["tone"], TONE_INSTRUCTIONS["samimi"])},
            {"role": "user", "content": prompt},
        ],
        timeout=25.0,
        max_tokens=180,
    )
    return text


def analyze_workout_with_ai(conn: sqlite3.Connection, workout_id: int) -> dict[str, Any]:
    """Correlate workout lifts, 1w/2w comparisons, pre-workout fuel, sleep, deficit & weight trend."""
    detail = get_workout_detail(conn, workout_id)
    pw = detail["pre_workout_nutrition"]
    comps = detail["comparisons"]
    settings = get_ai_settings(conn)
    profile = get_profile_dict(conn)

    rag_docs = search_knowledge(
        conn,
        "definasyonda guc kaybi antrenman oncesi karbonhidrat uyku glikojen kaldirac",
        limit=3,
    )

    drops = []
    gains = []
    for c in comps:
        v1 = c.get("vs_1w_ago")
        v2 = c.get("vs_2w_ago")
        if v1 and (v1["weight_diff_kg"] < 0 or v1["volume_diff_pct"] <= -8):
            drops.append(
                f"{c['exercise_name']} (1 hafta önceye göre ağırlık {v1['weight_diff_kg']:+g} kg, hacim {v1['volume_diff_pct']:+g}%)"
            )
        elif v1 and (v1["weight_diff_kg"] > 0 or v1["volume_diff_pct"] >= 5):
            gains.append(
                f"{c['exercise_name']} (1 hafta önceye göre ağırlık {v1['weight_diff_kg']:+g} kg, hacim {v1['volume_diff_pct']:+g}%)"
            )
        elif v2 and (v2["weight_diff_kg"] < 0 or v2["volume_diff_pct"] <= -10):
            drops.append(
                f"{c['exercise_name']} (2 hafta önceye göre ağırlık {v2['weight_diff_kg']:+g} kg, hacim {v2['volume_diff_pct']:+g}%)"
            )

    # Identify physiological factors from real numbers
    factors: list[str] = []
    if pw["total_carbs_g"] < 60:
        factors.append(
            f"Antrenman öncesi karbonhidrat düşük kalmış ({pw['total_carbs_g']:.0f} g) → kas glikojeni ve set içi ATP yenilenmesi sınırlanmış olabilir."
        )
    else:
        factors.append(
            f"Antrenman öncesi karbonhidrat yakıtı iyi ({pw['total_carbs_g']:.0f} g karb, {pw['total_calories']:.0f} kcal)."
        )

    if pw["sleep_hours"] is not None and float(pw["sleep_hours"]) < 6.5:
        factors.append(
            f"Uyku kısa ({pw['sleep_hours']} saat) → merkezi sinir sistemi (CNS) motor ünite ateşlemesi ve güç çıkışı doğrudan etkilenir."
        )
    elif pw["sleep_hours"] is not None:
        factors.append(f"Uyku süresi ({pw['sleep_hours']} saat) toparlanma için destekleyici.")

    if pw["last_3d_avg_deficit_kcal"] is not None and float(pw["last_3d_avg_deficit_kcal"]) > 750:
        factors.append(
            f"Son 3 gün ortalama kalori açığı agresif ({pw['last_3d_avg_deficit_kcal']:.0f} kcal/gün) → kümülatif glikojen ve enerji düşüşü yaratır."
        )

    if pw["total_sodium_mg"] < 600 and pw["total_calories"] > 0:
        factors.append(
            f"Antrenman öncesi sodyum alımı düşük ({pw['total_sodium_mg']:.0f} mg) → pompa ve nöromüsküler iletim için antrenman öncesi 1 g tuz + 500 ml su performans artırır."
        )

    if pw["weight_change_14d_kg"] is not None and float(pw["weight_change_14d_kg"]) <= -1.2:
        factors.append(
            f"Son 14 günde {pw['weight_change_14d_kg']:+.2f} kg kilo kaybı var → özellikle itiş/squat hareketlerinde vücut kütlesi azalmasına bağlı mekanik kaldıraç değişimi normaldir, kas kaybı demek değildir."
        )

    # Try LLM analysis with clean fallback
    comp_summary = "\n".join(
        f"- {c['exercise_name']}: {c['sets_text']} (Top: {c['top_weight_kg']}kg, 1RM: {c['best_est_1rm']}kg, Hacim: {c['total_volume']}kg"
        + (f", 1h önce fark: {c['vs_1w_ago']['weight_diff_kg']:+g}kg / hacim {c['vs_1w_ago']['volume_diff_pct']:+g}%" if c["vs_1w_ago"] else "")
        + (f", 2h önce fark: {c['vs_2w_ago']['weight_diff_kg']:+g}kg / hacim {c['vs_2w_ago']['volume_diff_pct']:+g}%" if c["vs_2w_ago"] else "")
        + ")"
        for c in comps
    ) or "- Ağırlık seti kaydedilmedi (yalnızca kardiyo)."

    prompt = (
        f"Antrenman Fizyoloji Analizi İsteği ({profile['name']}):\n"
        f"Antrenman: {detail['date']} {detail['start_time']} — {detail['title']} ({detail['duration_min']} dk, Enerji: {detail['energy_score'] or '-'}/5)\n"
        f"Antrenman Öncesi Yakıt: {pw['total_calories']} kcal (Karb: {pw['total_carbs_g']}g, Protein: {pw['total_protein_g']}g, Sodyum: {pw['total_sodium_mg']}mg)\n"
        f"Uyku: {pw['sleep_hours'] or 'girilmedi'} saat | Son 3g ort açık: {pw['last_3d_avg_deficit_kcal']} kcal | 14g kilo değişimi: {pw['weight_change_14d_kg']} kg\n"
        f"Hareketler ve 1-2 Haftalık Karşılaştırmalar:\n{comp_summary}\n"
        f"Tespit edilen sinyaller:\n" + "\n".join(f"- {f}" for f in factors) + "\n\n"
        "Bu antrenmanı insan fizyolojisi (glikojen, CNS, uyku, kaldıraç, elektrolit, hacim) açısından yorumla ve bir sonraki seans için 2-3 somut aksiyon öner."
    )

    llm_reply, model_used = _call_llm(
        settings,
        [
            {"role": "system", "content": TONE_INSTRUCTIONS.get(settings["tone"], TONE_INSTRUCTIONS["samimi"])},
            {"role": "user", "content": prompt},
        ],
        timeout=90.0,
        max_tokens=450,
    )

    if not llm_reply:
        model_used = "offline-rag"
        lines = [
            f"**{detail['title']} ({detail['date']} {detail['start_time']}) — Fizyolojik Performans Analizi**",
            "",
            f"**Antrenman Öncesi Yakıt & Toparlanma:** {pw['total_calories']:.0f} kcal "
            f"(Karb: {pw['total_carbs_g']:.0f}g, Protein: {pw['total_protein_g']:.0f}g, Sodyum: {pw['total_sodium_mg']:.0f}mg) | "
            f"Uyku: {pw['sleep_hours'] if pw['sleep_hours'] is not None else 'belirtilmedi'} saat | "
            f"Enerji: {detail['energy_score'] or '-'}/5.",
        ]
        if gains:
            lines.append("**Güç Artışı / Koruma:** " + "; ".join(gains))
        if drops:
            lines.append("**Performans Düşüşü Görülen Hareketler:** " + "; ".join(drops))
        lines.append("**Fizyolojik Sebep Analizi:**\n" + "\n".join(f"- {f}" for f in factors))
        lines.append(
            "**Bir Sonraki Seans İçin Somut Aksiyonlar:**\n"
            "- Antrenmandan 1.5–2.5 saat önce 50–80 g sindirimi kolay karbonhidrat (pirinç/patates/muz) + 30 g protein + 1 g tuz ve 500 ml su al.\n"
            "- Definasyonda temel hareketlerdeki ağırlıkları koru; yorgunluk yüksekse ağırlığı düşürmek yerine son izole hareketten 1 set kıs.\n"
            "- 7+ saat uyku ve 2.0–2.2 g/kg protein ile tek bir seanstaki ufak düşüş kesinlikle kas kaybı değildir."
        )
        llm_reply = "\n\n".join(lines)

    return {
        "workout_id": workout_id,
        "analysis": llm_reply,
        "content": llm_reply,
        "model_used": model_used,
        "pre_workout_nutrition": pw,
        "metrics_summary": {
            "pre_workout_calories": pw["total_calories"],
            "pre_workout_carbs_g": pw["total_carbs_g"],
            "pre_workout_protein_g": pw["total_protein_g"],
            "pre_workout_sodium_mg": pw["total_sodium_mg"],
            "sleep_hours": pw["sleep_hours"],
            "last_3d_avg_deficit_kcal": pw["last_3d_avg_deficit_kcal"],
            "weight_change_14d_kg": pw["weight_change_14d_kg"],
            "drops": drops,
            "gains": gains,
        },
        "rag_sources": [
            {"id": d["id"], "title": d["title"], "category": d["category"]}
            for d in rag_docs
        ],
    }


def export_lora_jsonl(conn: sqlite3.Connection) -> str:
    """Export ChatML JSONL fine-tuning dataset from rated messages & high-quality turns."""
    rows = conn.execute(
        """
        SELECT cm.id, cm.session_id, cm.content AS assistant_content,
               cm.context_snapshot, lf.rating, lf.ideal_response
        FROM chat_messages cm
        LEFT JOIN lora_feedback lf ON lf.message_id = cm.id
        WHERE cm.role = 'assistant'
        ORDER BY cm.id ASC
        """
    ).fetchall()

    lines: list[str] = []
    for r in rows:
        rating = r["rating"]
        ideal = (r["ideal_response"] or "").strip()

        # Skip downvoted items unless user provided an ideal_response correction
        if rating == -1 and not ideal:
            continue

        # Find immediately preceding user message in the same session
        prev_u = conn.execute(
            """
            SELECT content FROM chat_messages
            WHERE session_id = ? AND role = 'user' AND id < ?
            ORDER BY id DESC LIMIT 1
            """,
            (r["session_id"], r["id"]),
        ).fetchone()
        if prev_u is None:
            continue

        target_reply = ideal if ideal else r["assistant_content"]
        sys_prompt = (
            "Sen Kalori Takip kişisel fitness, beslenme ve insan fizyolojisi koçusun. "
            "Samimi, bilimsel, yargılamayan ve veri odaklı Türkçe cevaplar verirsin."
        )
        if r["context_snapshot"]:
            sys_prompt += "\n\nBağlam:\n" + r["context_snapshot"][:800]

        record = {
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prev_u["content"]},
                {"role": "assistant", "content": target_reply},
            ],
            "meta": {
                "message_id": r["id"],
                "rating": rating,
                "corrected": bool(ideal),
            },
        }
        lines.append(json.dumps(record, ensure_ascii=False))

    content = "\n".join(lines) + ("\n" if lines else "")

    # Also write latest snapshot next to DB (data/lora_dataset.jsonl)
    try:
        out_path = get_lora_export_path()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
    except OSError:
        pass

    return content
