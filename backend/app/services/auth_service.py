"""Multi-user authentication (scrypt + HMAC-SHA256 tokens), invite codes, daily AI quota & admin ops."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, HTTPException, Request

from app.config import (
    get_env_app_secret,
    get_env_daily_ai_limit,
    get_env_invite_code,
    is_cloud_mode,
)
from app.db import DBConnection, get_conn
from app.utils import now_iso

TOKEN_TTL_SECONDS = 365 * 24 * 3600  # 365 days
_USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_BUCKETS: dict[tuple[str, str], deque[float]] = {}
_RATE_LIMIT_LAST_PRUNE: float = 0.0
_RATE_LIMIT_PRUNE_INTERVAL_SEC: float = 300.0
_RATE_LIMIT_PRUNE_THRESHOLD: int = 1000
_DUMMY_PASSWORD_HASH: str | None = None


def _get_dummy_password_hash() -> str:
    global _DUMMY_PASSWORD_HASH
    if _DUMMY_PASSWORD_HASH is None:
        _DUMMY_PASSWORD_HASH = hash_password("kalori-dummy-constant-time-secret")
    return _DUMMY_PASSWORD_HASH


def clear_rate_limits() -> None:
    """Clear in-memory auth rate limit counters (used by tests)."""
    global _RATE_LIMIT_LAST_PRUNE
    with _RATE_LIMIT_LOCK:
        _RATE_LIMIT_BUCKETS.clear()
        _RATE_LIMIT_LAST_PRUNE = 0.0


def _prune_stale_rate_limit_buckets_locked(now_ts: float, window_sec: int) -> int:
    """Remove expired timestamps and delete empty IP buckets (caller must hold _RATE_LIMIT_LOCK)."""
    cutoff = now_ts - window_sec
    stale_keys: list[tuple[str, str]] = []
    for b_key, q in _RATE_LIMIT_BUCKETS.items():
        while q and q[0] <= cutoff:
            q.popleft()
        if not q:
            stale_keys.append(b_key)
    for b_key in stale_keys:
        del _RATE_LIMIT_BUCKETS[b_key]
    return len(stale_keys)


def check_auth_rate_limit(
    client_ip: str, bucket: str, max_attempts: int = 15, window_sec: int = 300
) -> None:
    """Lightweight sliding-window IP rate limiter for public auth endpoints with stale-bucket pruning."""
    global _RATE_LIMIT_LAST_PRUNE
    if os.environ.get("KALORI_DISABLE_RATE_LIMIT") == "1":
        return
    now_ts = time.monotonic()
    key = (bucket, (client_ip or "unknown").strip())
    with _RATE_LIMIT_LOCK:
        if (
            now_ts - _RATE_LIMIT_LAST_PRUNE >= _RATE_LIMIT_PRUNE_INTERVAL_SEC
            or len(_RATE_LIMIT_BUCKETS) >= _RATE_LIMIT_PRUNE_THRESHOLD
        ):
            _prune_stale_rate_limit_buckets_locked(now_ts, window_sec)
            _RATE_LIMIT_LAST_PRUNE = now_ts

        q = _RATE_LIMIT_BUCKETS.setdefault(key, deque())
        cutoff = now_ts - window_sec
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= max_attempts:
            raise HTTPException(
                status_code=429,
                detail="Çok fazla deneme yapıldı. Lütfen birkaç dakika bekleyip tekrar deneyin.",
            )
        q.append(now_ts)


def _utc_today_prefix() -> str:
    return f"{datetime.now(timezone.utc).date().isoformat()}%"


def _pw_fingerprint(password_hash: str) -> str:
    return hashlib.sha256((password_hash or "").encode("utf-8")).hexdigest()[:12]


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def hash_password(password: str) -> str:
    """Hash password with hashlib.scrypt + 16-byte random salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored scrypt hash using constant-time comparison."""
    if not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3:
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(derived, expected)


def get_config_value(conn: DBConnection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM app_config WHERE key = ?", (key,)).fetchone()
    if row is None:
        return default
    return str(row["value"] or "")


def set_config_value(conn: DBConnection, key: str, value: str) -> None:
    now = now_iso()
    conn.execute(
        """
        INSERT INTO app_config (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, value, now),
    )


