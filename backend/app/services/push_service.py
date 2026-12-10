"""Web Push (VAPID) key management, subscriptions, scheduled & post-meal reminders, and Turkey-time dispatcher."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import HTTPException

from app.services.auth_service import get_config_value, set_config_value
from app.services.nutrition_service import get_day_summary
from app.services.supplement_service import get_user_supplements_day
from app.utils import now_iso

logger = logging.getLogger(__name__)
_TR_TZ = timezone(timedelta(hours=3))


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _generate_vapid_keypair() -> tuple[str, str]:
    """Generate ECDSA P-256 keypair: (public_key_65b_b64url, private_key_32b_b64url)."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_bytes = priv.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    priv_bytes = priv.private_numbers().private_value.to_bytes(32, "big")
    return _b64url(pub_bytes), _b64url(priv_bytes)


def ensure_vapid_keys(conn: Any) -> tuple[str, str]:
    """Return (public_key, private_key) from env or persistent app_config (auto-generated on first use)."""
    env_pub = (os.environ.get("VAPID_PUBLIC_KEY") or "").strip()
    env_priv = (os.environ.get("VAPID_PRIVATE_KEY") or "").strip()
    if env_pub and env_priv:
        return env_pub, env_priv

    pub = get_config_value(conn, "vapid_public_key", "").strip()
    priv = get_config_value(conn, "vapid_private_key", "").strip()
    if pub and priv:
        return pub, priv

    pub, priv = _generate_vapid_keypair()
    set_config_value(conn, "vapid_public_key", pub)
    set_config_value(conn, "vapid_private_key", priv)
    return pub, priv


