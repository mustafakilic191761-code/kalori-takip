"""Phase 2 tests: Cloud AI Fallback Router (Groq -> Gemini -> OpenRouter) & Ollama keep_alive VRAM guard."""

from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    get_env_gemini_model,
    get_env_groq_model,
    get_env_openrouter_model,
    is_cloud_mode,
)
from app.services.ai_coach import _call_llm


def _make_http_status_error(url: str, status_code: int) -> httpx.HTTPStatusError:
    req = httpx.Request("POST", url)
    resp = httpx.Response(status_code=status_code, request=req)
    return httpx.HTTPStatusError(f"HTTP {status_code}", request=req, response=resp)


class _DummyResponse:
    def __init__(self, payload: dict[str, Any], status_code: int = 200, url: str = "https://example.test") -> None:
        self._payload = payload
        self.status_code = status_code
        self._url = url

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise _make_http_status_error(self._url, self.status_code)

    def json(self) -> dict[str, Any]:
        return self._payload


def _clear_cloud_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "GROQ_API_KEY",
        "GROQ_MODEL",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "AI_PROVIDER",
        "DATABASE_URL",
        "RENDER",
        "RAILWAY_ENVIRONMENT",
        "FLY_APP_NAME",
    ):
        monkeypatch.delenv(var, raising=False)


def test_default_models_and_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_cloud_env(monkeypatch)
    assert DEFAULT_GROQ_MODEL == "llama-3.3-70b-versatile"
    assert DEFAULT_GEMINI_MODEL == "gemini-2.5-flash"
    assert DEFAULT_OPENROUTER_MODEL == "meta-llama/llama-3.3-70b-instruct:free"

    assert get_env_groq_model() == "llama-3.3-70b-versatile"
    assert get_env_gemini_model() == "gemini-2.5-flash"
    assert get_env_openrouter_model() == "meta-llama/llama-3.3-70b-instruct:free"

    monkeypatch.setenv("GROQ_MODEL", "llama-3.1-8b-instant")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-pro")
    monkeypatch.setenv("OPENROUTER_MODEL", "qwen/qwen-2.5-72b-instruct:free")

    assert get_env_groq_model() == "llama-3.1-8b-instant"
    assert get_env_gemini_model() == "gemini-2.5-pro"
    assert get_env_openrouter_model() == "qwen/qwen-2.5-72b-instruct:free"


def test_fallback_groq_429_to_gemini_and_logs(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _clear_cloud_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_groq_key")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test_gemini_key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")

    calls: list[dict[str, Any]] = []

    class MockClient:
        def __init__(self, timeout: float = 0.0, **kwargs: Any) -> None:
            self.timeout = timeout

        def __enter__(self) -> "MockClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> _DummyResponse:
            calls.append({"url": url, "timeout": self.timeout, "headers": headers, "json": json})
            if "api.groq.com" in url:
                return _DummyResponse({}, status_code=429, url=url)
            if "generativelanguage.googleapis.com" in url:
                return _DummyResponse(
                    {"candidates": [{"content": {"parts": [{"text": "Gemini yedek koç cevabı."}]}}]},
                    status_code=200,
                    url=url,
                )
            raise AssertionError(f"OpenRouter çağrılmamalıydı, beklenmeyen URL: {url}")

    monkeypatch.setattr(httpx, "Client", MockClient)

    with caplog.at_level(logging.INFO, logger="app.services.ai_coach"):
        text, model_used, err = _call_llm(
            {"provider": "groq", "temperature": 0.35},
            [{"role": "system", "content": "Sistem"}, {"role": "user", "content": "Merhaba"}],
            timeout=90.0,
        )

    assert text == "Gemini yedek koç cevabı."
    assert model_used == f"gemini/{DEFAULT_GEMINI_MODEL}"
    assert err is None
    assert len(calls) == 2
    assert "api.groq.com/openai/v1/chat/completions" in calls[0]["url"]
    assert f"generativelanguage.googleapis.com/v1beta/models/{DEFAULT_GEMINI_MODEL}:generateContent" in calls[1]["url"]
    assert calls[0]["timeout"] == 25.0
    assert calls[1]["timeout"] == 25.0

    warn_logs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
    info_logs = [r.message for r in caplog.records if r.levelno == logging.INFO]
    assert any("groq" in m.lower() and "429" in m for m in warn_logs)
    assert any("gemini" in m.lower() and DEFAULT_GEMINI_MODEL in m for m in info_logs)


def test_fallback_groq_timeout_gemini_503_to_openrouter(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _clear_cloud_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_groq_key")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test_gemini_key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")

    calls: list[dict[str, Any]] = []

    class MockClient:
        def __init__(self, timeout: float = 0.0, **kwargs: Any) -> None:
            self.timeout = timeout

        def __enter__(self) -> "MockClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> _DummyResponse:
            calls.append({"url": url, "timeout": self.timeout, "json": json})
            if "api.groq.com" in url:
                raise httpx.ReadTimeout("Groq timed out")
            if "generativelanguage.googleapis.com" in url:
                return _DummyResponse({}, status_code=503, url=url)
            if "openrouter.ai" in url:
                return _DummyResponse(
                    {"choices": [{"message": {"content": "OpenRouter üçüncü kademe yanıtı."}}]},
                    status_code=200,
                    url=url,
                )
            raise AssertionError(f"Beklenmeyen URL: {url}")

    monkeypatch.setattr(httpx, "Client", MockClient)

    with caplog.at_level(logging.INFO, logger="app.services.ai_coach"):
        text, model_used, err = _call_llm(
            {"provider": "gemini", "temperature": 0.35},
            [{"role": "user", "content": "Antrenman öncesi ne yiyeyim?"}],
            timeout=90.0,
        )

    assert text == "OpenRouter üçüncü kademe yanıtı."
    assert model_used == f"openrouter/{DEFAULT_OPENROUTER_MODEL}"
    assert err is None
    assert len(calls) == 3
    assert "api.groq.com" in calls[0]["url"]
    assert "generativelanguage.googleapis.com" in calls[1]["url"]
    assert "openrouter.ai/api/v1/chat/completions" in calls[2]["url"]
    assert all(c["timeout"] == 25.0 for c in calls)

    info_logs = [r.message for r in caplog.records if r.levelno == logging.INFO]
    assert any("openrouter" in m.lower() for m in info_logs)


