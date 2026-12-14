"""Phase 3 tests: AI Coach quality/context upgrades, Dynamic Few-Shot (LoRA feedback), and RAG RAM cache."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.services.ai_coach import (
    CLOUD_MIN_MAX_TOKENS,
    DEFAULT_CLOUD_TEMPERATURE,
    DEFAULT_TEMPERATURE,
    _call_llm,
    _compose_system_prompt,
    analyze_workout_with_ai,
    build_live_user_context,
    get_positive_few_shot_examples,
    send_chat_message,
)
from app.services.rag import (
    find_relevant_coach_refs,
    invalidate_rag_cache,
    search_knowledge,
)


class _SpyConn:
    """Wraps a DBConnection to count SQL executions."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.queries: list[str] = []

    def execute(self, sql: str, params: Any = None) -> Any:
        self.queries.append(sql)
        return self._inner.execute(sql, params)


class _DummyResponse:
    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            req = httpx.Request("POST", "https://example.test")
            resp = httpx.Response(status_code=self.status_code, request=req)
            raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=req, response=resp)

    def json(self) -> dict[str, Any]:
        return self._payload


def _get_admin_user() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = 'mustafa'").fetchone()
        assert row is not None
        return dict(row)


def test_rag_ram_cache_hits_and_invalidation(client: TestClient) -> None:
    invalidate_rag_cache()

    with get_conn() as conn:
        spy = _SpyConn(conn)

        # 1st call: hits DB for knowledge_docs
        hits_1 = search_knowledge(spy, "kreatin su tutumu kas glikojeni", limit=3)
        assert len(hits_1) >= 1
        assert len(spy.queries) == 1

        # 2nd call: served 100% from RAM cache (0 DB queries)
        hits_2 = search_knowledge(spy, "sabah aç karnına kardiyo yağ yakımı", limit=3)
        assert len(hits_2) >= 1
        assert len(spy.queries) == 1

        # 1st call for coaches: hits DB (coaches + coach_stances)
        q_before_coaches = len(spy.queries)
        refs_1 = find_relevant_coach_refs(spy, "Güray Aydın aç karnına kardiyo hakkında ne diyor?", limit=3)
        assert any("Güray Aydın" in r["coach_name"] for r in refs_1)
        assert len(spy.queries) > q_before_coaches

        # 2nd call (named coach) & 3rd call (topic-only Pass 3): 0 DB queries!
        q_after_coaches_warm = len(spy.queries)
        refs_2 = find_relevant_coach_refs(spy, "Ağırsağlam protein hedefi için ne diyor?", limit=3)
        assert any("Ağırsağlam" in r["coach_name"] for r in refs_2)
        refs_3 = find_relevant_coach_refs(spy, "definasyonda kalori açığı ve kardiyo stratejisi", limit=3)
        assert len(refs_3) >= 1
        assert len(spy.queries) == q_after_coaches_warm

        # Invalidate cache -> both functions must hit DB again
        invalidate_rag_cache()
        q_before_reload = len(spy.queries)
        hits_3 = search_knowledge(spy, "kreatin su tutumu", limit=2)
        assert len(hits_3) >= 1
        assert len(spy.queries) == q_before_reload + 1

        q_before_coach_reload = len(spy.queries)
        refs_4 = find_relevant_coach_refs(spy, "kreatin takviyesi", limit=2)
        assert len(refs_4) >= 1
        assert len(spy.queries) > q_before_coach_reload


def test_rag_does_not_cache_empty_tables(client: TestClient) -> None:
    invalidate_rag_cache()

    class _EmptyConn:
        def __init__(self) -> None:
            self.calls = 0

        def execute(self, sql: str, params: Any = None) -> Any:
            self.calls += 1

            class _EmptyCur:
                def fetchall(self) -> list[Any]:
                    return []

            return _EmptyCur()

    empty_conn = _EmptyConn()
    assert search_knowledge(empty_conn, "kreatin protein", limit=3) == []
    assert find_relevant_coach_refs(empty_conn, "Güray Aydın kardiyo", limit=3) == []
    first_calls = empty_conn.calls
    assert first_calls >= 2

    # Subsequent call on real DB must NOT return stale empty results
    with get_conn() as conn:
        hits = search_knowledge(conn, "kreatin protein", limit=3)
        refs = find_relevant_coach_refs(conn, "Güray Aydın kardiyo", limit=3)
        assert len(hits) >= 1
        assert len(refs) >= 1


