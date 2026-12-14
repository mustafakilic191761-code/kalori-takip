"""Multi-user AI Fitness Coach: server Ollama/Gemini/OpenAI + per-user prefs/memory + daily quota + LoRA."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, timedelta
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    get_env_ai_provider,
    get_env_gemini_key,
    get_env_gemini_model,
    get_env_groq_key,
    get_env_groq_model,
    get_env_openrouter_key,
    get_env_openrouter_model,
    get_lora_export_path,
    is_cloud_mode,
)
from app.db import get_conn
from app.services.auth_service import (
    count_user_ai_messages_today,
    enforce_daily_ai_quota,
    finalize_ai_usage_slot,
    get_config_value,
    get_daily_ai_limit,
    reserve_ai_usage_slot,
    set_config_value,
)
from app.services.nutrition_service import get_day_summary, get_profile_dict
from app.services.rag import find_relevant_coach_refs, search_knowledge
from app.services.web_search import search_live_sources_with_meta
from app.services.weight_service import get_weight_analytics
from app.services.workout_service import get_workout_detail, list_workouts
from app.utils import normalize_tr, now_iso, today_iso

logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_MODEL = "gemma3:4b"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_TEMPERATURE = 0.35
DEFAULT_CLOUD_TEMPERATURE = 0.60
CLOUD_MIN_MAX_TOKENS = 1400
CLOUD_FALLBACK_PROVIDERS = ("gemini", "groq", "openrouter")
CLOUD_PROVIDER_TIMEOUT_S = 25.0

_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]")

TONE_INSTRUCTIONS: dict[str, str] = {
    "samimi": (
        "ÜSLUP: Samimi, sıcak, yargılamayan ama spor fizyolojisini çok derin bilen bir koç gibi konuş. "
        "Doğal Türkçe kullan; yerine göre 'dostum' veya kullanıcının adıyla samimi hitap edebilirsin ama yapmacık olma. "
        "Kullanıcı kaçamak yaptıysa asla suçlama: önce psikolojik rahatlama ver, sonra somut gramaj/kalori planıyla çözüm sun. "
        "Dünkü verilerinde dikkat çeken bir şey varsa doğalca hatırlat."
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

STRICT_LANGUAGE_RULE = (
    "Yalnızca dilbilgisi kusursuz, doğal Türkçe yaz; asla Çince/başka alfabe veya uydurma kelime kullanma; "
    "sadece verilen gerçek sayıları kullan."
)


def _contains_cjk(text: str | None) -> bool:
    return bool(text and _CJK_RE.search(text))


def _mask_api_key(raw_key: str) -> str:
    k = (raw_key or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "****"
    return f"{k[:4]}...{k[-4:]}"


def _looks_masked(val: str) -> bool:
    v = (val or "").strip()
    return v == "" or "****" in v or "..." in v


def get_ai_settings_raw(conn: Any) -> dict[str, Any]:
    """Raw DB server AI settings row (id=1)."""
    row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
    if row is None:
        return {
            "provider": "ollama",
            "ollama_url": "http://127.0.0.1:11434",
            "ollama_model": DEFAULT_OLLAMA_MODEL,
            "api_base_url": "",
            "api_key": "",
            "api_model": "",
            "tone": "samimi",
            "temperature": DEFAULT_TEMPERATURE,
            "enable_auto_web_search": False,
            "coach_persona_notes": "",
        }
    d = dict(row)
    d["enable_auto_web_search"] = bool(d["enable_auto_web_search"])
    return d


def get_effective_server_ai_settings(conn: Any) -> dict[str, Any]:
    """Merge DB ai_settings with server env (GROQ/GEMINI/OPENROUTER keys, AI_PROVIDER, model overrides).

    Admin's explicit DB provider choice always wins over env defaults.
    """
    raw = get_ai_settings_raw(conn)
    env_gem_key = get_env_gemini_key()
    env_groq_key = get_env_groq_key()
    env_or_key = get_env_openrouter_key()
    env_provider = get_env_ai_provider()
    env_gem_model = get_env_gemini_model()
    env_groq_model = get_env_groq_model()
    env_or_model = get_env_openrouter_model()

    eff = dict(raw)
    eff["env_gemini_configured"] = bool(env_gem_key)
    eff["env_groq_configured"] = bool(env_groq_key)
    eff["env_openrouter_configured"] = bool(env_or_key)

    db_key = (raw.get("api_key") or "").strip()
    db_provider = (raw.get("provider") or "ollama").strip().lower()
    eff["has_db_api_key"] = bool(db_key)

    admin_explicit = get_config_value(conn, "admin_ai_provider_explicit", "") == "1"
    # Also treat non-default DB provider or stored DB API key as explicit admin choice
    has_explicit_db_choice = admin_explicit or bool(db_key) or (db_provider != "ollama")

    if not has_explicit_db_choice:
        # Fresh/unconfigured DB: allow env keys / AI_PROVIDER to auto-configure
        if env_provider in ("ollama", "gemini", "groq", "openrouter", "openai_compat"):
            eff["provider"] = env_provider
            if env_provider == "gemini":
                if env_gem_key:
                    eff["api_key"] = env_gem_key
                if not (eff.get("api_model") or "").strip():
                    eff["api_model"] = env_gem_model
            elif env_provider == "groq":
                if env_groq_key:
                    eff["api_key"] = env_groq_key
                if not (eff.get("api_model") or "").strip():
                    eff["api_model"] = env_groq_model
            elif env_provider == "openrouter":
                if env_or_key:
                    eff["api_key"] = env_or_key
                if not (eff.get("api_model") or "").strip():
                    eff["api_model"] = env_or_model
        elif env_groq_key:
            eff["provider"] = "groq"
            eff["api_key"] = env_groq_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_groq_model
        elif env_gem_key:
            eff["provider"] = "gemini"
            eff["api_key"] = env_gem_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_gem_model
        elif env_or_key:
            eff["provider"] = "openrouter"
            eff["api_key"] = env_or_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_or_model
    else:
        # Admin explicitly configured DB provider: respect db_provider; supply matching env key if db_key empty
        eff["provider"] = db_provider
        if db_provider == "gemini":
            if not db_key and env_gem_key:
                eff["api_key"] = env_gem_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_gem_model
        elif db_provider == "groq":
            if not db_key and env_groq_key:
                eff["api_key"] = env_groq_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_groq_model
        elif db_provider == "openrouter":
            if not db_key and env_or_key:
                eff["api_key"] = env_or_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = env_or_model

    if is_cloud_mode() and eff["provider"] == "ollama" and (env_gem_key or env_groq_key or env_or_key):
        # Cloud ortamında localhost Ollama erişilemez; tanımlı cloud sağlayıcıya otomatik geç.
        cloud_candidates: list[tuple[str, str, str]] = []
        if env_provider == "gemini" and env_gem_key:
            cloud_candidates.append(("gemini", env_gem_key, env_gem_model))
        elif env_provider == "groq" and env_groq_key:
            cloud_candidates.append(("groq", env_groq_key, env_groq_model))
        elif env_provider == "openrouter" and env_or_key:
            cloud_candidates.append(("openrouter", env_or_key, env_or_model))

        for cand_prov, cand_key, cand_model in (
            ("gemini", env_gem_key, env_gem_model),
            ("groq", env_groq_key, env_groq_model),
            ("openrouter", env_or_key, env_or_model),
        ):
            if cand_key and all(c[0] != cand_prov for c in cloud_candidates):
                cloud_candidates.append((cand_prov, cand_key, cand_model))

        if cloud_candidates:
            chosen_prov, chosen_key, chosen_model = cloud_candidates[0]
            eff["provider"] = chosen_prov
            eff["api_key"] = chosen_key
            if not (eff.get("api_model") or "").strip():
                eff["api_model"] = chosen_model

    return eff


def get_user_ai_prefs(conn: Any, user_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM user_ai_prefs WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return {
            "tone": "samimi",
            "enable_auto_web_search": False,
            "coach_persona_notes": "",
        }
    return {
        "tone": row["tone"] or "samimi",
        "enable_auto_web_search": bool(row["enable_auto_web_search"]),
        "coach_persona_notes": row["coach_persona_notes"] or "",
    }


def update_user_ai_prefs(conn: Any, user_id: int, patch: dict[str, Any]) -> dict[str, Any]:
    cur = get_user_ai_prefs(conn, user_id)
    for k in ("tone", "enable_auto_web_search", "coach_persona_notes"):
        if k in patch and patch[k] is not None:
            cur[k] = patch[k]
    now = now_iso()
    conn.execute(
        """
        INSERT INTO user_ai_prefs (user_id, tone, enable_auto_web_search, coach_persona_notes, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            tone = excluded.tone,
            enable_auto_web_search = excluded.enable_auto_web_search,
            coach_persona_notes = excluded.coach_persona_notes,
            updated_at = excluded.updated_at
        """,
        (
            user_id,
            cur["tone"] or "samimi",
            1 if cur["enable_auto_web_search"] else 0,
            cur["coach_persona_notes"] or "",
            now,
        ),
    )
    return get_user_ai_prefs(conn, user_id)


def _ollama_model_matches(installed_models: list[str], requested: str) -> bool:
    req = (requested or "").strip()
    if not req:
        return False
    for m in installed_models:
        if m == req or m == f"{req}:latest" or f"{m}:latest" == req:
            return True
    return False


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


def resolve_ai_readiness(eff: dict[str, Any], check_ollama: bool = True) -> dict[str, Any]:
    provider = eff["provider"] or "ollama"
    ollama_connected = False
    available_models: list[str] = []
    if provider == "ollama":
        active_model = eff["ollama_model"] or DEFAULT_OLLAMA_MODEL
        if check_ollama:
            ollama_connected, available_models = check_ollama_status(eff["ollama_url"], timeout=1.2)
        ai_ready = ollama_connected and _ollama_model_matches(available_models, active_model)
    elif provider in CLOUD_FALLBACK_PROVIDERS:
        if provider == "groq":
            active_model = eff.get("api_model") or get_env_groq_model() or DEFAULT_GROQ_MODEL
        elif provider == "openrouter":
            active_model = eff.get("api_model") or get_env_openrouter_model() or DEFAULT_OPENROUTER_MODEL
        else:
            active_model = eff.get("api_model") or get_env_gemini_model() or DEFAULT_GEMINI_MODEL
        ai_ready = bool(
            (eff.get("api_key") or "").strip()
            or get_env_groq_key()
            or get_env_gemini_key()
            or get_env_openrouter_key()
        )
    elif provider == "openai_compat":
        active_model = eff["api_model"] or DEFAULT_OPENAI_MODEL
        ai_ready = bool((eff.get("api_key") or "").strip())
    else:
        active_model = eff["api_model"] or eff["ollama_model"] or DEFAULT_OLLAMA_MODEL
        ai_ready = False
    return {
        "ai_ready": ai_ready,
        "active_model": active_model,
        "ollama_connected": ollama_connected,
        "available_models": available_models,
    }


def get_ai_settings_for_user(conn: Any, user: dict[str, Any]) -> dict[str, Any]:
    """Return role-appropriate AI settings: Admin sees server config (masked key), friends see safe summary + own prefs."""
    eff = get_effective_server_ai_settings(conn)
    prefs = get_user_ai_prefs(conn, int(user["id"]))
    status = resolve_ai_readiness(eff, check_ollama=(eff["provider"] == "ollama"))
    is_admin = bool(user.get("is_admin"))
    used = count_user_ai_messages_today(conn, int(user["id"]))
    limit_val = None if is_admin else get_daily_ai_limit(conn)

    if is_admin:
        raw_key = (eff.get("api_key") or "").strip()
        return {
            "provider": eff["provider"],
            "ollama_url": eff["ollama_url"],
            "ollama_model": eff["ollama_model"],
            "api_base_url": eff["api_base_url"],
            "api_key": "",
            "has_api_key": bool(raw_key),
            "has_db_api_key": bool(eff.get("has_db_api_key", False)),
            "api_key_masked": _mask_api_key(raw_key),
            "api_model": eff["api_model"] or (
                DEFAULT_GEMINI_MODEL
                if eff["provider"] == "gemini"
                else DEFAULT_GROQ_MODEL
                if eff["provider"] == "groq"
                else DEFAULT_OPENROUTER_MODEL
                if eff["provider"] == "openrouter"
                else ""
            ),
            "temperature": float(eff["temperature"]),
            "env_gemini_configured": bool(eff["env_gemini_configured"]),
            "active_model": status["active_model"],
            "ai_ready": status["ai_ready"],
            "is_admin": True,
            "daily_ai_used": used,
            "daily_ai_limit": None,
            "tone": prefs["tone"],
            "enable_auto_web_search": prefs["enable_auto_web_search"],
            "coach_persona_notes": prefs["coach_persona_notes"],
        }

    # Non-admin users NEVER see server API key, masked key, or internal URLs
    return {
        "provider": eff["provider"],
        "active_model": status["active_model"],
        "ai_ready": status["ai_ready"],
        "env_gemini_configured": bool(eff["env_gemini_configured"]),
        "is_admin": False,
        "daily_ai_used": used,
        "daily_ai_limit": limit_val,
        "tone": prefs["tone"],
        "enable_auto_web_search": prefs["enable_auto_web_search"],
        "coach_persona_notes": prefs["coach_persona_notes"],
    }


def update_ai_settings_for_user(
    conn: Any, user: dict[str, Any], patch: dict[str, Any]
) -> dict[str, Any]:
    uid = int(user["id"])
    # Everyone can update their own personal coach preferences
    update_user_ai_prefs(conn, uid, patch)

    # ONLY Admin can modify server-level provider/model/API key/temperature
    if user.get("is_admin"):
        cur = get_ai_settings_raw(conn)
        clear_key = bool(patch.get("clear_api_key", False))
        for k in (
            "provider",
            "ollama_url",
            "ollama_model",
            "api_base_url",
            "api_model",
            "tone",
            "temperature",
            "enable_auto_web_search",
            "coach_persona_notes",
        ):
            if k in patch and patch[k] is not None:
                cur[k] = patch[k]

        if clear_key:
            cur["api_key"] = ""
        elif "api_key" in patch and patch["api_key"] is not None:
            incoming_key = str(patch["api_key"]).strip()
            if incoming_key and not _looks_masked(incoming_key):
                cur["api_key"] = incoming_key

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
                cur["ollama_model"] or DEFAULT_OLLAMA_MODEL,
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
        if "provider" in patch and patch["provider"] is not None:
            set_config_value(conn, "admin_ai_provider_explicit", "1")

    return get_ai_settings_for_user(conn, user)


def get_merged_runtime_settings(conn: Any, user_id: int) -> dict[str, Any]:
    """Combine effective server AI engine config with this specific user's personal prefs."""
    eff = get_effective_server_ai_settings(conn)
    prefs = get_user_ai_prefs(conn, user_id)
    eff["tone"] = prefs["tone"]
    eff["enable_auto_web_search"] = prefs["enable_auto_web_search"]
    eff["coach_persona_notes"] = prefs["coach_persona_notes"]
    return eff


def test_ai_connection(
    conn: Any, override: dict[str, Any] | None = None
) -> dict[str, Any]:
    settings = get_effective_server_ai_settings(conn)
    orig_provider = (settings.get("provider") or "ollama").strip().lower()
    if override:
        clear_key = bool(override.get("clear_api_key", False))
        for k, v in override.items():
            if k in ("api_key", "clear_api_key") or v is None:
                continue
            settings[k] = v

        target_provider = (settings.get("provider") or orig_provider).strip().lower()
        provider_changed = target_provider != orig_provider
        incoming_raw = str(override["api_key"]).strip() if ("api_key" in override and override["api_key"] is not None) else ""
        has_new_key = bool(incoming_raw and not _looks_masked(incoming_raw))

        if clear_key:
            settings["api_key"] = ""
        elif has_new_key:
            settings["api_key"] = incoming_raw
        elif provider_changed:
            # Never leak stored/env Gemini API key to a different 3rd-party provider!
            settings["api_key"] = get_env_gemini_key() if target_provider == "gemini" else ""

    provider = settings["provider"]
    t0 = time.perf_counter()

    if provider == "ollama":
        url = (settings["ollama_url"] or "http://127.0.0.1:11434").rstrip("/")
        model = settings["ollama_model"] or DEFAULT_OLLAMA_MODEL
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
        has_model = _ollama_model_matches(models, model)
        msg = (
            f"Ollama bağlantısı başarılı! Seçili model ({model}) hazır."
            if has_model
            else f"Ollama çalışıyor ancak '{model}' yüklü değil. Mevcut modeller: {', '.join(models) or 'yok'}."
        )
        return {
            "ok": has_model,
            "provider": "ollama",
            "model": model,
            "latency_ms": ms,
            "message": msg,
            "available_models": models,
        }

    if provider == "openai_compat":
        base = (settings["api_base_url"] or "https://api.openai.com/v1").rstrip("/")
        key = (settings["api_key"] or "").strip()
        model = settings["api_model"] or DEFAULT_OPENAI_MODEL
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
                r = client.get(f"{base}/models", headers={"Authorization": f"Bearer {key}"})
                ms = round((time.perf_counter() - t0) * 1000)
                if r.status_code < 400:
                    models = [m.get("id", "") for m in r.json().get("data", [])[:30] if m.get("id")]
                    return {
                        "ok": True,
                        "provider": "openai_compat",
                        "model": model,
                        "latency_ms": ms,
                        "message": "OpenAI-uyumlu API bağlantısı başarılı!",
                        "available_models": models,
                    }
                if r.status_code in (404, 405):
                    r2 = client.post(
                        f"{base}/chat/completions",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json={"model": model, "messages": [{"role": "user", "content": "Merhaba"}], "max_tokens": 5},
                    )
                    ms = round((time.perf_counter() - t0) * 1000)
                    if r2.status_code < 400:
                        return {
                            "ok": True,
                            "provider": "openai_compat",
                            "model": model,
                            "latency_ms": ms,
                            "message": f"OpenAI-uyumlu API bağlantısı başarılı ({model})!",
                            "available_models": [model],
                        }
                    hint = " (İpucu: URL sonunda '/v1' eksik olabilir.)" if not base.endswith("/v1") else ""
                    return {
                        "ok": False,
                        "provider": "openai_compat",
                        "model": model,
                        "latency_ms": ms,
                        "message": f"API hata kodu döndü: HTTP {r2.status_code}{hint}",
                        "available_models": [],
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
                "message": f"Bağlantı hatası: {type(exc).__name__}",
                "available_models": [],
            }

    if provider == "gemini":
        key = (settings["api_key"] or "").strip()
        model = settings["api_model"] or DEFAULT_GEMINI_MODEL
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
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": key},
                )
                ms = round((time.perf_counter() - t0) * 1000)
                if r.status_code < 400:
                    models = [
                        m.get("name", "").replace("models/", "")
                        for m in r.json().get("models", [])
                        if m.get("name") and "gemini" in m.get("name", "")
                    ][:30]
                    has_model = (model in models) or any(m.startswith(model) for m in models)
                    msg = (
                        f"Google Gemini API bağlantısı başarılı ({model})!"
                        if has_model
                        else f"Gemini API bağlı ancak '{model}' listede görünmüyor; mevcut bir model seçin."
                    )
                    return {
                        "ok": has_model or len(models) > 0,
                        "provider": "gemini",
                        "model": model,
                        "latency_ms": ms,
                        "message": msg,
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
                "message": f"Gemini bağlantı hatası: {type(exc).__name__}",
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
    conn: Any, user_id: int, workout_id: int | None = None
) -> dict[str, Any]:
    """Assemble compact, strictly isolated live snapshot for user_id."""
    today = today_iso()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    profile = get_profile_dict(conn, user_id)
    day_today = get_day_summary(conn, user_id, today)
    day_yesterday = get_day_summary(conn, user_id, yesterday)
    weight = get_weight_analytics(conn, user_id, days=21)
    recent_workouts = list_workouts(conn, user_id, days=14, strict_window=True)[:3]
    focused_workout = None
    if workout_id is not None:
        try:
            focused_workout = get_workout_detail(conn, user_id, workout_id)
        except HTTPException:
            focused_workout = None

    memories = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM ai_memory WHERE user_id = ? ORDER BY id DESC LIMIT 15",
            (user_id,),
        ).fetchall()
    ]

    start_7d = (date.today() - timedelta(days=6)).isoformat()
    nutr_7d_rows = conn.execute(
        """
        SELECT date,
               COALESCE(SUM(calories), 0) AS total_calories,
               COALESCE(SUM(protein_g), 0) AS total_protein_g
        FROM nutrition_entries
        WHERE user_id = ?
          AND status = 'eaten'
          AND date >= ?
          AND date <= ?
        GROUP BY date
        ORDER BY date ASC
        """,
        (user_id, start_7d, today),
    ).fetchall()
    logged_7d_rows = [
        r for r in nutr_7d_rows
        if float(r["total_calories"] or 0) > 0 or float(r["total_protein_g"] or 0) > 0
    ]
    days_logged_7d = len(logged_7d_rows)
    if days_logged_7d > 0:
        avg_7d_calories: float | None = round(
            sum(float(r["total_calories"] or 0) for r in logged_7d_rows) / days_logged_7d, 1
        )
        avg_7d_protein: float | None = round(
            sum(float(r["total_protein_g"] or 0) for r in logged_7d_rows) / days_logged_7d, 1
        )
    else:
        avg_7d_calories = None
        avg_7d_protein = None

    last_7d_nutrition = {
        "days_logged": days_logged_7d,
        "avg_calories": avg_7d_calories,
        "avg_protein_g": avg_7d_protein,
        "start_date": start_7d,
        "end_date": today,
    }

    start_14d = (date.today() - timedelta(days=13)).isoformat()
    freq_food_rows = conn.execute(
        """
        SELECT food_name, COUNT(*) AS cnt
        FROM nutrition_entries
        WHERE user_id = ?
          AND status = 'eaten'
          AND date >= ?
          AND date <= ?
          AND COALESCE(TRIM(food_name), '') != ''
        GROUP BY food_name
        ORDER BY cnt DESC, MAX(id) DESC
        LIMIT 6
        """,
        (user_id, start_14d, today),
    ).fetchall()
    frequent_foods = [
        str(r["food_name"]).strip()
        for r in freq_food_rows
        if (r["food_name"] or "").strip()
    ]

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
    rem_eaten = day_today["remaining"]
    rem_all = day_today["remaining_all"]
    m_today = day_today["metrics"]
    eaten_names = [
        f"[{e['meal_type']}] {e['food_name']} ({e['grams']:g}g, {round(e['calories'])} kcal)"
        for e in day_today["entries"]
        if e["status"] == "eaten"
    ]
    planned_names = [
        f"[{e['meal_type']}] {e['food_name']} ({e['grams']:g}g, {round(e['calories'])} kcal)"
        for e in day_today["entries"]
        if e["status"] == "planned"
    ]
    lines.append(
        f"BUGÜN ({today}): Yenilen={e_tot['calories']} kcal (P:{e_tot['protein_g']}g K:{e_tot['carbs_g']}g Y:{e_tot['fat_g']}g Sodyum:{e_tot['sodium_mg']}mg) | "
        f"Planlı={p_tot['calories']} kcal | Kalan(yenilene göre)={rem_eaten['calories']} kcal (P:{rem_eaten['protein_g']}g) | "
        f"Plan dahil kalan={rem_all['calories']} kcal | "
        f"Su:{m_today['water_ml']}ml, Adım:{m_today['steps']}, Uyku:{m_today['sleep_hours'] or '-'}s, Tuz:{m_today['salt_level']}."
    )
    if eaten_names:
        lines.append("  Bugün yenilenler: " + ", ".join(eaten_names[:8]))
    if planned_names:
        lines.append("  Bugün planlı (henüz yenmedi): " + ", ".join(planned_names[:8]))

    y_tot = day_yesterday["totals_eaten"]
    y_plan = day_yesterday["totals_planned"]
    y_m = day_yesterday["metrics"]
    y_eaten = [
        f"[{e['meal_type']}] {e['food_name']} ({e['grams']:g}g, {round(e['calories'])} kcal)"
        for e in day_yesterday["entries"]
        if e["status"] == "eaten"
    ]
    has_y_metrics = any(
        [
            y_m["water_ml"] > 0,
            y_m["steps"] > 0,
            y_m["sleep_hours"] is not None,
            y_m["salt_level"] != "normal",
        ]
    )
    if y_tot["calories"] > 0 or y_plan["calories"] > 0 or has_y_metrics:
        y_diff = round(y_tot["calories"] - profile["target_calories"])
        y_line = (
            f"DÜN ({yesterday}): Yenilen={y_tot['calories']} kcal (hedefe göre {y_diff:+d} kcal, "
            f"P:{y_tot['protein_g']}g, K:{y_tot['carbs_g']}g, Y:{y_tot['fat_g']}g, Sodyum:{y_tot['sodium_mg']}mg)"
        )
        if y_plan["calories"] > 0:
            y_line += f" | İşaretlenmemiş planlı={y_plan['calories']} kcal"
        if has_y_metrics:
            y_line += (
                f" | Metrikler: Su {y_m['water_ml']}ml, Adım {y_m['steps']}, "
                f"Uyku {y_m['sleep_hours'] or '-'}s, Tuz {y_m['salt_level']}"
            )
        lines.append(y_line + ".")
        if y_eaten:
            lines.append("  Dün yenilenler: " + ", ".join(y_eaten[:8]))

    if days_logged_7d > 0 and avg_7d_calories is not None and avg_7d_protein is not None:
        cal_diff_7d = round(avg_7d_calories - profile["target_calories"])
        lines.append(
            f"SON 7 GÜN BESLENME ORTALAMASI ({days_logged_7d}/7 gün kayıtlı): "
            f"Ortalama Kalori={avg_7d_calories:.0f} kcal/gün (hedefe göre {cal_diff_7d:+d} kcal), "
            f"Ortalama Protein={avg_7d_protein:.1f}g/gün (hedef: {profile['target_protein_g']}g)."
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

    if frequent_foods:
        lines.append(f"SIK YEDİĞİ BESİNLER (son 14 gün): {', '.join(frequent_foods)}.")

    if memories:
        mem_str = " | ".join(f"[{m['category']}] {m['fact']}" for m in memories[:12])
        lines.append(f"KALICI HAFIZA (Kullanıcı hakkında hatırladıkların): {mem_str}")

    try:
        from app.services.supplement_service import get_ai_supplements_context_line

        supp_line = get_ai_supplements_context_line(conn, user_id, today)
        if supp_line:
            lines.append(supp_line)
    except Exception:
        pass

    return {
        "profile": profile,
        "today": day_today,
        "yesterday": day_yesterday,
        "last_7d_nutrition": last_7d_nutrition,
        "frequent_foods": frequent_foods,
        "weight": weight,
        "recent_workouts": recent_workouts,
        "focused_workout": focused_workout,
        "memories": memories,
        "context_text": "\n".join(lines),
    }


def _clean_declarative_snippet(msg: str) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", msg.strip()) if s.strip()]
    declarative = [s for s in sentences if not s.endswith("?")]
    chosen = " ".join(declarative) if declarative else msg.strip().rstrip("?")
    return chosen[:150].strip()


_MEMORY_RULES: list[tuple[str, str, str]] = [
    (
        r"(sabah.*ac.*kardiyo|ac karnina.*kardiyo|sabah.*yuruyus).*(seviyorum|yapiyorum|tercih|iyi geliyor)",
        "aliskanlik",
        "Sabah aç karnına kardiyo/yürüyüş yapmayı seviyor ve tercih ediyor.",
    ),
    (
        r"(su tutumu|odem).*(hassas|cok tutuyorum|hemen sisiyorum|tarti.*artiyor)",
        "fizyoloji",
        "Su tutumu ve ödem dalgalanmalarına karşı hassas; tartı sıçramalarında glikojen/sodyum hatırlatması faydalı.",
    ),
    (
        r"(laktoz|sut|peynir).*(dokunuyor|hassas|sisiriyor|gaz yapiyor)",
        "beslenme",
        "Süt ürünleri/laktoza hassasiyeti var; laktozsuz veya alternatif protein seçenekleri öncelenmeli.",
    ),
    (
        r"(tatli krizi|gece.*acikiyorum|gece.*tatli|aksam.*aclik)",
        "beslenme",
        "Akşam/gece saatlerinde tatlı veya açlık krizi yaşayabiliyor; yüksek hacimli düşük kalorili çözümler önemli.",
    ),
    (
        r"(aralikli oruc|\bif\b|16\s*[:/]\s*8|kahvalti.*(sevmiyorum|yapmiyorum|atliyorum))",
        "aliskanlik",
        "Kahvaltıyı atlama / 16:8 aralıklı oruç düzenini tercih ediyor.",
    ),
    (
        r"(ogrenciyim|butce|ekonomik|bim|a101).*(aliyorum|besleniyorum|tercih|alisveris)",
        "beslenme",
        "Bütçe dostu BİM/A101 market ağırlıklı ekonomik sporcu beslenmesini tercih ediyor.",
    ),
    (r"(ppl|push pull|ust alt|upper lower|full body|bro split).*(yapiyorum|calisiyorum|program)", "rutin", ""),
    (r"(alerji|vejetaryen|vegan|glute?n)", "saglik", ""),
    (r"(diz|bel|omuz|omz|dirsek|bilek|karin|karn|boyun|boyn)\w*.*(agri|sakat|zorlan|aciyor)", "saglik", ""),
    (
        r"(bugun|dun|gece|az once).*(lahmacun|baklava|pizza|burger|doner|iskender|kebap|cips|cikolata|kacamak|kunefe).*(yedim|kacirdim|bozdum|dayanamadim)",
        "beslenme_olayi",
        "",
    ),
    (
        r"(bugun|dun|gece).*(dayanamadim).*(lahmacun|baklava|pizza|burger|doner|iskender|kebap|cips|cikolata|tatli|kunefe)",
        "beslenme_olayi",
        "",
    ),
    (r"(saat\s*\d{1,2}(:\d{2})?.*(antrenman|spor|salon)|aksam.*spor.*yapiyorum|sabah.*spor.*yapiyorum)", "rutin", ""),
    (r"(pirinc|tavuk|patates|yulaf|lor).*(sevmiyorum|yiyemiyorum|biktim|bayiliyorum)", "tercih", ""),
]


def extract_and_save_memories(conn: Any, user_id: int, user_message: str) -> list[str]:
    """Extract durable personal facts from user's message and persist strictly for user_id."""
    msg = user_message.strip()
    if len(msg) < 12:
        return []

    decl = _clean_declarative_snippet(msg)
    norm = normalize_tr(msg)
    decl_norm = normalize_tr(decl)

    existing_norms = [
        normalize_tr(r["fact"])
        for r in conn.execute("SELECT fact FROM ai_memory WHERE user_id = ?", (user_id,)).fetchall()
    ]

    candidates: list[tuple[str, str]] = []
    for pattern, category, fixed_fact in _MEMORY_RULES:
        if re.search(pattern, norm):
            if fixed_fact:
                candidates.append((category, fixed_fact))
            else:
                if msg.endswith("?") and decl_norm == normalize_tr(msg.rstrip("?")) and category not in (
                    "beslenme_olayi",
                    "saglik",
                ):
                    continue
                snippet = decl
                if category == "beslenme_olayi":
                    snippet = f"({today_iso()}) {snippet}"
                elif category == "saglik":
                    snippet = f"Fiziksel not: {snippet}"
                candidates.append((category, snippet))

    if re.search(r"\b(unutma|hatirla|aklinda tut|not al)\b", norm):
        candidates.append(("kullanici_notu", decl[:170]))

    saved: list[str] = []
    now = now_iso()
    for cat, fact in candidates[:3]:
        f_norm = normalize_tr(fact)
        if len(f_norm) < 8:
            continue
        if any(f_norm in ex or ex in f_norm for ex in existing_norms if len(ex) >= 10):
            continue
        conn.execute(
            "INSERT INTO ai_memory (user_id, category, fact, source, created_at) VALUES (?, ?, ?, 'auto', ?)",
            (user_id, cat, fact, now),
        )
        existing_norms.append(f_norm)
        saved.append(fact)
    return saved


def _call_openai_style_cloud_provider(
    provider_name: str,
    endpoint_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temp: float,
    num_predict: int,
    timeout: float,
) -> tuple[str | None, str | None]:
    """Call an OpenAI-compatible cloud endpoint (Groq / OpenRouter). Returns (text, error_reason)."""
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                endpoint_url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temp,
                    "max_tokens": num_predict,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or [{}]
            text = (choices[0].get("message", {}).get("content") or "").strip()
            if text:
                return text, None
            return None, f"{provider_name} boş yanıt döndü ({model})."
    except httpx.TimeoutException:
        return None, f"{provider_name} zaman aşımı ({timeout:.0f}s)."
    except httpx.HTTPStatusError as exc:
        return None, f"{provider_name} HTTP {exc.response.status_code}."
    except Exception as exc:
        return None, f"{provider_name} bağlantı hatası ({type(exc).__name__})."


def _call_gemini_cloud_provider(
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temp: float,
    num_predict: int,
    timeout: float,
) -> tuple[str | None, str | None]:
    """Call Google Gemini generateContent endpoint. Returns (text, error_reason)."""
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
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            cands = data.get("candidates") or []
            if cands:
                parts = cands[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text, None
            return None, f"Gemini boş yanıt döndü ({model})."
    except httpx.TimeoutException:
        return None, f"Gemini zaman aşımı ({timeout:.0f}s)."
    except httpx.HTTPStatusError as exc:
        return None, f"Gemini HTTP {exc.response.status_code}."
    except Exception as exc:
        return None, f"Gemini bağlantı hatası ({type(exc).__name__})."


def _call_cloud_fallback_router(
    settings: dict[str, Any],
    messages: list[dict[str, str]],
    temp: float,
    num_predict: int,
    timeout: float,
) -> tuple[str | None, str, str | None]:
    """Try configured cloud AI providers sequentially: Groq -> Gemini -> OpenRouter."""
    provider = (settings.get("provider") or "gemini").strip().lower()
    settings_api_key = (settings.get("api_key") or "").strip()
    settings_api_model = (settings.get("api_model") or "").strip()
    cloud_timeout = min(float(timeout), CLOUD_PROVIDER_TIMEOUT_S)
    effective_num_predict = max(int(num_predict), CLOUD_MIN_MAX_TOKENS)

    groq_key = settings_api_key if (provider == "groq" and settings_api_key) else get_env_groq_key()
    groq_model = settings_api_model if (provider == "groq" and settings_api_model) else get_env_groq_model()

    gemini_key = settings_api_key if (provider == "gemini" and settings_api_key) else get_env_gemini_key()
    gemini_model = settings_api_model if (provider == "gemini" and settings_api_model) else get_env_gemini_model()

    openrouter_key = (
        settings_api_key if (provider == "openrouter" and settings_api_key) else get_env_openrouter_key()
    )
    openrouter_model = (
        settings_api_model if (provider == "openrouter" and settings_api_model) else get_env_openrouter_model()
    )

    candidates: list[tuple[str, str, str]] = []
    if groq_key:
        candidates.append(("groq", groq_key, groq_model or DEFAULT_GROQ_MODEL))
    if gemini_key:
        candidates.append(("gemini", gemini_key, gemini_model or DEFAULT_GEMINI_MODEL))
    if openrouter_key:
        candidates.append(("openrouter", openrouter_key, openrouter_model or DEFAULT_OPENROUTER_MODEL))

    if not candidates:
        reason = "Bulut AI API anahtarı tanımlı değil (GROQ/GEMINI/OPENROUTER)."
        logger.warning(reason)
        return None, "offline-rag", reason

    errors: list[str] = []
    for idx, (prov_name, api_key, model_name) in enumerate(candidates):
        if prov_name == "groq":
            text, err = _call_openai_style_cloud_provider(
                provider_name="Groq",
                endpoint_url="https://api.groq.com/openai/v1/chat/completions",
                api_key=api_key,
                model=model_name,
                messages=messages,
                temp=temp,
                num_predict=effective_num_predict,
                timeout=cloud_timeout,
            )
        elif prov_name == "gemini":
            text, err = _call_gemini_cloud_provider(
                api_key=api_key,
                model=model_name,
                messages=messages,
                temp=temp,
                num_predict=effective_num_predict,
                timeout=cloud_timeout,
            )
        else:
            text, err = _call_openai_style_cloud_provider(
                provider_name="OpenRouter",
                endpoint_url="https://openrouter.ai/api/v1/chat/completions",
                api_key=api_key,
                model=model_name,
                messages=messages,
                temp=temp,
                num_predict=effective_num_predict,
                timeout=cloud_timeout,
            )

        if text:
            logger.info("Bulut AI yanıtı alındı: provider=%s model=%s", prov_name, model_name)
            return text, f"{prov_name}/{model_name}", None

        err_msg = err or f"{prov_name} yanıt üretemedi."
        errors.append(err_msg)
        has_next = idx + 1 < len(candidates)
        if has_next:
            next_prov = candidates[idx + 1][0]
            logger.warning(
                "Bulut AI sağlayıcı başarısız (%s -> %s): %s — sıradaki sağlayıcıya geçiliyor (%s).",
                prov_name,
                model_name,
                err_msg,
                next_prov,
            )
        else:
            logger.warning(
                "Bulut AI sağlayıcı başarısız (%s -> %s): %s — başka bulut sağlayıcı kalmadı.",
                prov_name,
                model_name,
                err_msg,
            )

    return None, "offline-rag", " | ".join(errors)


def _resolve_temperature(
    provider: str,
    settings: dict[str, Any],
    temperature_override: float | None = None,
) -> float:
    """Resolve effective temperature: cloud providers default to 0.60 unless admin sets a custom value."""
    if temperature_override is not None:
        return float(temperature_override)
    raw_temp = settings.get("temperature")
    if provider in CLOUD_FALLBACK_PROVIDERS:
        if raw_temp is None:
            return DEFAULT_CLOUD_TEMPERATURE
        f_temp = float(raw_temp)
        if abs(f_temp - DEFAULT_TEMPERATURE) < 1e-6:
            return DEFAULT_CLOUD_TEMPERATURE
        return f_temp
    return float(raw_temp) if raw_temp is not None else DEFAULT_TEMPERATURE


def _call_llm(
    settings: dict[str, Any],
    messages: list[dict[str, str]],
    timeout: float = 90.0,
    max_tokens: int | None = None,
    temperature_override: float | None = None,
) -> tuple[str | None, str, str | None]:
    """Call configured provider (ollama / openai_compat / cloud fallback router)."""
    provider = (settings.get("provider") or "ollama").strip().lower()
    temp = _resolve_temperature(provider, settings, temperature_override=temperature_override)
    if provider in CLOUD_FALLBACK_PROVIDERS:
        base_predict = int(max_tokens) if max_tokens is not None else CLOUD_MIN_MAX_TOKENS
        num_predict = max(base_predict, CLOUD_MIN_MAX_TOKENS)
    else:
        num_predict = int(max_tokens) if max_tokens is not None else 800

    if provider == "ollama":
        base = (settings.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        model = settings.get("ollama_model") or DEFAULT_OLLAMA_MODEL
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{base}/api/chat",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": False,
                        "keep_alive": "2m",
                        "options": {
                            "temperature": temp,
                            "num_ctx": 8192,
                            "num_predict": num_predict,
                        },
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = (data.get("message", {}).get("content") or "").strip()
                if text:
                    return text, f"ollama/{model}", None
                reason = f"Ollama boş yanıt döndü ({model})."
                logger.warning(reason)
                return None, "offline-rag", reason
        except httpx.TimeoutException:
            reason = f"Ollama zaman aşımı ({timeout:.0f}s, {model})."
            logger.warning(reason)
            return None, "offline-rag", reason
        except httpx.HTTPStatusError as exc:
            reason = f"Ollama HTTP {exc.response.status_code} ({model})."
            logger.warning(reason)
            return None, "offline-rag", reason
        except Exception as exc:
            reason = f"Ollama bağlantı hatası ({type(exc).__name__})."
            logger.warning("%s: %s", reason, exc)
            return None, "offline-rag", reason

    elif provider == "openai_compat":
        base = (settings.get("api_base_url") or "https://api.openai.com/v1").rstrip("/")
        key = (settings.get("api_key") or "").strip()
        model = settings.get("api_model") or DEFAULT_OPENAI_MODEL
        if not key:
            reason = "OpenAI-uyumlu API anahtarı tanımlı değil."
            logger.warning(reason)
            return None, "offline-rag", reason
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={"model": model, "messages": messages, "temperature": temp, "max_tokens": num_predict},
                )
                resp.raise_for_status()
                data = resp.json()
                text = (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                if text:
                    return text, f"openai_compat/{model}", None
                reason = f"OpenAI-uyumlu API boş yanıt döndü ({model})."
                logger.warning(reason)
                return None, "offline-rag", reason
        except httpx.TimeoutException:
            reason = f"OpenAI-uyumlu API zaman aşımı ({timeout:.0f}s)."
            logger.warning(reason)
            return None, "offline-rag", reason
        except httpx.HTTPStatusError as exc:
            reason = f"OpenAI-uyumlu API HTTP {exc.response.status_code}."
            logger.warning(reason)
            return None, "offline-rag", reason
        except Exception as exc:
            reason = f"OpenAI-uyumlu API hatası ({type(exc).__name__})."
            logger.warning("%s: %s", reason, exc)
            return None, "offline-rag", reason

    elif provider in CLOUD_FALLBACK_PROVIDERS:
        return _call_cloud_fallback_router(
            settings=settings,
            messages=messages,
            temp=temp,
            num_predict=num_predict,
            timeout=timeout,
        )

    return None, "offline-rag", f"Desteklenmeyen sağlayıcı: {provider}"


def _call_llm_safe(
    settings: dict[str, Any],
    messages: list[dict[str, str]],
    timeout: float = 90.0,
    max_tokens: int = 800,
) -> tuple[str | None, str, str | None]:
    """Call _call_llm with CJK cross-lingual leak guard (1 retry at temp=0.2, else clean fallback)."""
    res = _call_llm(settings, messages, timeout=timeout, max_tokens=max_tokens)
    if len(res) == 2:
        text, model_used = res  # type: ignore[misc]
        fallback_reason = None if text else "llm_unavailable"
    else:
        text, model_used, fallback_reason = res

    if text and _contains_cjk(text):
        logger.warning("CJK leakage detected from %s; retrying at temperature=0.2", model_used)
        guarded_messages = list(messages) + [
            {
                "role": "system",
                "content": "UYARI: Önceki yanıtta Türkçe dışı/Çince karakterler tespit edildi. YALNIZCA saf ve düzgün Türkçe Latin alfabesiyle yanıt ver.",
            }
        ]
        retry_res = _call_llm(
            settings,
            guarded_messages,
            timeout=timeout,
            max_tokens=max_tokens,
            temperature_override=0.2,
        )
        if len(retry_res) == 2:
            r_text, r_model = retry_res  # type: ignore[misc]
            r_reason = None
        else:
            r_text, r_model, r_reason = retry_res

        if r_text and not _contains_cjk(r_text):
            return r_text, r_model, None
        return None, "offline-rag", r_reason or "Dil güvenlik filtresi (CJK) devreye girdi."

    return text, model_used, fallback_reason


def _build_offline_coach_reply(
    user_message: str,
    live_ctx: dict[str, Any],
    rag_docs: list[dict[str, Any]],
    coach_refs: list[dict[str, Any]],
    web_sources: list[dict[str, Any]],
    tone: str,
) -> str:
    profile = live_ctx["profile"]
    name = profile["name"]
    today_rem = live_ctx["today"]["remaining"]
    today_eaten = live_ctx["today"]["totals_eaten"]
    yest_eaten = live_ctx["yesterday"]["totals_eaten"]
    weight = live_ctx["weight"]

    if tone == "samimi":
        opener = f"Dostum {name}, soruna hem senin güncel rakamların hem de fizyoloji verileriyle net bir cevap vereyim:"
        closer = "İstersen bunu bugünkü planına göre tek tek gramajına kadar da ayarlayalım!"
    elif tone == "akademik":
        opener = f"{name}, mevcut biyometrik ve beslenme verilerin ile kanıta dayalı spor fizyolojisi çerçevesinde değerlendirme:"
        closer = "Daha spesifik makro veya antrenman parametresi paylaşmak istersen detaya inebiliriz."
    else:
        opener = f"Merhaba {name}, güncel verilerin ve bilimsel bilgiler ışığında cevabım:"
        closer = "Başka bir detay veya alternatif plan istersen hemen yazabilirsin."

    sections: list[str] = [opener]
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

    if rag_docs:
        rag_bullets = [
            f"- **{doc['title']}:** {doc['summary']}\n  {doc['content'][:320]}..."
            for doc in rag_docs[:2]
        ]
        sections.append("**Fizyoloji & Bilimsel Çerçeve:**\n" + "\n".join(rag_bullets))

    if coach_refs:
        coach_bullets = [
            f"- **{c['coach_name']}** ({c['stance']}): {c['summary']}"
            for c in coach_refs[:3]
        ]
        sections.append("**Türk Sporcu / Koç Ekollerinden Bakış:**\n" + "\n".join(coach_bullets))

    if web_sources:
        web_bullets = [
            f"- [{w['source']}] **{w['title']}**: {w['snippet']}"
            for w in web_sources[:3]
        ]
        sections.append("**Güncel Makale / Web Bulguları:**\n" + "\n".join(web_bullets))

    sections.append(closer)
    return "\n\n".join(sections)


def get_positive_few_shot_examples(
    conn: Any, user_id: int, limit: int = 3
) -> list[dict[str, str]]:
    """Fetch up to `limit` positive (rating=1) Q&A pairs for user_id as dynamic few-shot examples."""
    if limit <= 0:
        return []
    fetch_limit = max(limit * 3, 9)
    rows = conn.execute(
        """
        SELECT cm.id AS assistant_msg_id,
               cm.session_id,
               cm.content AS assistant_content,
               lf.ideal_response,
               lf.created_at AS feedback_created_at
        FROM lora_feedback lf
        JOIN chat_messages cm ON cm.id = lf.message_id
        JOIN chat_sessions cs ON cs.id = cm.session_id
        WHERE cs.user_id = ?
          AND cm.role = 'assistant'
          AND lf.rating = 1
        ORDER BY
            CASE WHEN TRIM(COALESCE(lf.ideal_response, '')) != '' THEN 0 ELSE 1 END ASC,
            lf.created_at DESC,
            lf.id DESC
        LIMIT ?
        """,
        (user_id, fetch_limit),
    ).fetchall()

    examples: list[dict[str, str]] = []
    for r in rows:
        prev = conn.execute(
            """
            SELECT role, content FROM chat_messages
            WHERE session_id = ? AND id < ?
            ORDER BY id DESC LIMIT 1
            """,
            (r["session_id"], r["assistant_msg_id"]),
        ).fetchone()
        if prev is None or prev["role"] != "user":
            continue
        user_q = (prev["content"] or "").strip()
        ideal = (r["ideal_response"] or "").strip()
        answer = ideal if ideal else (r["assistant_content"] or "").strip()
        if not user_q or not answer:
            continue
        examples.append({"user": user_q[:500], "assistant": answer[:900]})
        if len(examples) >= limit:
            break
    return examples


_COACH_NAME_PHRASES: tuple[str, ...] = (
    "agirsaglam",
    "furkan kaya",
    "ege fitness",
    "guray aydin",
    "dr guray",
    "berkay turkkan",
    "savas cebeci",
    "gokalaf",
    "serdar aktolga",
    "tuna tavus",
    "cenk kocak",
    "baris okan",
    "belovacikli",
    "sahan yagci",
    "sahan aydin",
    "tunahan guler",
)

_COACH_EXPLICIT_RE = re.compile(
    r"\b("
    r"koc|koclar|koclarin|kocun|influencer|felsefe|felsefesi|ekol|ekolu|ekoller|"
    r"gorus|gorusu|gorusleri|karsilastir|karsilastirma|"
    r"guray|berkay|cebeci|aktolga|kocak|tunahan"
    r")\b"
)

_COACH_OPINION_PHRASES: tuple[str, ...] = (
    "kim ne diyor",
    "ne diyor",
    "hakkinda ne",
)

NATURAL_NON_CONDITIONING_RULE = (
    "DOĞALLIK & ŞARTLANMAMA KURALI: Aşağıdaki bilimsel bilgi bankası (RAG) yalnızca arka plan referansıdır. "
    "Kullanıcı açıkça bilimsel mekanizma, makale veya çalışma sormadıkça literatür/ISSN/çalışma adı dökme. "
    "Kullanıcı özellikle sormadıkça hiçbir koç veya influencer adı anma. "
    "Her cevaba robotik şablon başlıklar ya da zorunlu kreatin/su/koç hatırlatmaları ekleme; "
    "insan gibi doğal, doğrudan soruya odaklı ve pratik konuş."
)

MEAL_SUGGESTION_RULE = (
    "ÖĞÜN ÖNERİSİ KURALI: Kullanıcı yemek veya öğün önerisi istediğinde sadece 'tavuk göğsü + pilav' klişesine saplanma. "
    "Kullanıcının kalan kalori ve P/K/Y makrolarına uyan, Türkiye'de kolay bulunan, lezzetli ve çeşitli 3 farklı pratik alternatif sun: "
    "(1) Evde hızlı (10 dk), (2) Dışarıdan / esnaf lokantası / marketten pratik, (3) Alternatif / hafif seçenek. "
    "Her seçenekte net gramaj veya porsiyon ile yaklaşık kcal ve P/K/Y dağılımını yaz."
)


def _should_include_coach_refs(message_text: str) -> bool:
    """Return True ONLY when user explicitly mentions a coach/influencer or asks for coach opinions."""
    q = normalize_tr(message_text or "")
    if not q:
        return False
    if any(p in q for p in _COACH_NAME_PHRASES):
        return True
    if any(p in q for p in _COACH_OPINION_PHRASES):
        return True
    if _COACH_EXPLICIT_RE.search(q):
        return True
    return False


def _compose_system_prompt(
    live_ctx: dict[str, Any],
    settings: dict[str, Any],
    rag_docs: list[dict[str, Any]],
    coach_refs: list[dict[str, Any]],
    web_sources: list[dict[str, Any]],
    context_mode: str,
    few_shot_examples: list[dict[str, str]] | None = None,
) -> str:
    tone = settings.get("tone") or "samimi"
    tone_instr = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["samimi"])
    persona_extra = (settings.get("coach_persona_notes") or "").strip()
    user_name = live_ctx["profile"].get("name") or "Kullanıcı"

    parts = [
        f"Sen {user_name} için kişisel yapay zeka beslenme, kilo yönetimi, antrenman ve insan fizyolojisi koçusun.",
        STRICT_LANGUAGE_RULE,
        (
            "Soru basit veya tek bir rakamla çözülebiliyorsa kısa ve öz; fizyoloji, beslenme stratejisi "
            "veya antrenman planlaması gibi kapsamlı konularda ise detaylı, yapılandırılmış ve somut "
            "açıklamalarla cevap ver. Tüm cümleleri her zaman eksiksiz ve tam bitir."
        ),
        tone_instr,
        NATURAL_NON_CONDITIONING_RULE,
        MEAL_SUGGESTION_RULE,
    ]
    if persona_extra:
        parts.append(f"EK KİŞİLİK NOTU: {persona_extra}")
    if context_mode != "general":
        parts.append(f"AKTİF BAĞLAM MODU: {context_mode}")

    parts.append("=== KULLANICININ CANLI VERİLERİ ===\n" + live_ctx["context_text"])

    if rag_docs:
        rag_text = "\n\n".join(
            f"[{d['title']} | Kaynak: {d['source_ref']}]\nÖzet: {d['summary']}\nDetay: {d['content'][:1500]}"
            for d in rag_docs[:3]
        )
        parts.append("=== BİLİMSEL FİZYOLOJİ BİLGİ BANKASI (RAG) ===\n" + rag_text)

    if coach_refs:
        coach_text = "\n".join(
            f"- {c['coach_name']} ({c['school']} | {c['stance']}): {c['summary']} {c['detail'][:600]}"
            for c in coach_refs[:3]
        )
        parts.append("=== İLGİLİ TÜRK SPORCU & KOÇ GÖRÜŞLERİ ===\n" + coach_text)

    if web_sources:
        web_text = "\n".join(
            f"- [{w['source']}] {w['title']}: {w['snippet'][:200]}"
            for w in web_sources[:3]
        )
        parts.append("=== CANLI WEB / PUBMED MAKALE SONUÇLARI ===\n" + web_text)

    if few_shot_examples:
        ex_blocks = [
            f"Örnek {idx}:\nKullanıcı: {ex['user']}\nİdeal Koç Yanıtı: {ex['assistant']}"
            for idx, ex in enumerate(few_shot_examples[:3], start=1)
        ]
        parts.append("=== Örnek İdeal Yanıt Tarzı ===\n" + "\n\n".join(ex_blocks))

    return "\n\n".join(parts)


def create_chat_session(conn: Any, user_id: int, title: str | None = None) -> dict[str, Any]:
    now = now_iso()
    clean_title = (title or "Yeni Koç Sohbeti").strip()[:80]
    cur = conn.execute(
        "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (user_id, clean_title, now, now),
    )
    row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_chat_sessions(conn: Any, user_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT cs.*, COUNT(cm.id) AS message_count
        FROM chat_sessions cs
        LEFT JOIN chat_messages cm ON cm.session_id = cs.id
        WHERE cs.user_id = ?
        GROUP BY cs.id
        ORDER BY cs.updated_at DESC, cs.id DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _format_message_row(r: Any) -> dict[str, Any]:
    keys = r.keys()
    fb = r["fallback_reason"] if "fallback_reason" in keys else ""
    return {
        "id": r["id"],
        "session_id": r["session_id"],
        "role": r["role"],
        "content": r["content"],
        "created_at": r["created_at"],
        "model_used": r["model_used"] or "",
        "fallback_reason": fb or None,
        "rag_sources": json.loads(r["rag_sources_json"] or "[]"),
        "coach_refs": json.loads(r["coach_refs_json"] or "[]"),
        "web_sources": json.loads(r["web_sources_json"] or "[]"),
        "memory_updates": json.loads(r["memory_updates_json"] or "[]"),
        "rating": r["rating"] if "rating" in keys else None,
    }


def get_session_messages(conn: Any, user_id: int, session_id: int) -> list[dict[str, Any]]:
    sess = conn.execute(
        "SELECT id FROM chat_sessions WHERE id = ? AND user_id = ?",
        (session_id, user_id),
    ).fetchone()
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


def send_chat_message(user: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Execute chat turn in 3 lock-free phases, strictly isolated to user['id'] with quota enforcement."""
    user_id = int(user["id"])
    session_id = payload.get("session_id")
    message_text = payload["message"].strip()
    use_web = bool(payload.get("use_web_search", False))
    context_mode = payload.get("context_mode") or "general"
    workout_id = payload.get("workout_id")

    # ---------- PHASE 1: Atomic quota reservation + short DB write/read transaction ----------
    with get_conn() as conn:
        usage_log_id, _ = reserve_ai_usage_slot(conn, user, endpoint="chat", raise_on_limit=True)

        auto_title = message_text[:48] + ("..." if len(message_text) > 48 else "")
        if session_id is None:
            sess = create_chat_session(conn, user_id, auto_title)
            session_id = sess["id"]
        else:
            existing = conn.execute(
                "SELECT id, title FROM chat_sessions WHERE id = ? AND user_id = ?",
                (session_id, user_id),
            ).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail=f"Sohbet oturumu bulunamadı (id={session_id}).")
            prior_cnt = conn.execute(
                "SELECT COUNT(*) FROM chat_messages WHERE session_id = ?", (session_id,)
            ).fetchone()[0]
            if prior_cnt == 0 and existing["title"] in ("Yeni Sohbet", "Yeni Koç Sohbeti"):
                conn.execute(
                    "UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                    (auto_title, now_iso(), session_id),
                )

        settings = get_merged_runtime_settings(conn, user_id)
        now = now_iso()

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
        user_msg_dict = _format_message_row(user_msg_row)

        memory_updates = extract_and_save_memories(conn, user_id, message_text)
        rag_docs = search_knowledge(conn, message_text, limit=3)
        coach_refs = (
            find_relevant_coach_refs(conn, message_text, limit=3)
            if _should_include_coach_refs(message_text)
            else []
        )
        live_ctx = build_live_user_context(conn, user_id, workout_id=workout_id)
        few_shot_examples = get_positive_few_shot_examples(conn, user_id, limit=3)

        history_rows = conn.execute(
            """
            SELECT role, content FROM chat_messages
            WHERE session_id = ? AND id < ?
            ORDER BY id DESC LIMIT 10
            """,
            (session_id, user_msg_dict["id"]),
        ).fetchall()
        history_items = [
            {"role": hr["role"], "content": (hr["content"] or "")[:1200]}
            for hr in reversed(history_rows)
        ]

    # ---------- PHASE 2: Lock-free Web Search + LLM ----------
    web_sources: list[dict[str, Any]] = []
    web_error: str | None = None
    try:
        if use_web or (settings.get("enable_auto_web_search") and len(rag_docs) < 2):
            web_sources, web_error = search_live_sources_with_meta(message_text, max_total=4)

        system_prompt = _compose_system_prompt(
            live_ctx=live_ctx,
            settings=settings,
            rag_docs=rag_docs,
            coach_refs=coach_refs,
            web_sources=web_sources,
            context_mode=context_mode,
            few_shot_examples=few_shot_examples,
        )

        llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        llm_messages.extend(history_items)
        llm_messages.append({"role": "user", "content": message_text})

        chat_max_tokens = (
            1600
            if (settings.get("provider") or "").strip().lower() in CLOUD_FALLBACK_PROVIDERS
            else 800
        )
        reply_text, model_used, fallback_reason = _call_llm_safe(
            settings, llm_messages, timeout=90.0, max_tokens=chat_max_tokens
        )
    except Exception:
        with get_conn() as conn:
            finalize_ai_usage_slot(conn, usage_log_id, None)
        raise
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
        fallback_reason = fallback_reason or "Yerel/API LLM erişilemedi."

    rag_meta = [
        {"id": d["id"], "title": d["title"], "category": d["category"], "source_ref": d["source_ref"]}
        for d in rag_docs
    ]
    coach_meta = [
        {"coach_id": c["coach_id"], "coach_name": c["coach_name"], "topic": c["topic"], "stance": c["stance"]}
        for c in coach_refs
    ]

    # ---------- PHASE 3: Short DB commit ----------
    now_a = now_iso()
    with get_conn() as conn:
        cur_a = conn.execute(
            """
            INSERT INTO chat_messages (
                session_id, role, content, model_used, fallback_reason,
                rag_sources_json, coach_refs_json, web_sources_json,
                memory_updates_json, context_snapshot, created_at
            ) VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                reply_text,
                model_used,
                fallback_reason or "",
                json.dumps(rag_meta, ensure_ascii=False),
                json.dumps(coach_meta, ensure_ascii=False),
                json.dumps(web_sources, ensure_ascii=False),
                json.dumps(memory_updates, ensure_ascii=False),
                live_ctx["context_text"][:2000],
                now_a,
            ),
        )
        conn.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (now_a, session_id))
        finalize_ai_usage_slot(conn, usage_log_id, model_used)
        assistant_msg_row = conn.execute(
            "SELECT * FROM chat_messages WHERE id = ?", (cur_a.lastrowid,)
        ).fetchone()
        assistant_msg_dict = _format_message_row(assistant_msg_row)

    result: dict[str, Any] = {
        "session_id": session_id,
        "user_message": user_msg_dict,
        "assistant_message": assistant_msg_dict,
    }
    if web_error:
        result["web_search_error"] = web_error
    return result


def generate_whatif_ai_comment_detached(
    settings_raw: dict[str, Any],
    profile: dict[str, Any],
    food_label: str,
    extra_macros: dict[str, float],
    overshoot_kcal: float,
    theoretical_fat_g: float,
    predicted_water_kg: float,
    rebalance_suggestions: list[dict[str, Any]],
    post_rebalance_remaining: dict[str, float],
) -> tuple[str | None, str, str | None]:
    """Lock-free LLM commentary for What-If screen."""
    if settings_raw["provider"] == "ollama":
        ok, _ = check_ollama_status(settings_raw["ollama_url"], timeout=1.2)
        if not ok:
            return None, "default-template", "Ollama çalışmıyor."

    rebal_str = (
        "; ".join(
            f"{s['food_name']}: {s['current_grams']:g}g → {s['suggested_grams']:g}g (-{s['saved_calories']:.0f} kcal)"
            for s in rebalance_suggestions[:3]
        )
        or "Planlı öğün değişikliği gerekmiyor/mevcut değil."
    )
    tone = settings_raw.get("tone") or "samimi"
    user_name = profile.get("name") or "Kullanıcı"
    system_prompt = (
        f"Sen {user_name} için kişisel spor beslenmesi ve insan fizyolojisi koçusun.\n"
        f"{STRICT_LANGUAGE_RULE}\n"
        f"{TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS['samimi'])}\n"
        "GÖREV: Aşağıdaki gerçek rakamları kullanarak 3–4 cümlede (en fazla 100 kelime, tüm cümleleri tam bitirerek) "
        "yargılamayan, net, panik önleyici koç yorumu yaz. Rakamları asla uydurma veya çarpıtma."
    )
    prompt = (
        f"Kullanıcı ({user_name}) bugün dışarıda/plansız olarak '{food_label}' "
        f"({extra_macros['calories']:.0f} kcal, P:{extra_macros['protein_g']}g, K:{extra_macros['carbs_g']}g, "
        f"Y:{extra_macros['fat_g']}g, Sodyum:{extra_macros['sodium_mg']:.0f}mg) yemeyi düşünüyor.\n"
        f"Aşım: {overshoot_kcal:.0f} kcal (teorik en fazla {theoretical_fat_g:.1f}g yağ), "
        f"beklenen geçici tartı/su artışı: +{predicted_water_kg:.2f} kg.\n"
        f"Önerilen planlı öğün dengelemesi: {rebal_str}.\n"
        f"Dengeleme sonrası kalan bütçe: {post_rebalance_remaining['calories']:.0f} kcal.\n"
        "Sadece bu verilere dayanarak kısa ve net Türkçe koç yorumunu yaz."
    )
    return _call_llm_safe(
        settings_raw,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        timeout=25.0,
        max_tokens=280,
    )


def analyze_workout_with_ai(user: dict[str, Any], workout_id: int) -> dict[str, Any]:
    """Lock-free, user-isolated physiological workout analysis with atomic daily quota enforcement."""
    user_id = int(user["id"])
    with get_conn() as conn:
        detail = get_workout_detail(conn, user_id, workout_id)
        usage_log_id, _ = reserve_ai_usage_slot(conn, user, endpoint="workout_analyze", raise_on_limit=True)
        settings = get_merged_runtime_settings(conn, user_id)
        profile = get_profile_dict(conn, user_id)
        rag_docs = search_knowledge(
            conn,
            "definasyonda guc kaybi antrenman oncesi karbonhidrat uyku glikojen kaldirac",
            limit=3,
        )

    pw = detail["pre_workout_nutrition"]
    comps = detail["comparisons"]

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

    factors: list[str] = []
    if pw["total_carbs_g"] < 60:
        factors.append(
            f"Antrenman öncesi karbonhidrat düşük ({pw['total_carbs_g']:.0f} g) → kas glikojeni ve set içi ATP yenilenmesi sınırlanmış olabilir."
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

    comp_summary = "\n".join(
        f"- {c['exercise_name']}: {c['sets_text']} (Top: {c['top_weight_kg']}kg, 1RM: {c['best_est_1rm']}kg, Hacim: {c['total_volume']}kg"
        + (f", 1h önce fark: {c['vs_1w_ago']['weight_diff_kg']:+g}kg / hacim {c['vs_1w_ago']['volume_diff_pct']:+g}%" if c["vs_1w_ago"] else "")
        + (f", 2h önce fark: {c['vs_2w_ago']['weight_diff_kg']:+g}kg / hacim {c['vs_2w_ago']['volume_diff_pct']:+g}%" if c["vs_2w_ago"] else "")
        + ")"
        for c in comps
    ) or "- Ağırlık seti kaydedilmedi (yalnızca kardiyo)."

    tone = settings.get("tone") or "samimi"
    user_name = profile.get("name") or "Kullanıcı"
    system_prompt = (
        f"Sen {user_name} için kişisel spor fizyolojisi, kuvvet antrenmanı ve beslenme koçusun.\n"
        f"{STRICT_LANGUAGE_RULE}\n"
        f"{TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS['samimi'])}\n"
        "GÖREV: Verilen antrenman setlerini, 1–2 haftalık karşılaştırmaları, antrenman öncesi beslenme yakıtını, "
        "uykuyu ve kalori açığını fizyolojik açıdan (glikojen, CNS, uyku, kaldıraç, elektrolit) net bir şekilde yorumla "
        "ve bir sonraki seans için 2–3 somut aksiyon yaz. Gerektiğinde fizyolojik mekanizmaları detaylı açıkla ve tüm cümleleri eksiksiz tam bitir."
    )

    prompt = (
        f"Antrenman Fizyoloji Analizi ({user_name}):\n"
        f"Antrenman: {detail['date']} {detail['start_time']} — {detail['title']} ({detail['duration_min']} dk, Enerji: {detail['energy_score'] or '-'}/5)\n"
        f"Antrenman Öncesi Yakıt: {pw['total_calories']} kcal (Karb: {pw['total_carbs_g']}g, Protein: {pw['total_protein_g']}g, Sodyum: {pw['total_sodium_mg']}mg)\n"
        f"Uyku: {pw['sleep_hours'] or 'girilmedi'} saat | Son 3g ort açık: {pw['last_3d_avg_deficit_kcal']} kcal | 14g kilo değişimi: {pw['weight_change_14d_kg']} kg\n"
        f"Hareketler ve 1-2 Haftalık Karşılaştırmalar:\n{comp_summary}\n"
        f"Tespit edilen sinyaller:\n" + "\n".join(f"- {f}" for f in factors)
    )

    try:
        workout_max_tokens = (
            1600
            if (settings.get("provider") or "").strip().lower() in CLOUD_FALLBACK_PROVIDERS
            else 800
        )
        llm_reply, model_used, fallback_reason = _call_llm_safe(
            settings,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            timeout=90.0,
            max_tokens=workout_max_tokens,
        )
    except Exception:
        with get_conn() as conn:
            finalize_ai_usage_slot(conn, usage_log_id, None)
        raise

    if not llm_reply:
        model_used = "offline-rag"

    with get_conn() as conn:
        finalize_ai_usage_slot(conn, usage_log_id, model_used)

    if not llm_reply:
        model_used = "offline-rag"
        fallback_reason = fallback_reason or "Yerel/API LLM erişilemedi."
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
        "fallback_reason": fallback_reason,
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


def export_lora_jsonl(conn: Any, user_id: int, include_unrated: bool = False) -> str:
    """Export clean OpenAI/ChatML SFT JSONL strictly scoped to user_id's own chats."""
    if include_unrated:
        filter_clause = "(lf.rating IS NULL OR lf.rating = 1 OR TRIM(COALESCE(lf.ideal_response, '')) != '')"
    else:
        filter_clause = "(lf.rating = 1 OR TRIM(COALESCE(lf.ideal_response, '')) != '')"

    rows = conn.execute(
        f"""
        SELECT cm.id, cm.session_id, cm.content AS assistant_content,
               cm.model_used, cm.context_snapshot, lf.rating, lf.ideal_response
        FROM chat_messages cm
        JOIN chat_sessions cs ON cs.id = cm.session_id
        LEFT JOIN lora_feedback lf ON lf.message_id = cm.id
        WHERE cs.user_id = ?
          AND cm.role = 'assistant'
          AND (cm.model_used != 'offline-rag' OR TRIM(COALESCE(lf.ideal_response, '')) != '')
          AND {filter_clause}
        ORDER BY cm.id ASC
        """,
        (user_id,),
    ).fetchall()

    lines: list[str] = []
    for r in rows:
        ideal = (r["ideal_response"] or "").strip()
        target_reply = ideal if ideal else r["assistant_content"]

        prior_rows = conn.execute(
            """
            SELECT role, content FROM chat_messages
            WHERE session_id = ? AND id < ?
            ORDER BY id DESC LIMIT 5
            """,
            (r["session_id"], r["id"]),
        ).fetchall()
        prior = list(reversed(prior_rows))
        if not prior or prior[-1]["role"] != "user":
            continue

        sys_prompt = (
            "Sen Kalori Takip kişisel fitness, beslenme ve insan fizyolojisi koçusun. "
            "Samimi, bilimsel, yargılamayan ve veri odaklı Türkçe cevaplar verirsin."
        )
        if r["context_snapshot"]:
            sys_prompt += "\n\nBağlam:\n" + r["context_snapshot"][:800]

        chat_messages = [{"role": "system", "content": sys_prompt}]
        for pr in prior:
            chat_messages.append({"role": pr["role"], "content": pr["content"]})
        chat_messages.append({"role": "assistant", "content": target_reply})

        lines.append(json.dumps({"messages": chat_messages}, ensure_ascii=False))

    content = "\n".join(lines) + ("\n" if lines else "")

    try:
        out_path = get_lora_export_path(user_id=user_id)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
    except OSError:
        pass

    return content
