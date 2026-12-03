"""Configuration and path helpers for Kalori Takip."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "kalori_takip.db"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


def get_db_path() -> Path:
    """Resolve active SQLite DB path; overrideable via KALORI_DB_PATH env var."""
    override = os.environ.get("KALORI_DB_PATH")
    if override:
        p = Path(override)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DEFAULT_DB_PATH


def get_lora_export_path() -> Path:
    """Path where latest LoRA JSONL snapshot is also saved."""
    db_path = get_db_path()
    return db_path.parent / "lora_dataset.jsonl"
