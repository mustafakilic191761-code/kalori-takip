"""Tests for AI Coach chat, persistent memory, offline RAG fallback, settings, LoRA JSONL export & backup/restore."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient


def test_chat_memory_offline_fallback_feedback_and_lora_export(
    client: TestClient, monkeypatch
) -> None:
    from app.services import ai_coach

    # Force deterministic offline RAG fallback so tests never depend on LLM latency
    monkeypatch.setattr(ai_coach, "_call_llm", lambda *args, **kwargs: (None, "offline-rag", "mocked_offline"))

    # Add yesterday meal so live context knows what happened yesterday
    from datetime import date, timedelta

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    client.post(
        "/api/nutrition/entries",
        json={
            "date": yesterday,
            "meal_type": "aksam",
            "status": "eaten",
            "custom_name": "2 Adet Lahmacun",
            "grams": 260,
            "calories": 600,
            "protein_g": 26,
            "carbs_g": 78,
            "fat_g": 20,
            "sodium_mg": 1400,
        },
    )

    # Send message that triggers RAG (fasted cardio), explicit coach_refs, and auto-memory extraction!
    resp = client.post(
        "/api/chat/send",
        json={
            "message": "Sabah aç karnına kardiyo yapmayı seviyorum, su tutumuna da çok hassasım. Aç kardiyo kas kaybı yapar mı, Türk koçlar bu konuda ne diyor?",
            "use_web_search": False,
            "context_mode": "general",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    session_id = body["session_id"]
    asst = body["assistant_message"]
    assert asst["role"] == "assistant"
    assert asst["model_used"] == "offline-rag"
    assert len(asst["content"]) > 80
    assert len(asst["rag_sources"]) >= 1
    assert len(asst["coach_refs"]) >= 1
    assert len(asst["memory_updates"]) >= 1

    # Verify memory persisted in /api/memory
    memories = client.get("/api/memory").json()
    assert len(memories) >= 1

    # Manual memory create + delete
    m_new = client.post(
        "/api/memory", json={"category": "rutin", "fact": "Akşam 18:00'de antrenman yapıyor"}
    )
    assert m_new.status_code == 201
    mid = m_new.json()["id"]
    assert client.delete(f"/api/memory/{mid}").status_code == 200

    # Submit positive feedback & corrected ideal response for LoRA dataset
    fb = client.post(
        f"/api/chat/messages/{asst['id']}/feedback",
        json={"rating": 1, "ideal_response": "Abiciğim sabah aç yürüyüş (LISS) harika bir rutin, kas kaybı yapmaz!"},
    )
    assert fb.status_code == 200

    # Verify rating comes back when reading session messages
    msgs = client.get(f"/api/chat/sessions/{session_id}/messages").json()
    assert len(msgs) == 2
    assert msgs[1]["rating"] == 1

    # Export LoRA ChatML JSONL
    lora_res = client.get("/api/ai/lora-export")
    assert lora_res.status_code == 200
    lines = [ln for ln in lora_res.text.strip().splitlines() if ln.strip()]
    assert len(lines) >= 1
    first_rec = json.loads(lines[0])
    assert first_rec["messages"][0]["role"] == "system"
    assert first_rec["messages"][1]["role"] == "user"
    assert first_rec["messages"][2]["content"].startswith("Abiciğim sabah aç yürüyüş")

    # AI settings update (Ollama -> Gemini -> back to Ollama)
    s_upd = client.put(
        "/api/ai/settings",
        json={"provider": "gemini", "api_model": "gemini-2.0-flash", "tone": "akademik"},
    ).json()
    assert s_upd["provider"] == "gemini"
    assert s_upd["tone"] == "akademik"

    # Session list & delete
    sessions = client.get("/api/chat/sessions").json()
    assert any(s["id"] == session_id for s in sessions)
    assert client.delete(f"/api/chat/sessions/{session_id}").status_code == 200


def test_backup_export_and_restore(client: TestClient) -> None:
    # Seed user data
    client.put("/api/profile", json={"name": "Mustafa Test", "onboarding_completed": True})
    client.post("/api/weight", json={"date": "2026-05-01", "weight_kg": 81.4, "notes": "Sabah"})
    client.post("/api/memory", json={"category": "test", "fact": "Yedek testi hatırası"})

    exported = client.get("/api/backup/export")
    assert exported.status_code == 200
    bundle = exported.json()
    assert bundle["version"] == 2
    assert len(bundle["data"]["weight_logs"]) == 1
    assert len(bundle["data"]["ai_memory"]) == 1

    # Mutate current DB
    client.put("/api/profile", json={"name": "Değişmiş İsim"})
    w_id = bundle["data"]["weight_logs"][0]["id"]
    client.delete(f"/api/weight/{w_id}")
    assert len(client.get("/api/weight").json()["logs"]) == 0

    # Restore backup
    imp = client.post("/api/backup/import", json=bundle)
    assert imp.status_code == 200
    assert imp.json()["ok"] is True

    # Confirm original state restored!
    assert client.get("/api/profile").json()["name"] == "Mustafa Test"
    assert len(client.get("/api/weight").json()["logs"]) == 1
    assert any("Yedek testi" in m["fact"] for m in client.get("/api/memory").json())
