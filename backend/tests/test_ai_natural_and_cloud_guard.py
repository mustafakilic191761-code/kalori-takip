"""Tests for cloud Ollama guard, copyright-free coach_refs, compact RAG gating, and plain natural AI prompt."""

from __future__ import annotations

from app.db import get_conn
from app.services.ai_coach import (
    _compose_system_prompt,
    _should_include_rag_note,
    build_live_user_context,
    get_effective_server_ai_settings,
)
from app.services.auth_service import set_config_value
from app.utils import today_iso


def test_cloud_mode_breaks_ollama_trap_and_preserves_local(client, monkeypatch):
    """When cloud_mode=True and DB has provider='ollama', env cloud key auto-switches to cloud provider."""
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
    assert eff["api_model"]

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


def test_coach_refs_always_empty_and_rag_only_for_science_or_supplement_queries(client):
    """coach_refs is ALWAYS [] (copyright removal); normal chat does NOT inject RAG wall."""
    assert _should_include_rag_note("akşam ne yiyeyim?") is False
    assert _should_include_rag_note("bugün 550 kcal kaldı ne önerirsin") is False
    assert _should_include_rag_note("bench press 80kg 3x8 yaptım") is False
    assert _should_include_rag_note("selam kilo durumum nasıl gidiyor") is False

    assert _should_include_rag_note("kreatin dozu günlük kaç gram olmalı?") is True
    assert _should_include_rag_note("glikojen ve su tutumu mekanizması nasıl işler?") is True
    assert _should_include_rag_note("magnezyum takviyesi ne zaman alınır?") is True

    s_resp = client.post("/api/chat/sessions", json={"title": "Düz Sohbet"})
    assert s_resp.status_code in (200, 201)
    sid = s_resp.json()["id"]

    # 1) Normal meal question -> BOTH coach_refs and rag_sources MUST be empty
    r_normal = client.post(
        "/api/chat/send",
        json={"session_id": sid, "message": "akşam ne yiyeyim?", "use_web_search": False},
    )
    assert r_normal.status_code == 200
    msg_normal = r_normal.json()["assistant_message"]
    assert msg_normal["coach_refs"] == []
    assert msg_normal["rag_sources"] == []

    # 2) Even if user asks about a real-person coach -> coach_refs MUST still be empty
    r_coach = client.post(
        "/api/chat/send",
        json={"session_id": sid, "message": "Ege Fitness aç kardiyo için ne diyor?", "use_web_search": False},
    )
    assert r_coach.status_code == 200
    assert r_coach.json()["assistant_message"]["coach_refs"] == []

    # 3) Explicit science / supplement question -> at most 1 compact RAG source, coach_refs still empty
    r_sci = client.post(
        "/api/chat/send",
        json={"session_id": sid, "message": "Kreatin dozu ve su tutumu mekanizması nedir?", "use_web_search": False},
    )
    assert r_sci.status_code == 200
    msg_sci = r_sci.json()["assistant_message"]
    assert msg_sci["coach_refs"] == []
    assert len(msg_sci["rag_sources"]) == 1


def test_system_prompt_plain_chat_rules_compact_rag_and_frequent_foods_context(client):
    """System prompt enforces plain natural chat, concise 3-option meal rule, max 400-char RAG note, and zero coaches."""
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

    long_rag = "A" * 350 + "KEEP_400" + "B" * 200 + "CUT_OVER_400"
    prompt = _compose_system_prompt(
        live_ctx=live_ctx,
        settings={"tone": "samimi", "coach_persona_notes": ""},
        rag_docs=[
            {"id": 1, "title": "Kreatin", "source_ref": "ISSN", "summary": "Kısa özet", "content": long_rag},
            {"id": 2, "title": "İkinci Kart", "source_ref": "PubMed", "summary": "Yok sayılmalı", "content": "SECOND_DOC"},
        ],
        coach_refs=[
            {"coach_name": "Yasak Koç", "school": "X", "stance": "Y", "summary": "S", "detail": "FORBIDDEN_COACH"}
        ],
        web_sources=[],
        context_mode="general",
    )
    assert "DÜZ & DOĞAL SOHBET KURALI" in prompt
    assert "ÖĞÜN ÖNERİSİ" in prompt
    assert "KEEP_400" in prompt
    assert "CUT_OVER_400" not in prompt
    assert "SECOND_DOC" not in prompt
    assert "FORBIDDEN_COACH" not in prompt
    assert "Yasak Koç" not in prompt
