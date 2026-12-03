"""Edge-case, SPA routing, macro consistency, web-search fallback & AI connection tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_all_seeded_foods_macro_consistency_and_counts(client: TestClient) -> None:
    foods = client.get("/api/foods").json()
    assert len(foods) >= 220
    for f in foods:
        assert f["calories_per_100g"] >= 0
        assert f["protein_per_100g"] >= 0
        assert f["carbs_per_100g"] >= 0
        assert f["fat_per_100g"] >= 0
        assert f["default_state"] in ("raw", "cooked")
        assert f["cooked_weight_ratio"] > 0.1
        # Check Atwater macro sanity (supports both total-carb and EU net-carb + 2 kcal/g fiber labels)
        atwater = f["protein_per_100g"] * 4 + f["carbs_per_100g"] * 4 + f["fat_per_100g"] * 9
        net_atwater = (
            f["protein_per_100g"] * 4
            + max(0.0, f["carbs_per_100g"] - f["fiber_per_100g"]) * 4
            + f["fiber_per_100g"] * 2
            + f["fat_per_100g"] * 9
        )
        eu_atwater = atwater + f["fiber_per_100g"] * 2
        if f["calories_per_100g"] >= 50:
            best_diff = min(
                abs(f["calories_per_100g"] - atwater),
                abs(f["calories_per_100g"] - net_atwater),
                abs(f["calories_per_100g"] - eu_atwater),
            )
            assert best_diff <= max(65.0, f["calories_per_100g"] * 0.25), (
                f"Makro tutarsızlığı: {f['name']} kcal={f['calories_per_100g']} vs atwater={atwater:.1f}"
            )


def test_whatif_edge_cases(client: TestClient) -> None:
    # Case 1: Fits inside budget -> zero theoretical fat, no rebalance needed
    sim_fit = client.post(
        "/api/whatif/simulate",
        json={
            "date": "2026-06-01",
            "custom_name": "1 Muz",
            "grams": 120,
            "custom_calories": 107,
            "custom_protein_g": 1.3,
            "custom_carbs_g": 27.0,
            "custom_fat_g": 0.4,
            "include_ai_comment": False,
        },
    ).json()
    assert sim_fit["theoretical_fat_g"] == 0.0
    assert sim_fit["rebalance_suggestions"] == []

    # Case 2: Overshoot with NO planned meals -> provides next-day banking & walk equivalent
    client.put(
        "/api/profile",
        json={"manual_macros": True, "target_calories": 2100, "target_protein_g": 170, "target_carbs_g": 210, "target_fat_g": 60},
    )
    client.post(
        "/api/nutrition/entries",
        json={
            "date": "2026-06-02",
            "meal_type": "ogle",
            "status": "eaten",
            "custom_name": "Günlük Yenilen",
            "grams": 800,
            "calories": 2000,
            "protein_g": 170,
            "carbs_g": 200,
            "fat_g": 55,
        },
    )
    sim_over = client.post(
        "/api/whatif/simulate",
        json={
            "date": "2026-06-02",
            "custom_name": "Künefe",
            "grams": 180,
            "custom_calories": 640,
            "custom_protein_g": 12,
            "custom_carbs_g": 82,
            "custom_fat_g": 29,
            "include_ai_comment": False,
        },
    ).json()
    assert sim_over["theoretical_fat_g"] > 50
    assert sim_over["rebalance_suggestions"] == []
    assert sim_over["next_day_banking_option"]["walk_minutes_equivalent"] >= 80
    assert sim_over["next_day_banking_option"]["carry_over_kcal"] >= 500


def test_ai_connection_and_web_search_graceful_fallback(
    client: TestClient, monkeypatch
) -> None:
    from app.services import ai_coach, web_search

    # Empty Gemini key -> clean ok=False diagnostic, no 500 error
    res_gem = client.post(
        "/api/ai/test-connection",
        json={"provider": "gemini", "api_key": "", "api_model": "gemini-2.0-flash"},
    )
    assert res_gem.status_code == 200
    assert res_gem.json()["ok"] is False

    # Empty OpenAI-compat key -> clean ok=False diagnostic
    res_oai = client.post(
        "/api/ai/test-connection",
        json={"provider": "openai_compat", "api_key": "", "api_base_url": "https://api.groq.com/openai/v1"},
    )
    assert res_oai.status_code == 200
    assert res_oai.json()["ok"] is False

    # Web search network failure must never crash /api/chat/send
    monkeypatch.setattr(ai_coach, "_call_llm", lambda *args, **kwargs: (None, "offline-rag", "mock_offline"))
    monkeypatch.setattr(ai_coach, "search_live_sources_with_meta", lambda *args, **kwargs: ([], "mock_net_err"))
    monkeypatch.setattr(web_search, "search_europepmc", lambda *args, **kwargs: ([], "mock_err"))

    res_chat = client.post(
        "/api/chat/send",
        json={
            "message": "Kreatin definasyonda su tutar mı?",
            "use_web_search": True,
            "context_mode": "general",
        },
    )
    assert res_chat.status_code == 200
    assert len(res_chat.json()["assistant_message"]["rag_sources"]) >= 1


def test_spa_client_routes_and_pwa_assets(client: TestClient) -> None:
    # React Router SPA fallback routes
    for path in ("/", "/beslenme", "/what-if", "/antrenman", "/kilo", "/koclar", "/sohbet", "/ayarlar"):
        r = client.get(path)
        assert r.status_code == 200
        assert "<!doctype html>" in r.text.lower() or "<html" in r.text.lower()

    # PWA manifest & icon served cleanly from frontend/dist
    r_man = client.get("/manifest.json")
    assert r_man.status_code == 200
    assert "Kalori Takip" in r_man.text

    r_icon = client.get("/icon-192.png")
    assert r_icon.status_code == 200


def test_ollama_payload_includes_num_predict_and_keep_alive(monkeypatch) -> None:
    import httpx
    from app.services.ai_coach import _call_llm

    captured: list[dict] = []

    class DummyResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"message": {"content": "Kısa ve net koç cevabı."}}

    class DummyClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url: str, json: dict, **kwargs):
            captured.append(json)
            return DummyResp()

    monkeypatch.setattr(httpx, "Client", DummyClient)

    settings = {
        "provider": "ollama",
        "ollama_url": "http://127.0.0.1:11434",
        "ollama_model": "gemma3:4b",
        "temperature": 0.35,
    }
    text, model, err = _call_llm(settings, [{"role": "user", "content": "Merhaba"}], timeout=90.0)
    assert text == "Kısa ve net koç cevabı."
    assert model == "ollama/gemma3:4b"
    assert err is None
    assert captured[-1]["keep_alive"] == "15m"
    assert captured[-1]["options"]["num_ctx"] == 8192
    assert captured[-1]["options"]["num_predict"] == 800

    _call_llm(settings, [{"role": "user", "content": "What-if"}], timeout=25.0, max_tokens=280)
    assert captured[-1]["options"]["num_predict"] == 280

