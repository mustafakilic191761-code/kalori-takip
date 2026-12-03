"""FastAPI application entrypoint with CORS, all /api/* routers, and SPA static serving."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR
from app.db import init_db
from app.routers import (
    backup,
    chat_ai,
    coaches,
    foods,
    health,
    nutrition,
    profile,
    weight,
    whatif,
    workouts,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="Kalori Takip API",
    version="1.0.0",
    description="Kişisel kalori/makro planlama, What-If dinamik dengeleme, ağırlık/antrenman ve yerel AI Koç API'si.",
    lifespan=lifespan,
)

# Open CORS for Vite dev server (5173) and iPhone 17 LAN access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all API routers
app.include_router(health.router)
app.include_router(profile.router)
app.include_router(foods.router)
app.include_router(nutrition.router)
app.include_router(whatif.router)
app.include_router(weight.router)
app.include_router(workouts.router)
app.include_router(coaches.router)
app.include_router(chat_ai.router)
app.include_router(backup.router)


def _mount_spa(application: FastAPI, dist_dir: Path) -> None:
    """Serve compiled frontend SPA if frontend/dist exists, with React Router fallback."""
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API endpoint not found.")

        if not dist_dir.is_dir():
            return {
                "app": "Kalori Takip API",
                "status": "running",
                "docs": "/docs",
                "note": "frontend/dist henüz derlenmedi.",
            }

        # Serve static root files like manifest.json, icon-192.png, icon-512.png, icon.svg, favicon.ico
        if full_path:
            candidate = (dist_dir / full_path).resolve()
            try:
                candidate.relative_to(dist_dir.resolve())
                if candidate.is_file():
                    return FileResponse(str(candidate))
            except ValueError:
                pass

        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="index.html not found.")


_mount_spa(app, FRONTEND_DIST_DIR)
