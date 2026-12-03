"""Comprehensive Wave 3 tests: concurrency (zero DB lock), CJK guard, RAG stemming, security, TDEE & salt/spices."""

from __future__ import annotations

import json
import threading
import time

from fastapi.testclient import TestClient

from app.db import get_conn
from app.services.rag import find_relevant_coach_refs, search_knowledge
from app.services.web_search import _build_ddg_query, _build_pubmed_query, _clean_text
from app.services.workout_service import _is_before_workout


def test_concurrent_chat_and_db_writes_no_lock(client: TestClient, monkeypatch) -> None:
    """While LLM call sleeps for 0.8s, concurrent nutrition/weight writes MUST succeed with zero DB lock."""
    from app.services import ai_coach

    def slow_llm(*args, **kwargs):
        time.sleep(0.8)
        return ("Harika gidiyorsun Mustafa, protein hedefini koruyup devam et.", "ollama/gemma3:4b", None)

    monkeypatch.setattr(ai_coach, "_call_llm", slow_llm)

    chat_result: dict = {}
    write_results: list[int] = []

    def run_chat() -> None:
        r = client.post(
            "/api/chat/send",
            json={"message": "Bugün su tutumum biraz yüksek, ne yapmalıyım?", "use_web_search": False},
        )
        chat_result["status"] = r.status_code
        chat_result["body"] = r.json()

    t = threading.Thread(target=run_chat)
    t.start()
    time.sleep(0.15)  # Give chat thread time to finish Phase 1 and enter slow_llm

    # Fire 4 concurrent writes while LLM is busy
    for i in range(4):
        r_m = client.put(
            "/api/nutrition/metrics",
            json={"date": "2026-07-01", "water_ml": 500 * (i + 1), "steps": 2000 * (i + 1)},
        )
        write_results.append(r_m.status_code)

    t.join(timeout=10)
    assert chat_result["status"] == 200
    assert chat_result["body"]["assistant_message"]["model_used"] == "ollama/gemma3:4b"
    assert chat_result["body"]["assistant_message"]["fallback_reason"] is None
    assert all(code == 200 for code in write_results)


