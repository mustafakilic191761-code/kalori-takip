"""FastAPI application entrypoint with CORS, v2 Multi-User Auth/Admin routers, and SPA serving."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR
from app.db import close_db_pool, get_conn, init_db
from app.routers import (
    admin,
    auth,
    backup,
    chat_ai,
    coaches,
    foods,
    health,
    notifications,
    nutrition,
    profile,
    supplements,
    weight,
    whatif,
    widget,
    workouts,
)

logger = logging.getLogger(__name__)


def _run_reminder_dispatch_once() -> None:
    from app.services.push_service import dispatch_due_reminders

    with get_conn() as conn:
        dispatch_due_reminders(conn)


async def _reminder_scheduler_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_run_reminder_dispatch_once)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Background reminder dispatcher iteration failed.")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    scheduler_task: asyncio.Task[None] | None = None
    if os.environ.get("KALORI_DISABLE_SCHEDULER") != "1":
        scheduler_task = asyncio.create_task(_reminder_scheduler_loop())
    try:
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            try:
                await scheduler_task
            except asyncio.CancelledError:
                pass
        close_db_pool()


app = FastAPI(
    title="Kalori Takip API",
    version="2.0.0",
    description="Çoklu kullanıcılı kalori/makro planlama, What-If dinamik dengeleme, ağırlık/antrenman ve AI Koç API'si.",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Sunucu içi beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."},
    )

# Open CORS for Vite dev server (5173), LAN PWA, and cloud deployments
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all API routers
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(profile.router)
app.include_router(foods.router)
app.include_router(nutrition.router)
app.include_router(whatif.router)
app.include_router(weight.router)
app.include_router(workouts.router)
app.include_router(coaches.router)
app.include_router(chat_ai.router)
app.include_router(supplements.router)
app.include_router(notifications.router)
app.include_router(widget.router)
app.include_router(backup.router)


_INDEX_HTML_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}

_STATIC_ASSET_EXTENSIONS = frozenset(
    {
        ".js",
        ".mjs",
        ".css",
        ".png",
        ".svg",
        ".json",
        ".ico",
        ".map",
        ".woff",
        ".woff2",
    }
)


def _is_static_asset_request(full_path: str) -> bool:
    normalized = full_path.strip("/")
    if not normalized:
        return False
    if normalized == "assets" or normalized.startswith("assets/"):
        return True
    return Path(normalized).suffix.lower() in _STATIC_ASSET_EXTENSIONS


def _mount_spa(application: FastAPI, dist_dir: Path) -> None:
    """Serve compiled frontend SPA if frontend/dist exists, with React Router fallback."""
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @application.get("/favicon.ico", include_in_schema=False)
    def serve_favicon():
        icon_ico = dist_dir / "favicon.ico"
        if icon_ico.is_file():
            return FileResponse(str(icon_ico), media_type="image/x-icon")
        icon_svg = dist_dir / "icon.svg"
        if icon_svg.is_file():
            return FileResponse(str(icon_svg), media_type="image/svg+xml")
        return Response(status_code=204)

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API endpoint not found.")

        if not dist_dir.is_dir():
            if _is_static_asset_request(full_path):
                raise HTTPException(status_code=404, detail="Static asset not found.")
            return {
                "app": "Kalori Takip API",
                "status": "running",
                "docs": "/docs",
                "note": "frontend/dist henüz derlenmedi.",
            }

        index_file = dist_dir / "index.html"

        if full_path:
            candidate = (dist_dir / full_path).resolve()
            try:
                candidate.relative_to(dist_dir.resolve())
                if candidate.is_file():
                    if index_file.is_file() and candidate.samefile(index_file):
                        return FileResponse(str(candidate), headers=_INDEX_HTML_HEADERS)
                    return FileResponse(str(candidate))
            except ValueError:
                pass

            if _is_static_asset_request(full_path):
                raise HTTPException(status_code=404, detail="Static asset not found.")

        if index_file.is_file():
            return FileResponse(str(index_file), headers=_INDEX_HTML_HEADERS)
        raise HTTPException(status_code=404, detail="index.html not found.")


_mount_spa(app, FRONTEND_DIST_DIR)
