"""Health & system status endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.db import get_conn
from app.schemas import HealthResponse
from app.services.ai_coach import check_ollama_status, get_ai_settings
from app.utils import get_local_network_urls

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    db_ok = False
    ai_provider = "ollama"
    ollama_url = "http://127.0.0.1:11434"
    ollama_model = "qwen2.5:7b"
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1").fetchone()
            db_ok = True
            settings = get_ai_settings(conn)
            ai_provider = settings["provider"]
            ollama_url = settings["ollama_url"]
            ollama_model = settings["ollama_model"]
    except Exception:
        db_ok = False

    ollama_connected, available_models = check_ollama_status(ollama_url, timeout=1.5)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        db_ok=db_ok,
        ai_provider=ai_provider,
        ollama_connected=ollama_connected,
        ollama_model=ollama_model,
        available_models=available_models,
        local_network_urls=get_local_network_urls(8080),
    )