def test_cjk_safety_filter_retry_and_fallback(client: TestClient, monkeypatch) -> None:
    from app.services import ai_coach

    calls = {"n": 0}

    def leaky_then_clean(settings, messages, timeout=90.0, max_tokens=800, temperature_override=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return ("Baklava yedim 外出内容已经超出限制 sorun değil.", "ollama/gemma3:4b", None)
        assert temperature_override == 0.2
        return ("Hiç moralini bozma dostum, 2 dilim baklava süreci bozmaz.", "ollama/gemma3:4b", None)

    monkeypatch.setattr(ai_coach, "_call_llm", leaky_then_clean)
    r = client.post("/api/chat/send", json={"message": "2 dilim baklava yedim moralim bozuldu"})
    assert r.status_code == 200
    assert calls["n"] == 2
    assert "外出" not in r.json()["assistant_message"]["content"]
    assert r.json()["assistant_message"]["model_used"] == "ollama/gemma3:4b"

    # If CJK persists on retry -> falls back cleanly to offline-rag with fallback_reason
    monkeypatch.setattr(
        ai_coach,
        "_call_llm",
        lambda *a, **k: ("今天你确实挺过了不少挑战", "ollama/gemma3:4b", None),
    )
    r2 = client.post("/api/chat/send", json={"message": "Yeşil çay mı siyah çay mı?"})
    assert r2.status_code == 200
    asst2 = r2.json()["assistant_message"]
    assert asst2["model_used"] == "offline-rag"
    assert asst2["fallback_reason"] is not None
    assert "今天" not in asst2["content"]


def test_rag_turkish_stemming_su_stopword_and_coach_disambiguation(client: TestClient) -> None:
    with get_conn() as conn:
        # 1. "su" MUST NOT be dropped as stopword!
        su_docs = search_knowledge(conn, "su tutuyorum", limit=3)
        assert len(su_docs) >= 1
        assert any("su" in d["title"].lower() or "glikojen" in d["title"].lower() for d in su_docs)
        su_coaches = find_relevant_coach_refs(conn, "su tutuyorum", limit=3)
        assert len(su_coaches) >= 1
        assert all(c["topic"] == "water_sodium" for c in su_coaches)

        # 2. Turkish suffixed queries hit right RAG docs
        assert len(search_knowledge(conn, "kardiyoya gitsem", limit=3)) >= 1
        assert len(search_knowledge(conn, "sodyumdan ödem", limit=3)) >= 1
        assert len(search_knowledge(conn, "dün kaçırdım", limit=3)) >= 1

        # 3. No false-positive topic matches ("dayanamadım" != "adım", "vücut" != "cut", "otuz" != "tuz")
        baklava_coaches = find_relevant_coach_refs(conn, "Abiciğim bugün dayanamadım 2 dilim baklava yedim", limit=3)
        assert not any(c["topic"] == "cardio_type" for c in baklava_coaches)
        assert any(c["topic"] == "refeed" for c in baklava_coaches)
        assert find_relevant_coach_refs(conn, "vücut açıkla otuz", limit=3) == []

        # 4. Shared surname "Aydın" does NOT cross-leak between Güray Aydın and Şahan Yağcı!
        guray_only = find_relevant_coach_refs(conn, "Güray Aydın aç karnına kardiyo hakkında ne diyor?", limit=3)
        assert len(guray_only) == 1
        assert "Güray Aydın" in guray_only[0]["coach_name"]

        sahan_only = find_relevant_coach_refs(conn, "Şahan Aydın definasyon antrenmanı hakkında ne diyor?", limit=3)
        assert len(sahan_only) == 1
        assert "Şahan Yağcı" in sahan_only[0]["coach_name"]

        # 5. Multi-topic query pulls both supplements & water_sodium
        multi = find_relevant_coach_refs(conn, "Kreatin kullanırken su tutumu olur mu?", limit=3)
        topics_seen = {c["topic"] for c in multi}
        assert "supplements" in topics_seen
        assert "water_sodium" in topics_seen


def test_security_dates_backup_sqli_api_key_masking_and_lora_hygiene(
    client: TestClient, monkeypatch
) -> None:
    from app.services import ai_coach

    # 1. Invalid dates return HTTP 422 (never poison DB / 500!)
    assert client.post("/api/weight", json={"date": "not-a-date", "weight_kg": 80.0}).status_code == 422
    assert client.get("/api/nutrition/day", params={"date": "2026-02-30"}).status_code == 422
    assert client.post("/api/nutrition/copy-yesterday", json={"target_date": "bad"}).status_code == 422

    # 2. Backup import rejects SQL-injection column keys with HTTP 400
    bad_backup = {
        "version": 1,
        "data": {
            "ai_memory": [
                {"category": "x", "fact) VALUES (1,'a','b'); --": "evil", "fact": "ok", "source": "x", "created_at": ""}
            ]
        },
    }
    assert client.post("/api/backup/import", json=bad_backup).status_code == 400

    # 3. API Key masking, preservation on empty PUT, clear_api_key, and stripping from backup export
    put_ai = client.put(
        "/api/ai/settings",
        json={"provider": "gemini", "api_key": "sk-test-secret-key-7890", "api_model": "gemini-2.5-flash"},
    ).json()
    assert put_ai["api_key"] == ""
    assert put_ai["has_api_key"] is True
    assert put_ai["api_key_masked"] == "sk-t...7890"

    # Health should show ai_ready=True and active_model='gemini-2.5-flash' WITHOUT pinging Ollama
    monkeypatch.setattr(
        "app.services.ai_coach.check_ollama_status",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Ollama ping atılmamalıydı!")),
    )
    h = client.get("/api/health").json()
    assert h["ai_provider"] == "gemini"
    assert h["ai_ready"] is True
    assert h["active_model"] == "gemini-2.5-flash"

    # Empty api_key in PUT preserves stored secret
    put_tone = client.put("/api/ai/settings", json={"tone": "dengeli", "api_key": ""}).json()
    assert put_tone["has_api_key"] is True

    # Backup export strips api_key
    bkp = client.get("/api/backup/export").json()
    assert bkp["data"]["ai_settings"][0]["api_key"] == ""

    # clear_api_key clears it
    cleared = client.put("/api/ai/settings", json={"clear_api_key": True}).json()
    assert cleared["has_api_key"] is False
    assert cleared["api_key_masked"] == ""

    # 4. Ollama test-connection rejects fake model name with ok=False
    monkeypatch.setattr(ai_coach, "check_ollama_status", lambda *a, **k: (True, ["gemma3:4b", "qwen2.5:7b"]))
    tc_fake = client.post(
        "/api/ai/test-connection",
        json={"provider": "ollama", "ollama_model": "nonexistent-model:99b"},
    ).json()
    assert tc_fake["ok"] is False
    tc_real = client.post(
        "/api/ai/test-connection",
        json={"provider": "ollama", "ollama_model": "gemma3:4b"},
    ).json()
    assert tc_real["ok"] is True

    # 5. Feedback rejects user message (400), LoRA excludes offline-rag & unrated & has pure {"messages": [...]}
    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: (None, "offline-rag", "test_offline"))
    chat_off = client.post("/api/chat/send", json={"message": "Kreatin nedir?"}).json()
    user_mid = chat_off["user_message"]["id"]
    off_mid = chat_off["assistant_message"]["id"]

    assert client.post(f"/api/chat/messages/{user_mid}/feedback", json={"rating": 1}).status_code == 400
    # Even if offline-rag rated +1 without ideal_response, it MUST NOT leak into LoRA!
    client.post(f"/api/chat/messages/{off_mid}/feedback", json={"rating": 1})
    assert client.get("/api/ai/lora-export").text.strip() == ""

    # Real LLM response rated +1 IS exported as pure {"messages": [...]} without top-level "meta"
    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: ("Kreatin günde 5g güvenlidir.", "ollama/gemma3:4b", None))
    chat_ok = client.post(
        "/api/chat/send",
        json={"session_id": chat_off["session_id"], "message": "Ne zaman içeyim?"},
    ).json()
    ok_mid = chat_ok["assistant_message"]["id"]
    # Unrated -> excluded by default
    assert client.get("/api/ai/lora-export").text.strip() == ""
    # Rated +1 -> included cleanly
    client.post(f"/api/chat/messages/{ok_mid}/feedback", json={"rating": 1})
    lora_lines = [json.loads(ln) for ln in client.get("/api/ai/lora-export").text.strip().splitlines()]
    assert len(lora_lines) == 1
    assert list(lora_lines[0].keys()) == ["messages"]