def save_push_subscription(
    conn: Any,
    user_id: int,
    endpoint: str,
    p256dh: str,
    auth: str,
    user_agent: str = "",
) -> dict[str, Any]:
    clean_ep = endpoint.strip()
    now = now_iso()
    existing = conn.execute(
        "SELECT id FROM push_subscriptions WHERE endpoint = ?", (clean_ep,)
    ).fetchone()
    if existing is not None:
        conn.execute(
            """
            UPDATE push_subscriptions
            SET user_id = ?, p256dh = ?, auth = ?, user_agent = ?, created_at = ?
            WHERE id = ?
            """,
            (user_id, p256dh.strip(), auth.strip(), user_agent[:300], now, int(existing["id"])),
        )
        sid = int(existing["id"])
    else:
        cur = conn.execute(
            """
            INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth, user_agent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, clean_ep, p256dh.strip(), auth.strip(), user_agent[:300], now),
        )
        sid = int(cur.lastrowid)

    count = int(
        conn.execute("SELECT COUNT(*) FROM push_subscriptions WHERE user_id = ?", (user_id,)).fetchone()[0]
    )
    return {"ok": True, "id": sid, "subscriptions": count}


def delete_push_subscription(conn: Any, user_id: int, endpoint: str | None = None) -> dict[str, Any]:
    if endpoint and endpoint.strip():
        conn.execute(
            "DELETE FROM push_subscriptions WHERE user_id = ? AND endpoint = ?",
            (user_id, endpoint.strip()),
        )
    else:
        conn.execute("DELETE FROM push_subscriptions WHERE user_id = ?", (user_id,))
    count = int(
        conn.execute("SELECT COUNT(*) FROM push_subscriptions WHERE user_id = ?", (user_id,)).fetchone()[0]
    )
    return {"ok": True, "subscriptions": count}


def send_push_to_user(
    conn: Any,
    user_id: int,
    title: str,
    body: str,
    url: str = "/",
    tag: str = "kalori-takip",
) -> dict[str, int]:
    """Send Web Push notification to all active subscriptions for user_id; prunes 404/410 dead endpoints."""
    subs = conn.execute(
        "SELECT * FROM push_subscriptions WHERE user_id = ? ORDER BY id ASC", (user_id,)
    ).fetchall()
    if not subs:
        return {"sent": 0, "failed": 0, "subscriptions": 0}

    _, priv_key = ensure_vapid_keys(conn)
    raw_sub = (os.environ.get("VAPID_SUBJECT") or "").strip()
    if not raw_sub or raw_sub.lower().endswith(".local"):
        raw_sub = "https://kalori-takip-qrcp.onrender.com"
    vapid_claims = {"sub": raw_sub}
    payload_str = json.dumps(
        {"title": title, "body": body, "url": url, "tag": tag},
        ensure_ascii=False,
    )

    from pywebpush import WebPushException, webpush

    sent = 0
    failed = 0
    dead_ids: list[int] = []
    for s in subs:
        sub_info = {
            "endpoint": s["endpoint"],
            "keys": {"p256dh": s["p256dh"], "auth": s["auth"]},
        }
        try:
            webpush(
                subscription_info=sub_info,
                data=payload_str,
                vapid_private_key=priv_key,
                vapid_claims=vapid_claims,
                ttl=3600,
            )
            sent += 1
        except WebPushException as exc:
            failed += 1
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code in (404, 410):
                dead_ids.append(int(s["id"]))
            logger.warning("WebPush failed for sub %s (status=%s): %s", s["id"], status_code, exc)
        except Exception as exc:
            failed += 1
            logger.warning("WebPush unexpected error for sub %s: %s", s["id"], exc)

    for dead_id in dead_ids:
        conn.execute("DELETE FROM push_subscriptions WHERE id = ?", (dead_id,))

    return {"sent": sent, "failed": failed, "subscriptions": len(subs)}


def _format_reminder(r: Any) -> dict[str, Any]:
    return {
        "id": int(r["id"]),
        "title": str(r["title"]),
        "body": str(r["body"]),
        "reminder_type": str(r["reminder_type"]),
        "schedule_time": str(r["schedule_time"]),
        "days_mask": str(r["days_mask"]),
        "is_enabled": bool(r["is_enabled"]),
        "last_sent_date": str(r["last_sent_date"] or ""),
        "one_shot_at": str(r["one_shot_at"] or ""),
        "created_at": str(r["created_at"] or ""),
    }


def list_user_reminders(conn: Any, user_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM user_reminders WHERE user_id = ? ORDER BY one_shot_at ASC, schedule_time ASC, id ASC",
        (user_id,),
    ).fetchall()
    return [_format_reminder(r) for r in rows]


def create_user_reminder(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    now = now_iso()
    cur = conn.execute(
        """
        INSERT INTO user_reminders (
            user_id, title, body, reminder_type, schedule_time,
            days_mask, is_enabled, last_sent_date, one_shot_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '', '', ?)
        """,
        (
            user_id,
            payload["title"].strip(),
            payload["body"].strip(),
            payload.get("reminder_type") or "custom",
            payload.get("schedule_time") or "09:00",
            (payload.get("days_mask") or "1,2,3,4,5,6,7").strip(),
            1 if payload.get("is_enabled", True) else 0,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM user_reminders WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return _format_reminder(row)


def update_user_reminder(
    conn: Any, user_id: int, reminder_id: int, patch: dict[str, Any]
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM user_reminders WHERE id = ? AND user_id = ?",
        (reminder_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Hatırlatma bulunamadı (id={reminder_id}).")

    cur = dict(row)
    for k in ("title", "body", "reminder_type", "schedule_time", "days_mask"):
        if k in patch and patch[k] is not None:
            cur[k] = str(patch[k]).strip()
    if "is_enabled" in patch and patch["is_enabled"] is not None:
        cur["is_enabled"] = 1 if patch["is_enabled"] else 0

    conn.execute(
        """
        UPDATE user_reminders
        SET title = ?, body = ?, reminder_type = ?, schedule_time = ?, days_mask = ?, is_enabled = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            cur["title"],
            cur["body"],
            cur["reminder_type"],
            cur["schedule_time"],
            cur["days_mask"],
            int(cur["is_enabled"]),
            reminder_id,
            user_id,
        ),
    )
    updated = conn.execute("SELECT * FROM user_reminders WHERE id = ?", (reminder_id,)).fetchone()
    return _format_reminder(updated)


