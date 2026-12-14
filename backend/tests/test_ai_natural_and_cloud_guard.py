"""Tests for cloud Ollama guard, natural non-conditioned AI prompt, and coach_refs gating."""

from __future__ import annotations

from app.db import get_conn
from app.services.ai_coach import (
    _compose_system_prompt,
    _should_include_coach_refs,
    build_live_user_context,
    get_effective_server_ai_settings,
)
from app.services.auth_service import set_config_value
from app.utils import today_iso


def test_cloud_mode_breaks_ollama_trap_and_preserves_local(client, monkeypatch):
    """When cloud_mode=True and DB has provider='ollama', env cloud key auto-switches to cloud provider."""
    # Ensure DB explicitly has provider='ollama' and admin_ai_provider_explicit='1'
    with get_conn() as conn:
        conn.execute("UPDATE ai_settings SET provider = 'ollama', api_key = '', api_model = '' WHERE id = 1")
        set_config_value(conn, "admin_ai_provider_explicit", "1")

    # 1) Cloud mode (RENDER=true) + GEMINI_API_KEY -> auto-switch to gemini
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-cloud-key-123456")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)

    with get_conn() as conn:
        eff = get_effective_server_ai_settings(conn)
    assert eff["provider"] == "gemini"
    assert eff["api_key"] == "test-gem-cloud-key-123456"
    assert eff["api_model"]  # default gemini model populated

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert h["ai_provider"] == "gemini"
    assert h["ai_ready"] is True

    # 2) Cloud mode + AI_PROVIDER=groq + both keys -> prefers groq
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-cloud-key-123456")
    monkeypatch.setenv("AI_PROVIDER", "groq")
    with get_conn() as conn:
        eff_groq = get_effective_server_ai_settings(conn)
    assert eff_groq["provider"] == "groq"
    assert eff_groq["api_key"] == "test-groq-cloud-key-123456"

    # 3) Local PC (cloud_mode=False) -> stays ollama when explicitly configured
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    with get_conn() as conn:
        eff_local = get_effective_server_ai_settings(conn)
    assert eff_local["provider"] == "ollama"


def test_coach_refs_only_when_explicitly_asked(client):
    """Normal meal/chat messages must NOT inject coach_refs; explicit coach queries MUST inject them."""
    assert _should_include_coach_refs("akşam ne yiyeyim?") is False
    assert _should_include_coach_refs("bugün 550 kcal kaldı ne önerirsin") is False
    assert _should_include_coach_refs("kocaman bir tabak salata yedim") is False
    assert _should_include_coach_refs("sabah aç karnına kardiyo yaptım") is False

    assert _should_include_coach_refs("Ege Fitness ne diyor?") is True
    assert _should_include_coach_refs("Ağırsağlam protein hakkında ne diyor?") is True
    assert _should_include_coach_refs("Türk koçlar aç kardiyo konusunda ne diyor?") is True
    assert _should_include_coach_refs("Dr. Güray Aydın görüşü nedir?") is True

    # End-to-end chat send check (uses offline fallback cleanly in test env)
    s_resp = client.post("/api/chat/sessions", json={"title": "Doğal Sohbet"})
    assert s_resp.status_code in (200, 201)
    sid = s_resp.json()["id"]

    # Normal meal question -> coach_refs MUST be empty
    r_normal = client.post(
        "/api/chat/send",
        json={"session_id": sid, "message": "akşam ne yiyeyim?", "use_web_search": False},
    )
    assert r_normal.status_code == 200
    assert r_normal.json()["assistant_message"]["coach_refs"] == []

    # Explicit coach question -> coach_refs MUST be populated with Ege Fitness
    r_coach = client.post(
        "/api/chat/send",
        json={"session_id": sid, "message": "Ege Fitness aç kardiyo için ne diyor?", "use_web_search": False},
    )
    assert r_coach.status_code == 200
    refs = r_coach.json()["assistant_message"]["coach_refs"]
    assert len(refs) >= 1
    assert any("ege" in (c.get("coach_name") or "").lower() for c in refs)


def test_system_prompt_natural_rules_and_frequent_foods_context(client):
    """System prompt includes non-conditioning + 3-alternative meal rules, and live context includes frequent foods."""
    # Log a couple of eaten entries so frequent_foods is populated
    foods = client.get("/api/foods?q=yumurta").json()
    assert len(foods) > 0
    food_id = foods[0]["id"]
    today = today_iso()
    for _ in range(2):
        r = client.post(
            "/api/nutrition/entries",
            json={
                "date": today,
                "meal_type": "breakfast",
                "food_id": food_id,
                "amount_grams": 120,
                "state": "raw",
                "status": "eaten",
            },
        )
        assert r.status_code in (200, 201)

    with get_conn() as conn:
        user_row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
        assert user_row is not None
        live_ctx = build_live_user_context(conn, int(user_row["id"]))

    assert "SIK YEDİĞİ BESİNLER" in live_ctx["context_text"]
    assert len(live_ctx["frequent_foods"]) >= 1

    prompt = _compose_system_prompt(
        live_ctx=live_ctx,
        settings={"tone": "samimi", "coach_persona_notes": ""},
        rag_docs=[],
        coach_refs=[],
        web_sources=[],
        context_mode="general",
    )
    assert "DOĞALLIK & ŞARTLANMAMA KURALI" in prompt
    assert "ÖĞÜN ÖNERİSİ KURALI" in prompt
    assert "Evde hızlı (10 dk)" in prompt
    assert "Dışarıdan / esnaf lokantası / marketten pratik" in prompt
    assert "Alternatif / hafif seçenek" in prompt
