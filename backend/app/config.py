"""Configuration, .env auto-loader, and path/environment helpers for Kalori Takip."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "kalori_takip.db"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


def _strip_inline_comment(val: str) -> str:
    """Strip inline # comments outside single/double quotes."""
    in_quote: str | None = None
    for idx, ch in enumerate(val):
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
        elif ch == "#" and in_quote is None:
            if idx == 0 or val[idx - 1].isspace():
                return val[:idx].strip()
    return val.strip()


def _load_single_dotenv(target: Path) -> None:
    if not target.is_file():
        return
    try:
        for raw_line in target.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = _strip_inline_comment(val.strip())
            if not key:
                continue
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            os.environ.setdefault(key, val)
    except OSError:
        pass


def load_dotenv_if_present(env_path: Path | None = None) -> None:
    """Load KEY=VALUE pairs from .env.local then .env (without overriding existing OS env vars)."""
    if env_path is not None:
        _load_single_dotenv(env_path)
        return
    for candidate in (PROJECT_ROOT / ".env.local", PROJECT_ROOT / ".env"):
        _load_single_dotenv(candidate)


# Auto-load .env.local and .env on import
load_dotenv_if_present()


def get_database_url() -> str:
    """Return DATABASE_URL if configured (PostgreSQL or SQLite URL), else empty string."""
    return (os.environ.get("DATABASE_URL") or "").strip()


def is_postgres() -> bool:
    """Return True if active DATABASE_URL points to PostgreSQL."""
    # KALORI_DB_PATH test override always forces SQLite for isolated pytest runs
    if os.environ.get("KALORI_DB_PATH"):
        return False
    url = get_database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def get_db_path() -> Path:
    """Resolve active SQLite DB path; overrideable via KALORI_DB_PATH or sqlite DATABASE_URL."""
    override = os.environ.get("KALORI_DB_PATH")
    if override:
        p = Path(override)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    url = get_database_url()
    if url.lower().startswith("sqlite:///"):
        p = Path(url[len("sqlite:///") :])
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DEFAULT_DB_PATH


def get_lora_export_path(user_id: int | None = None) -> Path:
    """Path where latest LoRA JSONL snapshot is saved."""
    suffix = f"_u{user_id}" if user_id is not None else ""
    if is_postgres():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return DATA_DIR / f"lora_dataset{suffix}.jsonl"
    db_path = get_db_path()
    return db_path.parent / f"lora_dataset{suffix}.jsonl"


DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct:free"


def get_env_gemini_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def get_env_groq_key() -> str:
    return (os.environ.get("GROQ_API_KEY") or "").strip()


def get_env_openrouter_key() -> str:
    return (os.environ.get("OPENROUTER_API_KEY") or "").strip()


def get_env_ai_provider() -> str:
    return (os.environ.get("AI_PROVIDER") or "").strip().lower()


def get_env_gemini_model() -> str:
    return (os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()


def get_env_groq_model() -> str:
    return (os.environ.get("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip()


def get_env_openrouter_model() -> str:
    return (os.environ.get("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL).strip()


def get_env_invite_code() -> str:
    return (os.environ.get("INVITE_CODE") or "KALORI2026").strip().upper()


def get_env_daily_ai_limit() -> int:
    raw = (os.environ.get("DAILY_AI_LIMIT") or "40").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 40


def get_env_app_secret() -> str:
    return (os.environ.get("APP_SECRET") or "").strip()


def is_cloud_mode() -> bool:
    """Detect whether server is running in 7/24 cloud / server-API mode."""
    return bool(
        is_postgres()
        or get_env_gemini_key()
        or get_env_groq_key()
        or get_env_openrouter_key()
        or get_env_ai_provider() in ("gemini", "groq", "openrouter", "openai_compat")
        or os.environ.get("RENDER")
        or os.environ.get("RAILWAY_ENVIRONMENT")
        or os.environ.get("FLY_APP_NAME")
    )
