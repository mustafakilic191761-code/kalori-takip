"""Web Push notifications (VAPID), push subscriptions, scheduled reminders & post-meal timer endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import (
    PostMealReminderRequest,
    PushSubscribeRequest,
    PushUnsubscribeRequest,
    UserReminderCreate,
    UserReminderUpdate,
)
from app.services.auth_service import get_current_user
from app.services.push_service import (
    create_user_reminder,
    delete_push_subscription,
    delete_user_reminder,
    ensure_vapid_keys,
    list_user_reminders,
    save_push_subscription,
    schedule_post_meal_reminder,
    send_push_to_user,
    update_user_reminder,
)

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("/vapid-public-key")
def get_vapid_public_key() -> dict[str, Any]:
    with get_conn() as conn:
        pub, _ = ensure_vapid_keys(conn)
    return {"public_key": pub, "enabled": True}


@router.post("/subscribe")
def subscribe_push(
    payload: PushSubscribeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    p256dh = payload.keys.p256dh if payload.keys else (payload.p256dh or "")
    auth = payload.keys.auth if payload.keys else (payload.auth or "")
    if not p256dh or not auth:
        raise HTTPException(status_code=422, detail="Push abonelik anahtarları (p256dh, auth) eksik.")
    with get_conn() as conn:
        return save_push_subscription(
            conn,
            user_id=int(current_user["id"]),
            endpoint=payload.endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=payload.user_agent,
        )


@router.delete("/subscribe")
def unsubscribe_push(
    endpoint: str | None = Query(default=None),
    payload: PushUnsubscribeRequest | None = Body(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ep = (payload.endpoint if payload else None) or endpoint
    with get_conn() as conn:
        return delete_push_subscription(conn, int(current_user["id"]), ep)


@router.post("/test")
def test_push_notification(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, int]:
    with get_conn() as conn:
        return send_push_to_user(
            conn,
            user_id=int(current_user["id"]),
            title="Kalori Takip — Bildirim Testi",
            body="Harika! Saatli hatırlatmaların ve kilit ekranı özetlerin bu cihaza ulaşmaya hazır.",
            url="/ayarlar",
            tag="kalori-test",
        )


@router.get("/reminders")
def get_reminders(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_user_reminders(conn, int(current_user["id"]))


@router.post("/reminders", status_code=201)
def create_reminder(
    payload: UserReminderCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return create_user_reminder(conn, int(current_user["id"]), payload.model_dump())


@router.patch("/reminders/{reminder_id}")
def patch_reminder(
    reminder_id: int,
    payload: UserReminderUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return update_user_reminder(
            conn, int(current_user["id"]), reminder_id, payload.model_dump(exclude_unset=True)
        )


@router.delete("/reminders/{reminder_id}")
def remove_reminder(
    reminder_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return delete_user_reminder(conn, int(current_user["id"]), reminder_id)


@router.post("/schedule-post-meal", status_code=201)
def post_meal_reminder(
    payload: PostMealReminderRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return schedule_post_meal_reminder(
            conn,
            user_id=int(current_user["id"]),
            delay_minutes=payload.delay_minutes,
            title=payload.title,
            body=payload.body,
            reminder_type=payload.reminder_type,
        )