def get_app_secret(conn: DBConnection) -> str:
    env_sec = get_env_app_secret()
    if env_sec:
        return env_sec
    stored = get_config_value(conn, "app_secret", "")
    if stored:
        return stored
    fresh = secrets.token_hex(32)
    set_config_value(conn, "app_secret", fresh)
    return fresh


def get_invite_code(conn: DBConnection) -> str:
    stored = get_config_value(conn, "invite_code", "")
    return (stored or get_env_invite_code()).strip().upper()


def get_daily_ai_limit(conn: DBConnection) -> int:
    raw = get_config_value(conn, "daily_ai_limit", "")
    try:
        val = int(raw)
        if val >= 1:
            return val
    except ValueError:
        pass
    return get_env_daily_ai_limit()


def create_access_token(conn: DBConnection, user_row: dict[str, Any]) -> str:
    """Create HMAC-SHA256 signed base64url JSON token valid for 365 days (bound to password hash)."""
    payload = {
        "uid": int(user_row["id"]),
        "u": str(user_row["username"]),
        "adm": bool(user_row["is_admin"]),
        "pw": _pw_fingerprint(str(user_row.get("password_hash") or "")),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    secret = get_app_secret(conn).encode("utf-8")
    sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(conn: DBConnection, token: str) -> dict[str, Any]:
    """Verify signature and expiry of signed bearer token; raises HTTP 401 on any issue."""
    if not token or "." not in token:
        raise HTTPException(status_code=401, detail="Geçersiz oturum anahtarı.")
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(status_code=401, detail="Geçersiz oturum anahtarı.")
    payload_b64, sig_b64 = parts
    secret = get_app_secret(conn).encode("utf-8")
    expected_sig = _b64url_encode(
        hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise HTTPException(status_code=401, detail="Oturum doğrulaması başarısız.")
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Oturum verisi okunamadı.") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="Oturum süresi doldu, lütfen yeniden giriş yapın.")
    return payload


def count_user_ai_messages_today(conn: DBConnection, user_id: int) -> int:
    """Count today's (UTC) AI usage across chat, workout_analyze & whatif (excluding offline fallbacks)."""
    today_prefix = _utc_today_prefix()
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM ai_usage_logs
        WHERE user_id = ?
          AND model_used != 'offline-rag'
          AND model_used != 'default-template'
          AND created_at LIKE ?
        """,
        (user_id, today_prefix),
    ).fetchone()
    return int(row["cnt"] if row else 0)


def reserve_ai_usage_slot(
    conn: DBConnection,
    user: dict[str, Any],
    endpoint: str,
    raise_on_limit: bool = True,
) -> tuple[int | None, bool]:
    """Atomically check daily quota and reserve an ai_usage_logs slot before calling LLM."""
    uid = int(user["id"])
    is_admin = bool(user.get("is_admin"))
    if not is_admin:
        limit_val = get_daily_ai_limit(conn)
        used = count_user_ai_messages_today(conn, uid)
        if used >= limit_val:
            if raise_on_limit:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Bugünkü yapay zeka kotana ({used}/{limit_val}) ulaştın! "
                        "Yarın UTC 00:00'da sıfırlanacak; dilersen Mustafa'dan günlük limitini artırmasını isteyebilirsin."
                    ),
                )
            return None, False

    cur = conn.execute(
        """
        INSERT INTO ai_usage_logs (user_id, endpoint, model_used, created_at)
        VALUES (?, ?, 'pending', ?)
        """,
        (uid, endpoint, now_iso()),
    )
    return (int(cur.lastrowid) if cur.lastrowid is not None else None), True


def finalize_ai_usage_slot(
    conn: DBConnection, log_id: int | None, model_used: str | None
) -> None:
    """Update reserved slot with final model_used, or release it if LLM fell back offline/failed."""
    if log_id is None:
        return
    clean_model = (model_used or "").strip()
    if not clean_model or clean_model in ("offline-rag", "default-template", "quota-template"):
        conn.execute("DELETE FROM ai_usage_logs WHERE id = ?", (log_id,))
    else:
        conn.execute(
            "UPDATE ai_usage_logs SET model_used = ? WHERE id = ?",
            (clean_model, log_id),
        )


def format_public_user(conn: DBConnection, user_row: dict[str, Any]) -> dict[str, Any]:
    is_admin = bool(user_row["is_admin"])
    used_today = count_user_ai_messages_today(conn, int(user_row["id"]))
    limit_val = None if is_admin else get_daily_ai_limit(conn)
    return {
        "id": int(user_row["id"]),
        "username": str(user_row["username"]),
        "display_name": str(user_row["display_name"]),
        "is_admin": is_admin,
        "daily_ai_used": used_today,
        "daily_ai_limit": limit_val,
    }


def _clean_username_raw(username: str) -> str:
    return (
        (username or "")
        .strip()
        .replace("İ", "i")
        .replace("I", "i")
        .lower()
        .replace("\u0307", "")
    )


def _normalize_username(username: str) -> str:
    clean = _clean_username_raw(username)
    if not _USERNAME_RE.match(clean):
        raise HTTPException(
            status_code=422,
            detail="Kullanıcı adı 3-32 karakter olmalı ve yalnızca küçük harf, rakam, '.', '_' veya '-' içermelidir.",
        )
    return clean


def _validate_password(password: str) -> str:
    if not password or len(password) < 6:
        raise HTTPException(status_code=422, detail="Şifre en az 6 karakter olmalıdır.")
    if len(password) > 128:
        raise HTTPException(status_code=422, detail="Şifre en fazla 128 karakter olabilir.")
    return password


def _create_default_profile_and_prefs(
    conn: DBConnection, user_id: int, display_name: str
) -> None:
    now = now_iso()
    conn.execute(
        """
        INSERT INTO profiles (
            user_id, name, age, gender, height_cm, current_weight_kg, target_weight_kg,
            weekly_loss_target_kg, activity_level, training_days_per_week, daily_step_goal,
            meal_pattern, supplements, allergies, bmr, tdee, target_calories,
            target_protein_g, target_carbs_g, target_fat_g, target_fiber_g, target_water_ml,
            manual_macros, onboarding_completed, updated_at
        ) VALUES (
            ?, ?, 22, 'male', 178.0, 80.0, 74.0,
            0.5, 'moderate', 4, 10000,
            '3_ogun', '', '', 1800, 2750, 2200,
            170, 240, 60, 30, 3200,
            0, 0, ?
        )
        ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id, display_name, now),
    )
    conn.execute(
        """
        INSERT INTO user_ai_prefs (user_id, tone, enable_auto_web_search, coach_persona_notes, updated_at)
        VALUES (?, 'samimi', 0, '', ?)
        ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id, now),
    )


def get_auth_status(conn: DBConnection) -> dict[str, Any]:
    from app.services.ai_coach import get_effective_server_ai_settings

    user_count = int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
    unactivated_admin = conn.execute(
        "SELECT username FROM users WHERE is_admin = 1 AND password_hash = '' ORDER BY id ASC LIMIT 1"
    ).fetchone()
    needs_setup = (user_count == 0) or (unactivated_admin is not None)

    eff_ai = get_effective_server_ai_settings(conn)
    return {
        "multi_user": True,
        "user_count": user_count,
        "needs_admin_setup": needs_setup,
        "existing_admin_username": unactivated_admin["username"] if unactivated_admin else None,
        "invite_required": True,
        "cloud_mode": is_cloud_mode(),
        "ai_provider": eff_ai["provider"],
    }


def setup_admin(
    conn: DBConnection,
    username: str,
    display_name: str,
    password: str,
    invite_code: str | None = None,
) -> dict[str, Any]:
    status = get_auth_status(conn)
    if not status["needs_admin_setup"]:
        raise HTTPException(
            status_code=403,
            detail="Yönetici kurulumu zaten tamamlanmış. Lütfen giriş yapın.",
        )

    # Cloud bootstrap protection: if running in cloud mode with env INVITE_CODE, require matching code
    env_bootstrap_code = (os.environ.get("INVITE_CODE") or "").strip().upper()
    if is_cloud_mode() and env_bootstrap_code:
        supplied_code = (invite_code or "").strip().upper()
        if not supplied_code or not hmac.compare_digest(supplied_code, env_bootstrap_code):
            raise HTTPException(
                status_code=403,
                detail="Bulut kurulumunda davet kodu sunucudaki INVITE_CODE ayarıyla eşleşmelidir.",
            )

    clean_u = _normalize_username(username)
    clean_name = (display_name or clean_u).strip()[:80] or clean_u
    _validate_password(password)
    pw_hash = hash_password(password)
    now = now_iso()

    unactivated = conn.execute(
        "SELECT * FROM users WHERE is_admin = 1 AND password_hash = '' ORDER BY id ASC LIMIT 1"
    ).fetchone()

    if unactivated is not None:
        # Preserve migrated Mustafa account & ALL existing data (user_id=1)!
        uid = int(unactivated["id"])
        conflict = conn.execute(
            "SELECT id FROM users WHERE username = ? AND id != ?", (clean_u, uid)
        ).fetchone()
        if conflict is not None:
            raise HTTPException(status_code=409, detail="Bu kullanıcı adı zaten kullanılıyor.")
        conn.execute(
            """
            UPDATE users
            SET username = ?, display_name = ?, password_hash = ?, last_login_at = ?
            WHERE id = ?
            """,
            (clean_u, clean_name, pw_hash, now, uid),
        )
        # Ensure profile exists (without overwriting Mustafa's existing age/height/weight/goals!)
        prof = conn.execute("SELECT user_id FROM profiles WHERE user_id = ?", (uid,)).fetchone()
        if prof is None:
            _create_default_profile_and_prefs(conn, uid, clean_name)
        else:
            conn.execute(
                """
                INSERT INTO user_ai_prefs (user_id, tone, enable_auto_web_search, coach_persona_notes, updated_at)
                VALUES (?, 'samimi', 0, '', ?)
                ON CONFLICT(user_id) DO NOTHING
                """,
                (uid, now),
            )
    else:
        cur = conn.execute(
            """
            INSERT INTO users (username, display_name, password_hash, is_admin, created_at, last_login_at)
            VALUES (?, ?, ?, 1, ?, ?)
            """,
            (clean_u, clean_name, pw_hash, now, now),
        )
        uid = int(cur.lastrowid)
        _create_default_profile_and_prefs(conn, uid, clean_name)

    if invite_code and invite_code.strip():
        set_config_value(conn, "invite_code", invite_code.strip().upper()[:32])

    user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    token = create_access_token(conn, user_row)
    return {"token": token, "user": format_public_user(conn, user_row)}


def register_user(
    conn: DBConnection,
    username: str,
    display_name: str,
    password: str,
    invite_code: str,
) -> dict[str, Any]:
    status = get_auth_status(conn)
    if status["needs_admin_setup"]:
        raise HTTPException(
            status_code=400,
            detail="Önce yönetici (Kurucu) hesabının aktifleştirilmesi gerekiyor.",
        )

    expected_code = get_invite_code(conn)
    provided_code = (invite_code or "").strip().upper()
    if not provided_code or not hmac.compare_digest(provided_code, expected_code):
        raise HTTPException(
            status_code=403,
            detail="Davet kodu geçersiz. Lütfen güncel davet kodunu kontrol edin.",
        )

    clean_u = _normalize_username(username)
    clean_name = (display_name or clean_u).strip()[:80] or clean_u
    _validate_password(password)

    existing = conn.execute("SELECT id FROM users WHERE username = ?", (clean_u,)).fetchone()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Bu kullanıcı adı zaten alınmış.")

    now = now_iso()
    pw_hash = hash_password(password)
    cur = conn.execute(
        """
        INSERT INTO users (username, display_name, password_hash, is_admin, created_at, last_login_at)
        VALUES (?, ?, ?, 0, ?, ?)
        """,
        (clean_u, clean_name, pw_hash, now, now),
    )
    uid = int(cur.lastrowid)
    _create_default_profile_and_prefs(conn, uid, clean_name)

    user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    token = create_access_token(conn, user_row)
    return {"token": token, "user": format_public_user(conn, user_row)}


def login_user(conn: DBConnection, username: str, password: str) -> dict[str, Any]:
    clean_u = _clean_username_raw(username)
    row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_u,)).fetchone()
    if row is None:
        # Constant-time dummy verification prevents username enumeration via timing
        verify_password(password or "", _get_dummy_password_hash())
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı.")

    if not row["password_hash"]:
        raise HTTPException(
            status_code=403,
            detail="Kurucu hesabı henüz aktifleştirilmemiş. Lütfen şifre belirleme ekranını tamamlayın.",
        )

    if not verify_password(password or "", row["password_hash"]):
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı.")

    now = now_iso()
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
    user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone())
    token = create_access_token(conn, user_row)
    return {"token": token, "user": format_public_user(conn, user_row)}


def change_user_password(
    conn: DBConnection, user_id: int, current_password: str, new_password: str
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if not verify_password(current_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail="Mevcut şifre hatalı.")
    _validate_password(new_password)
    new_hash = hash_password(new_password)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (new_hash, user_id),
    )
    updated_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
    new_token = create_access_token(conn, updated_row)
    return {"ok": True, "token": new_token}


def get_current_user(request: Request) -> dict[str, Any]:
    """FastAPI dependency: authenticate Bearer token (including pw fingerprint) and return current user dict."""
    auth_header = request.headers.get("Authorization") or ""
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Giriş yapmanız gerekiyor.")
    token = auth_header[7:].strip()

    with get_conn() as conn:
        payload = decode_access_token(conn, token)
        uid = int(payload["uid"])
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if row is None or not row["password_hash"]:
            raise HTTPException(status_code=401, detail="Kullanıcı hesabı bulunamadı veya geçersiz.")
        token_pw = str(payload.get("pw") or "")
        expected_pw = _pw_fingerprint(str(row["password_hash"]))
        if not token_pw or not hmac.compare_digest(token_pw, expected_pw):
            raise HTTPException(
                status_code=401,
                detail="Şifreniz değiştirildiği için oturum sonlandırıldı. Lütfen yeniden giriş yapın.",
            )
        return format_public_user(conn, dict(row))


def require_admin(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """FastAPI dependency: enforce admin privileges (HTTP 403 for non-admin)."""
    if not current_user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Bu işlem için yönetici (Admin) yetkisi gereklidir.")
    return current_user


def enforce_daily_ai_quota(conn: DBConnection, user: dict[str, Any]) -> None:
    """Enforce daily AI quota for non-admin users (HTTP 429 when exceeded); unlimited for Admin."""
    if user.get("is_admin"):
        return
    limit_val = get_daily_ai_limit(conn)
    used = count_user_ai_messages_today(conn, int(user["id"]))
    if used >= limit_val:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Bugünkü yapay zeka sohbet kotana ({used}/{limit_val}) ulaştın! "
                "Yarın gece yarısı sıfırlanacak; dilersen Mustafa'dan günlük limitini artırmasını isteyebilirsin."
            ),
        )


def get_admin_overview(conn: DBConnection) -> dict[str, Any]:
    user_rows = conn.execute("SELECT * FROM users ORDER BY is_admin DESC, id ASC").fetchall()
    users_out: list[dict[str, Any]] = []
    for u in user_rows:
        uid = int(u["id"])
        food_cnt = int(
            conn.execute("SELECT COUNT(*) FROM nutrition_entries WHERE user_id = ?", (uid,)).fetchone()[0]
        )
        workout_cnt = int(
            conn.execute("SELECT COUNT(*) FROM workouts WHERE user_id = ?", (uid,)).fetchone()[0]
        )
        weight_cnt = int(
            conn.execute("SELECT COUNT(*) FROM weight_logs WHERE user_id = ?", (uid,)).fetchone()[0]
        )
        ai_today = count_user_ai_messages_today(conn, uid)
        users_out.append(
            {
                "id": uid,
                "username": u["username"],
                "display_name": u["display_name"],
                "is_admin": bool(u["is_admin"]),
                "created_at": u["created_at"],
                "last_login_at": u["last_login_at"],
                "food_logs_count": food_cnt,
                "workouts_count": workout_cnt,
                "weight_logs_count": weight_cnt,
                "chat_messages_today": ai_today,
            }
        )

    return {
        "invite_code": get_invite_code(conn),
        "daily_ai_limit": get_daily_ai_limit(conn),
        "total_users": len(users_out),
        "users": users_out,
    }


def update_admin_settings(
    conn: DBConnection,
    invite_code: str | None = None,
    daily_ai_limit: int | None = None,
) -> dict[str, Any]:
    if invite_code is not None:
        clean_code = invite_code.strip().upper()
        if len(clean_code) < 3 or len(clean_code) > 32:
            raise HTTPException(status_code=422, detail="Davet kodu 3-32 karakter arasında olmalıdır.")
        set_config_value(conn, "invite_code", clean_code)
    if daily_ai_limit is not None:
        if daily_ai_limit < 1 or daily_ai_limit > 1000:
            raise HTTPException(status_code=422, detail="Günlük AI limiti 1 ile 1000 arasında olmalıdır.")
        set_config_value(conn, "daily_ai_limit", str(int(daily_ai_limit)))

    return {
        "invite_code": get_invite_code(conn),
        "daily_ai_limit": get_daily_ai_limit(conn),
    }


def delete_user_by_admin(conn: DBConnection, admin_id: int, target_user_id: int) -> dict[str, bool]:
    if admin_id == target_user_id:
        raise HTTPException(status_code=400, detail="Kendi yönetici hesabınızı silemezsiniz.")
    row = conn.execute("SELECT id FROM users WHERE id = ?", (target_user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Kullanıcı bulunamadı (id={target_user_id}).")
    # Explicit cleanup guarantees zero orphaned rows on both fresh AND v1-migrated SQLite DBs
    for tbl in (
        "user_widget_tokens",
        "push_subscriptions",
        "user_reminders",
        "supplement_logs",
        "user_supplements",
        "user_magic_links",
        "ai_usage_logs",
        "nutrition_entries",
        "meal_templates",
        "workouts",
        "chat_sessions",
        "ai_memory",
        "user_food_favorites",
        "daily_metrics",
        "weight_logs",
        "user_ai_prefs",
        "profiles",
    ):
        conn.execute(f"DELETE FROM {tbl} WHERE user_id = ?", (target_user_id,))
    conn.execute("DELETE FROM foods WHERE user_id = ?", (target_user_id,))
    conn.execute("DELETE FROM exercises WHERE user_id = ?", (target_user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (target_user_id,))
    return {"ok": True}


def reset_user_password_by_admin(
    conn: DBConnection, target_user_id: int, new_password: str
) -> dict[str, bool]:
    row = conn.execute("SELECT id FROM users WHERE id = ?", (target_user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Kullanıcı bulunamadı (id={target_user_id}).")
    _validate_password(new_password)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (hash_password(new_password), target_user_id),
    )
    return {"ok": True}


_TR_USERNAME_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
    }
)


def _slugify_turkish_username(display_name: str) -> str:
    """Convert Turkish display name into a clean ASCII username base (min 3 chars)."""
    s = (display_name or "").strip().translate(_TR_USERNAME_MAP).lower().replace("\u0307", "")
    s = re.sub(r"[^a-z0-9_.-]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_.-")
    s = s[:24]
    if len(s) < 3:
        s = (s + "_user") if s else "arkadas"
        if len(s) < 3:
            s = "arkadas"
    return s


def _generate_unique_username(
    conn: DBConnection, display_name: str, explicit_username: str | None = None
) -> str:
    if explicit_username and explicit_username.strip():
        clean_u = _normalize_username(explicit_username)
        if conn.execute("SELECT id FROM users WHERE username = ?", (clean_u,)).fetchone() is not None:
            raise HTTPException(status_code=409, detail="Bu kullanıcı adı zaten alınmış.")
        return clean_u

    base = _slugify_turkish_username(display_name)
    if conn.execute("SELECT id FROM users WHERE username = ?", (base,)).fetchone() is None:
        return base

    for suffix in range(2, 1000):
        candidate = f"{base[:26]}_{suffix}"
        if conn.execute("SELECT id FROM users WHERE username = ?", (candidate,)).fetchone() is None:
            return candidate
    raise HTTPException(status_code=409, detail="Benzersiz kullanıcı adı üretilemedi.")


def _create_magic_link_record(
    conn: DBConnection,
    user_id: int,
    expires_hours: int = 168,
    max_uses: int = 5,
) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now_dt = datetime.now(timezone.utc).replace(microsecond=0)
    expires_at = (now_dt + timedelta(hours=expires_hours)).isoformat()
    created_at = now_dt.isoformat()
    conn.execute(
        """
        INSERT INTO user_magic_links (user_id, token_hash, expires_at, use_count, max_uses, last_used_at, created_at)
        VALUES (?, ?, ?, 0, ?, NULL, ?)
        """,
        (user_id, token_hash, expires_at, max_uses, created_at),
    )
    return raw_token, expires_at


def quick_create_user_by_admin(
    conn: DBConnection,
    display_name: str,
    username: str | None = None,
    password: str | None = None,
    expires_hours: int = 168,
) -> dict[str, Any]:
    clean_name = (display_name or "").strip()[:80]
    if not clean_name:
        raise HTTPException(status_code=422, detail="Görünen ad boş olamaz.")

    clean_u = _generate_unique_username(conn, clean_name, username)

    if password and password.strip():
        _validate_password(password)
        raw_pw = password
        temp_password: str | None = None
    else:
        raw_pw = secrets.token_urlsafe(9)
        temp_password = raw_pw

    now = now_iso()
    pw_hash = hash_password(raw_pw)
    cur = conn.execute(
        """
        INSERT INTO users (username, display_name, password_hash, is_admin, created_at, last_login_at)
        VALUES (?, ?, ?, 0, ?, '')
        """,
        (clean_u, clean_name, pw_hash, now),
    )
    uid = int(cur.lastrowid)
    _create_default_profile_and_prefs(conn, uid, clean_name)

    magic_token, expires_at = _create_magic_link_record(
        conn, user_id=uid, expires_hours=expires_hours, max_uses=5
    )
    user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    return {
        "user": format_public_user(conn, user_row),
        "temp_password": temp_password,
        "magic_token": magic_token,
        "magic_path": f"/?giris={magic_token}",
        "expires_at": expires_at,
    }


def create_magic_link_for_user_by_admin(
    conn: DBConnection,
    target_user_id: int,
    expires_hours: int = 168,
    max_uses: int = 5,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (target_user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Kullanıcı bulunamadı (id={target_user_id}).")
    if not row["password_hash"]:
        raise HTTPException(
            status_code=400,
            detail="Bu hesap henüz aktifleştirilmediği için giriş linki üretilemez.",
        )

    magic_token, expires_at = _create_magic_link_record(
        conn, user_id=int(row["id"]), expires_hours=expires_hours, max_uses=max_uses
    )
    return {
        "user_id": int(row["id"]),
        "username": str(row["username"]),
        "display_name": str(row["display_name"]),
        "magic_token": magic_token,
        "magic_path": f"/?giris={magic_token}",
        "expires_at": expires_at,
    }


def login_with_magic_token(conn: DBConnection, token: str) -> dict[str, Any]:
    raw = (token or "").strip()
    if len(raw) < 10:
        raise HTTPException(status_code=401, detail="Giriş linki geçersiz.")

    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    link_row = conn.execute(
        "SELECT * FROM user_magic_links WHERE token_hash = ?",
        (token_hash,),
    ).fetchone()
    if link_row is None:
        raise HTTPException(status_code=401, detail="Giriş linki geçersiz veya süresi dolmuş.")

    now_dt = datetime.now(timezone.utc)
    try:
        exp_dt = datetime.fromisoformat(str(link_row["expires_at"]))
        if exp_dt.tzinfo is None:
            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Giriş linki geçersiz.") from exc

    if exp_dt <= now_dt:
        raise HTTPException(
            status_code=401,
            detail="Bu giriş linkinin süresi dolmuş. Lütfen yöneticiden yeni link isteyin.",
        )

    if int(link_row["use_count"]) >= int(link_row["max_uses"]):
        raise HTTPException(
            status_code=401,
            detail="Bu giriş linki maksimum kullanım sayısına ulaştı. Lütfen yeni link isteyin.",
        )

    uid = int(link_row["user_id"])
    user_row_db = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if user_row_db is None or not user_row_db["password_hash"]:
        raise HTTPException(status_code=401, detail="Kullanıcı hesabı bulunamadı veya geçersiz.")

    now_str = now_iso()
    upd = conn.execute(
        """
        UPDATE user_magic_links
        SET use_count = use_count + 1, last_used_at = ?
        WHERE id = ? AND use_count < max_uses
        """,
        (now_str, int(link_row["id"])),
    )
    if upd.rowcount == 0:
        raise HTTPException(
            status_code=401,
            detail="Bu giriş linki maksimum kullanım sayısına ulaştı. Lütfen yeni link isteyin.",
        )

    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now_str, uid))
    user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    access_token = create_access_token(conn, user_row)
    return {"token": access_token, "user": format_public_user(conn, user_row)}