def test_tdee_deficit_warning_salt_spices_and_business_logic_fixes(client: TestClient) -> None:
    # 1. Mustafa's profile: 20y male 167cm 76kg moderate 4d 8000 steps 0.8kg/w -> TDEE ~2650+, deficit_warning set!
    calc = client.post(
        "/api/profile/calculate",
        json={
            "name": "Mustafa",
            "age": 20,
            "gender": "male",
            "height_cm": 167,
            "current_weight_kg": 76.0,
            "target_weight_kg": 69.0,
            "weekly_loss_target_kg": 0.8,
            "activity_level": "moderate",
            "training_days_per_week": 4,
            "daily_step_goal": 8000,
        },
    ).json()
    assert 2620 <= calc["tdee"] <= 2720
    assert calc["deficit_warning"] is not None
    assert "agresif" in calc["deficit_warning"].lower()
    assert calc["target_calories"] >= round(calc["bmr"] * 1.03)

    # Preserve custom target_water_ml when manual_macros=False
    upd_p = client.put(
        "/api/profile",
        json={"manual_macros": False, "target_water_ml": 4200},
    ).json()
    assert upd_p["target_water_ml"] == 4200

    # 2. Salt & spices exist + 0.5g (1 tutam) Sofra Tuzu works accurately!
    salt_hits = client.get("/api/foods", params={"q": "sofra tuzu"}).json()
    assert len(salt_hits) >= 1
    salt = salt_hits[0]
    assert salt["unit_name"] == "tutam"
    assert salt["unit_grams"] == 0.5

    salt_entry = client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-07-05",
            "meal_type": "ogle",
            "status": "eaten",
            "food_id": salt["id"],
            "grams": 0.5,
            "state": "raw",
            "notes": "1 tutam",
        },
    )
    assert salt_entry.status_code == 201
    se = salt_entry.json()
    assert se["grams"] == 0.5
    assert 190 <= se["sodium_mg"] <= 198

    # 3. remaining_all present + unit_count PATCH updates grams & macros + logged_at=None clearing + sleep_hours=None clearing
    egg = next(f for f in client.get("/api/foods", params={"q": "Yumurta (Tam"}).json())
    e_egg = client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-07-05",
            "meal_type": "kahvalti",
            "status": "eaten",
            "food_id": egg["id"],
            "unit_count": 2,
            "logged_at": "09:00",
        },
    ).json()
    assert e_egg["grams"] == 120.0

    # Patch unit_count 2 -> 4 and clear logged_at -> None
    p_egg = client.patch(
        f"/api/nutrition/entries/{e_egg['id']}",
        json={"unit_count": 4, "status": "planned", "logged_at": None},
    ).json()
    assert p_egg["grams"] == 240.0
    assert p_egg["calories"] > e_egg["calories"] * 1.9
    assert p_egg["logged_at"] is None

    day = client.get("/api/nutrition/day", params={"date": "2026-07-05"}).json()
    assert "remaining_all" in day
    assert day["remaining_all"]["calories"] < day["remaining"]["calories"]

    # Explicit sleep_hours=None clears sleep_hours
    client.put("/api/nutrition/metrics", json={"date": "2026-07-05", "sleep_hours": 7.5})
    m_cleared = client.put("/api/nutrition/metrics", json={"date": "2026-07-05", "sleep_hours": None}).json()
    assert m_cleared["sleep_hours"] is None

    # 4. _is_before_workout handles "9:30" and ISO "2026-12-03T18:30:00+03:00" accurately!
    assert _is_before_workout({"logged_at": "9:30", "meal_type": "kahvalti"}, "17:30") is True
    assert _is_before_workout({"logged_at": "2026-12-03T18:30:00+03:00", "meal_type": "aksam"}, "17:30") is False
    assert _is_before_workout({"logged_at": "2026-12-03T14:15:00+03:00", "meal_type": "ogle"}, "17:30") is True

    # 5. Weight delete re-syncs profile.current_weight_kg
    w1 = client.post("/api/weight", json={"date": "2026-07-01", "weight_kg": 77.5}).json()
    w2 = client.post("/api/weight", json={"date": "2026-07-02", "weight_kg": 76.2}).json()
    assert client.get("/api/profile").json()["current_weight_kg"] == 76.2
    client.delete(f"/api/weight/{w2['id']}")
    assert client.get("/api/profile").json()["current_weight_kg"] == 77.5
    client.delete(f"/api/weight/{w1['id']}")

    # 6. Memory rules (ASCII category, omzum, bugün baklava, 16:8 IF, BİM öğrenci)
    with get_conn() as conn:
        from app.services.ai_coach import extract_and_save_memories

        m1 = extract_and_save_memories(conn, 1, "Abiciğim bugün dayanamadım 2 dilim baklava yedim.")
        m2 = extract_and_save_memories(conn, 1, "Sol omzum çok ağrıyor bu hafta.")
        m3 = extract_and_save_memories(conn, 1, "Kahvaltı yapmayı sevmiyorum, 16:8 aralıklı oruç yapıyorum.")
        m4 = extract_and_save_memories(conn, 1, "Öğrenciyim BİM ve A101'den alıyorum genelde.")
        assert len(m1) >= 1 and len(m2) >= 1 and len(m3) >= 1 and len(m4) >= 1
        cats = [r["category"] for r in conn.execute("SELECT category FROM ai_memory").fetchall()]
        assert all(c.isascii() for c in cats)

    # 7. Web search query builders & HTML cleanup
    pm_q = _build_pubmed_query("Kreatin kullanırken su tutumu ve saç dökülmesi hakkında araştırmalar")
    assert "TITLE_ABS:" in pm_q and "hair loss" in pm_q and "creatine" in pm_q
    assert _clean_text("Effect of <i>creatine</i> &amp; DHT.") == "Effect of creatine & DHT"
    ddg_q = _build_ddg_query("Kreatin kullanırken su tutumu ve saç dökülmesi hakkında güncel araştırmalar ne diyor?")
    assert len(ddg_q.split()) <= 6

    # 8. /favicon.ico does NOT return HTML index.html
    fav = client.get("/favicon.ico")
    assert fav.status_code in (200, 204)
    assert "text/html" not in (fav.headers.get("content-type") or "")
