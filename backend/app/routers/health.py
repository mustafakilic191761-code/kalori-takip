"""Health & system status endpoint (public, dual-DB aware, cloud/Gemini env aware)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import is_cloud_mode, is_postgres
from app.db import get_conn
from app.schemas import HealthResponse
from app.services.ai_coach import (
    DEFAULT_OLLAMA_MODEL,
    get_effective_server_ai_settings,
    resolve_ai_readiness,
)
from app.utils import get_local_network_urls

router = APIRouter(prefix="/api", tags=["health"])


@router.api_route("/ping", methods=["GET", "HEAD"])
@router.api_route("/ping/", methods=["GET", "HEAD"], include_in_schema=False)
def ping() -> dict[str, Any]:
    """Ultra-lightweight zero-DB keep-alive endpoint for uptime monitors (GET & HEAD)."""
    return {"ok": True, "status": "awake"}


@router.api_route("/health", methods=["GET", "HEAD"], response_model=HealthResponse)
@router.api_route("/health/", methods=["GET", "HEAD"], response_model=HealthResponse, include_in_schema=False)
def health_check() -> Any:
    db_ok = False
    db_engine = "postgres" if is_postgres() else "sqlite"
    ai_provider = "ollama"
    ollama_model = DEFAULT_OLLAMA_MODEL
    ai_ready = False
    active_model = DEFAULT_OLLAMA_MODEL
    ollama_connected = False
    available_models: list[str] = []

    try:
        with get_conn() as conn:
            conn.execute("SELECT 1").fetchone()
            db_ok = True
            db_engine = conn.engine
            eff = get_effective_server_ai_settings(conn)
            ai_provider = eff["provider"] or "ollama"
            ollama_model = eff["ollama_model"] or DEFAULT_OLLAMA_MODEL
            status = resolve_ai_readiness(eff, check_ollama=(ai_provider == "ollama"))
            ai_ready = status["ai_ready"]
            active_model = status["active_model"]
            ollama_connected = status["ollama_connected"]
            available_models = status["available_models"]
    except Exception:
        db_ok = False

    cloud = is_cloud_mode()
    payload = HealthResponse(
        status="ok" if db_ok else "degraded",
        db_ok=db_ok,
        db_engine=db_engine,
        ai_provider=ai_provider,
        ai_ready=ai_ready,
        active_model=active_model,
        ollama_connected=ollama_connected,
        ollama_model=ollama_model,
        available_models=available_models,
        local_network_urls=[] if cloud else get_local_network_urls(8080),
        cloud_mode=cloud,
    )
    if not db_ok:
        return JSONResponse(status_code=503, content=payload.model_dump())
    return payload