def delete_user_reminder(conn: Any, user_id: int, reminder_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id FROM user_reminders WHERE id = ? AND user_id = ?",
        (reminder_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Hatırlatma bulunamadı (id={reminder_id}).")
    conn.execute("DELETE FROM user_reminders WHERE id = ? AND user_id = ?", (reminder_id, user_id))
    return {"status": "deleted", "id": reminder_id}


def schedule_post_meal_reminder(
    conn: Any,
    user_id: int,
    delay_minutes: int,
    title: str,
    body: str,
    reminder_type: str = "supplement",
) -> dict[str, Any]:
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    fire_utc = now_utc + timedelta(minutes=delay_minutes)
    fire_tr = fire_utc.astimezone(_TR_TZ)
    cur = conn.execute(
        """
        INSERT INTO user_reminders (
            user_id, title, body, reminder_type, schedule_time,
            days_mask, is_enabled, last_sent_date, one_shot_at, created_at
        ) VALUES (?, ?, ?, ?, ?, '', 1, '', ?, ?)
        """,
        (
            user_id,
            title.strip(),
            body.strip(),
            reminder_type,
            fire_tr.strftime("%H:%M"),
            fire_utc.isoformat(),
            now_utc.isoformat(),
        ),
    )
    row = conn.execute("SELECT * FROM user_reminders WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return _format_reminder(row)


def build_lockscreen_summary_body(conn: Any, user_id: int, target_date: str) -> str:
    """Build dynamic live lockscreen summary: remaining kcal, remaining protein & untaken supplements."""
    day = get_day_summary(conn, user_id, target_date)
    rem_cal = round(float(day["remaining"]["calories"]))
    rem_pro = round(float(day["remaining"]["protein_g"]))
    supp_day = get_user_supplements_day(conn, user_id, target_date)
    untaken = [it["name"] for it in supp_day["items"] if it["is_active"] and not it["taken_today"]]

    cal_part = f"Kalan {rem_cal} kcal" if rem_cal >= 0 else f"Hedef +{abs(rem_cal)} kcal aşıldı"
    pro_part = f"Kalan protein {rem_pro}g" if rem_pro >= 0 else "Protein hedefi tamam!"
    if untaken:
        supp_part = f"Alınmayan takviyeler: {', '.join(untaken[:4])}"
    elif supp_day["summary"]["total_active"] > 0:
        supp_part = "Tüm takviyeler alındı ✓"
    else:
        supp_part = "Günlük özeti kontrol et"
    return f"{cal_part} • {pro_part} • {supp_part}"


def _minutes_since_schedule(now_tr: datetime, schedule_hhmm: str) -> int | None:
    try:
        h_s, m_s = schedule_hhmm.split(":")
        sched_min = int(h_s) * 60 + int(m_s)
    except Exception:
        return None
    now_min = now_tr.hour * 60 + now_tr.minute
    return now_min - sched_min


def dispatch_due_reminders(conn: Any, now_utc: datetime | None = None) -> dict[str, int]:
    """Dispatch due recurring (Turkey UTC+3) and one-shot reminders; returns counts."""
    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    now_tr = ref_utc.astimezone(_TR_TZ)
    tr_today = now_tr.date().isoformat()
    tr_weekday = str(now_tr.isoweekday())  # 1=Mon .. 7=Sun

    rows = conn.execute("SELECT * FROM user_reminders WHERE is_enabled = 1 ORDER BY id ASC").fetchall()
    dispatched = 0
    sent_total = 0
    failed_total = 0

    for r in rows:
        rid = int(r["id"])
        uid = int(r["user_id"])
        rtype = str(r["reminder_type"])
        one_shot = str(r["one_shot_at"] or "").strip()

        is_due = False
        if one_shot:
            try:
                fire_dt = datetime.fromisoformat(one_shot)
                if fire_dt.tzinfo is None:
                    fire_dt = fire_dt.replace(tzinfo=timezone.utc)
                if fire_dt <= ref_utc:
                    is_due = True
            except ValueError:
                continue
        else:
            if str(r["last_sent_date"] or "") == tr_today:
                continue
            days = {d.strip() for d in str(r["days_mask"] or "").split(",") if d.strip()}
            if days and tr_weekday not in days:
                continue
            diff_min = _minutes_since_schedule(now_tr, str(r["schedule_time"] or ""))
            if diff_min is not None and 0 <= diff_min < 15:
                is_due = True

        if not is_due:
            continue

        title = str(r["title"])
        body = str(r["body"])
        target_url = "/"
        if rtype == "summary_lockscreen":
            body = build_lockscreen_summary_body(conn, uid, tr_today)
            target_url = "/"
        elif rtype == "supplement":
            target_url = "/takviye"
        elif rtype == "meal":
            target_url = "/beslenme"
        elif rtype == "weight":
            target_url = "/kilo"

        res = send_push_to_user(conn, uid, title=title, body=body, url=target_url, tag=f"rem-{rid}")
        sent_total += res["sent"]
        failed_total += res["failed"]
        dispatched += 1

        if one_shot:
            conn.execute(
                "UPDATE user_reminders SET is_enabled = 0, last_sent_date = ? WHERE id = ?",
                (tr_today, rid),
            )
        else:
            conn.execute(
                "UPDATE user_reminders SET last_sent_date = ? WHERE id = ?",
                (tr_today, rid),
            )

    return {"dispatched": dispatched, "sent": sent_total, "failed": failed_total}