def test_build_live_user_context_includes_7d_nutrition_average(client: TestClient) -> None:
    user = _get_admin_user()
    uid = int(user["id"])
    today = date.today()
    d0 = today.isoformat()
    d2 = (today - timedelta(days=2)).isoformat()
    d5 = (today - timedelta(days=5)).isoformat()
    d10 = (today - timedelta(days=10)).isoformat()

    with get_conn() as conn:
        # 3 logged eaten days within 7-day window:
        # d0: 1800 kcal, 150g P
        # d2: 2100 kcal, 180g P
        # d5: 2400 kcal, 120g P
        # Expected averages: (1800+2100+2400)/3 = 2100.0 kcal, (150+180+120)/3 = 150.0g P
        rows = [
            (uid, d0, "ogle", "eaten", "Tavuk Pilav", 300, 1800.0, 150.0, 180.0, 40.0, 10.0, 600.0),
            # Planned entry on d0 must NOT be included in eaten 7d average
            (uid, d0, "aksam", "planned", "Planlı Somon", 200, 900.0, 90.0, 0.0, 50.0, 0.0, 300.0),
            (uid, d2, "ogle", "eaten", "Et Pilav", 350, 2100.0, 180.0, 200.0, 50.0, 8.0, 700.0),
            (uid, d5, "aksam", "eaten", "Makarna Köfte", 400, 2400.0, 120.0, 260.0, 70.0, 12.0, 900.0),
            # Out-of-window (10 days ago) must NOT be included
            (uid, d10, "ogle", "eaten", "Eski Öğün", 500, 5000.0, 400.0, 400.0, 150.0, 5.0, 1000.0),
        ]
        conn.executemany(
            """
            INSERT INTO nutrition_entries (
                user_id, date, meal_type, status, food_name, grams,
                calories, protein_g, carbs_g, fat_g, fiber_g, sodium_mg
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        ctx = build_live_user_context(conn, uid)

    n7 = ctx["last_7d_nutrition"]
    assert n7["days_logged"] == 3
    assert n7["avg_calories"] == 2100.0
    assert n7["avg_protein_g"] == 150.0
    assert "SON 7 GÜN BESLENME ORTALAMASI (3/7 gün kayıtlı)" in ctx["context_text"]
    assert "2100 kcal/gün" in ctx["context_text"]
    assert "150.0g/gün" in ctx["context_text"]


def test_dynamic_few_shot_from_lora_feedback_and_empty_omission(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = _get_admin_user()
    uid = int(user["id"])

    # Create a second user to verify strict user isolation
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "diger_kullanici",
            "display_name": "Diğer",
            "password": "OtherPassword123!",
            "invite_code": "KALORI2026",
        },
    )
    assert reg.status_code in (200, 201)
    other_uid = int(reg.json()["user"]["id"])

    with get_conn() as conn:
        # 1. Empty lora_feedback -> silently omitted from system prompt
        assert get_positive_few_shot_examples(conn, uid, limit=3) == []
        live_ctx = build_live_user_context(conn, uid)
        prompt_empty = _compose_system_prompt(
            live_ctx=live_ctx,
            settings={"tone": "samimi"},
            rag_docs=[],
            coach_refs=[],
            web_sources=[],
            context_mode="general",
            few_shot_examples=[],
        )
        assert "Örnek İdeal Yanıt Tarzı" not in prompt_empty

        # 2. Populate 4 positive + 1 negative feedback for uid, and 1 positive for other_uid
        sess_u1 = conn.execute(
            "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, 'S1', '2026-01-01', '2026-01-01')",
            (uid,),
        ).lastrowid
        sess_u2 = conn.execute(
            "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, 'S2', '2026-01-01', '2026-01-01')",
            (other_uid,),
        ).lastrowid

        def _add_pair(sid: int, q: str, a: str, rating: int, ideal: str, ts: str) -> None:
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
                (sid, q, ts),
            )
            aid = conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, model_used, created_at) VALUES (?, 'assistant', ?, 'groq/llama', ?)",
                (sid, a, ts),
            ).lastrowid
            conn.execute(
                "INSERT INTO lora_feedback (message_id, rating, ideal_response, created_at) VALUES (?, ?, ?, ?)",
                (aid, rating, ideal, ts),
            )

        _add_pair(sess_u1, "Soru 1: Kreatin ne zaman?", "Asistan 1", 1, "", "2026-01-01T10:00:00")
        _add_pair(sess_u1, "Soru 2: Sodyum kaç mg?", "Asistan 2 eski", 1, "İdeal Yanıt 2 (özel)", "2026-01-02T10:00:00")
        _add_pair(sess_u1, "Soru 3: Kötü cevap", "Asistan 3 negatif", -1, "Negatif ideal", "2026-01-03T10:00:00")
        _add_pair(sess_u1, "Soru 4: Uyku etkisi?", "Asistan 4 güncel", 1, "", "2026-01-04T10:00:00")
        _add_pair(sess_u1, "Soru 5: Plato kırılımı?", "Asistan 5 en güncel", 1, "", "2026-01-05T10:00:00")
        _add_pair(sess_u2, "Başka kullanıcı sorusu", "Başka kullanıcı yanıtı", 1, "SIZMAMALI", "2026-01-06T10:00:00")

        examples = get_positive_few_shot_examples(conn, uid, limit=3)

    assert len(examples) == 3
    # Ideal response prioritized first, then most recent positive ones; negative & other user excluded
    assert examples[0]["user"] == "Soru 2: Sodyum kaç mg?"
    assert examples[0]["assistant"] == "İdeal Yanıt 2 (özel)"
    users_included = {e["user"] for e in examples}
    assert "Soru 3: Kötü cevap" not in users_included
    assert "Başka kullanıcı sorusu" not in users_included
    assert "Soru 5: Plato kırılımı?" in users_included
    assert "Soru 4: Uyku etkisi?" in users_included

    prompt_with_fs = _compose_system_prompt(
        live_ctx=live_ctx,
        settings={"tone": "samimi"},
        rag_docs=[],
        coach_refs=[],
        web_sources=[],
        context_mode="general",
        few_shot_examples=examples,
    )
    assert "=== Örnek İdeal Yanıt Tarzı ===" in prompt_with_fs
    assert "İdeal Yanıt 2 (özel)" in prompt_with_fs
    assert "SIZMAMALI" not in prompt_with_fs

    # End-to-end check: send_chat_message injects few-shot examples into system prompt sent to LLM
    monkeypatch.setenv("GROQ_API_KEY", "gsk_phase3_test")
    captured_payloads: list[dict[str, Any]] = []

    class _MockClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_MockClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, headers: Any = None, json: dict[str, Any] | None = None) -> _DummyResponse:
            captured_payloads.append(json or {})
            return _DummyResponse({"choices": [{"message": {"content": "Harika bir koç yanıtı."}}]})

    monkeypatch.setattr(httpx, "Client", _MockClient)
    res = send_chat_message(user, {"message": "Kreatin yüklemesi yapmalı mıyım?"})
    assert res["assistant_message"]["content"] == "Harika bir koç yanıtı."
    assert len(captured_payloads) == 1
    sys_msg = captured_payloads[0]["messages"][0]["content"]
    assert "=== Örnek İdeal Yanıt Tarzı ===" in sys_msg
    assert "İdeal Yanıt 2 (özel)" in sys_msg
    assert captured_payloads[0]["temperature"] == DEFAULT_CLOUD_TEMPERATURE
    assert captured_payloads[0]["max_tokens"] >= CLOUD_MIN_MAX_TOKENS


def test_cloud_temperature_max_tokens_and_truncation_limits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = _get_admin_user()
    uid = int(user["id"])

    # 1. Verify _compose_system_prompt removes rigid "150-220 kelime", trims RAG to 400 chars, and omits coach_refs
    long_rag = "R" * 350 + "KEEP_RAG" + "X" * 300 + "DROPPED_RAG"
    long_coach = "C" * 100 + "END_COACH"
    with get_conn() as conn:
        live_ctx = build_live_user_context(conn, uid)

    sys_prompt = _compose_system_prompt(
        live_ctx=live_ctx,
        settings={"tone": "samimi"},
        rag_docs=[
            {
                "id": 1,
                "title": "Uzun RAG Kartı",
                "source_ref": "PubMed",
                "summary": "Özet",
                "content": long_rag,
            }
        ],
        coach_refs=[
            {
                "coach_id": 1,
                "coach_name": "Test Koç",
                "school": "Bilimsel",
                "stance": "Kanıta dayalı",
                "summary": "Kısa özet",
                "detail": long_coach,
            }
        ],
        web_sources=[],
        context_mode="general",
    )
    assert "150-220 kelime" not in sys_prompt
    assert "KEEP_RAG" in sys_prompt
    assert "DROPPED_RAG" not in sys_prompt
    assert "END_COACH" not in sys_prompt

    # 2. Verify cloud temperature (0.60 default vs custom admin vs override vs Ollama 0.35)
    #    and max_tokens / maxOutputTokens >= 1400 for both Groq and Gemini
    captured: list[tuple[str, dict[str, Any]]] = []

    class _CaptureClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_CaptureClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, headers: Any = None, json: dict[str, Any] | None = None) -> _DummyResponse:
            captured.append((url, json or {}))
            if "generativelanguage.googleapis.com" in url:
                return _DummyResponse(
                    {"candidates": [{"content": {"parts": [{"text": "Gemini cevabı."}]}}]}
                )
            if "/api/chat" in url:
                return _DummyResponse({"message": {"content": "Ollama cevabı."}})
            return _DummyResponse({"choices": [{"message": {"content": "Groq cevabı."}}]})

    monkeypatch.setattr(httpx, "Client", _CaptureClient)

    # Groq with default DB temperature (0.35) -> elevated to 0.60, max_tokens >= 1400
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    _call_llm({"provider": "groq", "temperature": DEFAULT_TEMPERATURE}, [{"role": "user", "content": "Test"}], max_tokens=800)
    assert captured[-1][1]["temperature"] == DEFAULT_CLOUD_TEMPERATURE
    assert captured[-1][1]["max_tokens"] >= 1400

    # Groq with custom admin temperature (0.48) -> respected!
    _call_llm({"provider": "groq", "temperature": 0.48}, [{"role": "user", "content": "Test"}])
    assert captured[-1][1]["temperature"] == 0.48
    assert captured[-1][1]["max_tokens"] >= 1400

    # Groq with explicit temperature_override (e.g. CJK retry = 0.2) -> respected!
    _call_llm({"provider": "groq", "temperature": 0.35}, [{"role": "user", "content": "Test"}], temperature_override=0.2)
    assert captured[-1][1]["temperature"] == 0.2

    # Gemini with default DB temperature (0.35) -> temperature=0.60, maxOutputTokens >= 1400
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test")
    _call_llm({"provider": "gemini", "temperature": DEFAULT_TEMPERATURE}, [{"role": "user", "content": "Test"}], max_tokens=800)
    gen_cfg = captured[-1][1]["generationConfig"]
    assert gen_cfg["temperature"] == DEFAULT_CLOUD_TEMPERATURE
    assert gen_cfg["maxOutputTokens"] >= 1400

    # Local Ollama stays at 0.35
    _call_llm({"provider": "ollama", "temperature": DEFAULT_TEMPERATURE}, [{"role": "user", "content": "Test"}])
    assert captured[-1][1]["options"]["temperature"] == DEFAULT_TEMPERATURE

    # 3. Verify chat history LIMIT 10 and 1200-char truncation in send_chat_message
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    with get_conn() as conn:
        sid = conn.execute(
            "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, 'Uzun Geçmiş', '2026-01-01', '2026-01-01')",
            (uid,),
        ).lastrowid
        # Insert 12 prior messages; message 11 has 1000 chars ending with TAIL_MARKER
        for i in range(1, 13):
            role = "user" if i % 2 == 1 else "assistant"
            content = f"M{i:02d}_" + ("X" * 980) + f"_TAIL{i:02d}"
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (sid, role, content, f"2026-01-01T10:{i:02d}:00"),
            )

    captured.clear()
    send_chat_message(user, {"session_id": sid, "message": "Son soru nedir?"})
    sent_msgs = captured[-1][1]["messages"]
    # 1 system + 10 history + 1 current user = 12 messages total
    assert len(sent_msgs) == 12
    # Oldest 2 messages (M01, M02) dropped; M03..M12 kept with full 1000-char content (< 1200)
    assert sent_msgs[1]["content"].startswith("M03_")
    assert sent_msgs[1]["content"].endswith("_TAIL03")
    assert sent_msgs[10]["content"].startswith("M12_")
    assert sent_msgs[10]["content"].endswith("_TAIL12")

    # 4. Verify analyze_workout_with_ai sends max_tokens >= 1400 in cloud mode
    w_res = client.post(
        "/api/workouts",
        json={
            "date": date.today().isoformat(),
            "start_time": "18:00",
            "title": "İtiş Antrenmanı",
            "duration_min": 60,
            "energy_score": 4,
            "sets": [],
        },
    )
    assert w_res.status_code in (200, 201)
    wid = int(w_res.json()["id"])

    captured.clear()
    analyze_workout_with_ai(user, wid)
    assert len(captured) == 1
    assert captured[0][1]["max_tokens"] >= 1400
    assert captured[0][1]["temperature"] == DEFAULT_CLOUD_TEMPERATURE