@pytest.mark.parametrize(
    ("env_var", "expected_provider", "expected_url_part", "expected_model"),
    [
        ("GROQ_API_KEY", "groq", "api.groq.com/openai/v1/chat/completions", DEFAULT_GROQ_MODEL),
        (
            "GEMINI_API_KEY",
            "gemini",
            f"generativelanguage.googleapis.com/v1beta/models/{DEFAULT_GEMINI_MODEL}:generateContent",
            DEFAULT_GEMINI_MODEL,
        ),
        ("OPENROUTER_API_KEY", "openrouter", "openrouter.ai/api/v1/chat/completions", DEFAULT_OPENROUTER_MODEL),
    ],
)
def test_single_provider_key_works_and_marks_cloud_ready(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    env_var: str,
    expected_provider: str,
    expected_url_part: str,
    expected_model: str,
) -> None:
    _clear_cloud_env(monkeypatch)
    monkeypatch.setenv(env_var, f"test_key_for_{expected_provider}")

    assert is_cloud_mode() is True

    # Health endpoint should report ai_ready=True and active provider/model without pinging Ollama
    health = client.get("/api/health").json()
    assert health["cloud_mode"] is True
    assert health["ai_ready"] is True
    assert health["ai_provider"] == expected_provider
    assert health["active_model"] == expected_model

    called_urls: list[str] = []

    class MockClient:
        def __init__(self, timeout: float = 0.0, **kwargs: Any) -> None:
            self.timeout = timeout

        def __enter__(self) -> "MockClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> _DummyResponse:
            called_urls.append(url)
            if "generativelanguage.googleapis.com" in url:
                return _DummyResponse(
                    {"candidates": [{"content": {"parts": [{"text": "Tek anahtar Gemini yanıtı."}]}}]},
                    status_code=200,
                    url=url,
                )
            return _DummyResponse(
                {"choices": [{"message": {"content": f"Tek anahtar {expected_provider} yanıtı."}}]},
                status_code=200,
                url=url,
            )

    monkeypatch.setattr(httpx, "Client", MockClient)

    with caplog.at_level(logging.INFO, logger="app.services.ai_coach"):
        text, model_used, err = _call_llm(
            {"provider": expected_provider, "temperature": 0.35},
            [{"role": "user", "content": "Protein hedefim kaç?"}],
            timeout=60.0,
        )

    assert err is None
    assert text is not None
    assert model_used == f"{expected_provider}/{expected_model}"
    assert len(called_urls) == 1
    assert expected_url_part in called_urls[0]
    assert any(expected_provider in r.message.lower() for r in caplog.records if r.levelno == logging.INFO)


def test_all_cloud_providers_fail_falls_back_to_offline_rag(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_cloud_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_fail")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_fail")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-fail")

    attempted: list[str] = []

    class AlwaysFailClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "AlwaysFailClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, **kwargs: Any) -> _DummyResponse:
            attempted.append(url)
            if "api.groq.com" in url:
                return _DummyResponse({}, status_code=429, url=url)
            if "generativelanguage.googleapis.com" in url:
                return _DummyResponse({}, status_code=500, url=url)
            raise httpx.ConnectTimeout("OpenRouter timeout")

    monkeypatch.setattr(httpx, "Client", AlwaysFailClient)

    text, model_used, err = _call_llm(
        {"provider": "groq", "temperature": 0.35},
        [{"role": "user", "content": "Kreatin ne zaman alınmalı?"}],
        timeout=90.0,
    )
    assert text is None
    assert model_used == "offline-rag"
    assert err is not None
    assert "429" in err and "500" in err
    assert len(attempted) == 3

    # End-to-end /api/chat/send must gracefully return offline-rag reply
    attempted.clear()
    res = client.post(
        "/api/chat/send",
        json={"message": "Kreatin definasyonda su tutar mı?", "use_web_search": False},
    )
    assert res.status_code == 200
    msg = res.json()["assistant_message"]
    assert msg["model_used"] == "offline-rag"
    assert msg["content"]
    assert len(attempted) == 3


def test_ollama_keep_alive_is_2m_for_vram_protection(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_payloads: list[dict[str, Any]] = []

    class DummyOllamaClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "DummyOllamaClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any], **kwargs: Any) -> _DummyResponse:
            captured_payloads.append(json)
            return _DummyResponse({"message": {"content": "Yerel Ollama yanıtı."}}, status_code=200, url=url)

    monkeypatch.setattr(httpx, "Client", DummyOllamaClient)

    text, model_used, err = _call_llm(
        {
            "provider": "ollama",
            "ollama_url": "http://127.0.0.1:11434",
            "ollama_model": "gemma3:4b",
            "temperature": 0.35,
        },
        [{"role": "user", "content": "Merhaba"}],
        timeout=90.0,
    )
    assert err is None
    assert text == "Yerel Ollama yanıtı."
    assert model_used == "ollama/gemma3:4b"
    assert captured_payloads[-1]["keep_alive"] == "2m"
