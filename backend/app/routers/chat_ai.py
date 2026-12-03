"""Per-user AI Coach chat, persistent memory, feedback, role-based AI settings & LoRA export."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.db import get_conn
from app.schemas import (
    AISettingsUpdate,
    AITestConnectionRequest,
    ChatSendRequest,
    ChatSessionCreate,
    MemoryCreate,
    MessageFeedbackRequest,
)
from app.services.ai_coach import (
    create_chat_session,
    export_lora_jsonl,
    get_ai_settings_for_user,
    get_session_messages,
    list_chat_sessions,
    send_chat_message,
    test_ai_connection,
    update_ai_settings_for_user,
)
from app.services.auth_service import get_current_user, require_admin
from app.utils import now_iso

router = APIRouter(prefix="/api", tags=["chat-ai"])


# ---------- Chat Sessions & Messages ----------
@router.get("/chat/sessions")
def get_sessions(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_chat_sessions(conn, int(current_user["id"]))


@router.post("/chat/sessions", status_code=201)
def post_session(
    payload: ChatSessionCreate | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    title = payload.title if payload else None
    with get_conn() as conn:
        return create_chat_session(conn, int(current_user["id"]), title)


@router.get("/chat/sessions/{session_id}/messages")
def get_messages(
    session_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return get_session_messages(conn, int(current_user["id"]), session_id)


@router.delete("/chat/sessions/{session_id}")
def delete_session(
    session_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM chat_sessions WHERE id = ? AND user_id = ?", (session_id, user_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Sohbet oturumu bulunamadı (id={session_id}).")
        conn.execute("DELETE FROM chat_sessions WHERE id = ? AND user_id = ?", (session_id, user_id))
    return {"status": "deleted", "id": session_id}


@router.post("/chat/send")
def chat_send(
    payload: ChatSendRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return send_chat_message(current_user, payload.model_dump())


@router.post("/chat/messages/{message_id}/feedback")
def submit_feedback(
    message_id: int,
    payload: MessageFeedbackRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        msg = conn.execute(
            """
            SELECT cm.id, cm.role
            FROM chat_messages cm
            JOIN chat_sessions cs ON cs.id = cm.session_id
            WHERE cm.id = ? AND cs.user_id = ?
            """,
            (message_id, user_id),
        ).fetchone()
        if msg is None:
            raise HTTPException(status_code=404, detail=f"Mesaj bulunamadı (id={message_id}).")
        if msg["role"] != "assistant":
            raise HTTPException(status_code=400, detail="Yalnızca asistan (koç) mesajları puanlanabilir.")
        now = now_iso()
        conn.execute(
            """
            INSERT INTO lora_feedback (message_id, rating, ideal_response, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(message_id) DO UPDATE SET
                rating = excluded.rating,
                ideal_response = excluded.ideal_response,
                created_at = excluded.created_at
            """,
            (message_id, payload.rating, payload.ideal_response or "", now),
        )
        row = conn.execute(
            "SELECT * FROM lora_feedback WHERE message_id = ?", (message_id,)
        ).fetchone()
        return dict(row)


# ---------- Persistent AI Memory ----------
@router.get("/memory")
def get_memory(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM ai_memory WHERE user_id = ? ORDER BY id DESC",
            (int(current_user["id"]),),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/memory", status_code=201)
def post_memory(
    payload: MemoryCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO ai_memory (user_id, category, fact, source, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, payload.category.strip() or "genel", payload.fact.strip(), payload.source or "manual", now_iso()),
        )
        row = conn.execute("SELECT * FROM ai_memory WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.delete("/memory/{memory_id}")
def delete_memory(
    memory_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM ai_memory WHERE id = ? AND user_id = ?", (memory_id, user_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Hafıza kaydı bulunamadı (id={memory_id}).")
        conn.execute("DELETE FROM ai_memory WHERE id = ? AND user_id = ?", (memory_id, user_id))
    return {"status": "deleted", "id": memory_id}


# ---------- Role-Based AI Settings, Connection Test (Admin) & Per-User LoRA Export ----------
@router.get("/ai/settings")
def read_ai_settings(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_ai_settings_for_user(conn, current_user)


@router.put("/ai/settings")
def write_ai_settings(
    payload: AISettingsUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return update_ai_settings_for_user(conn, current_user, payload.model_dump(exclude_unset=True))


@router.post("/ai/test-connection")
def ai_test_connection(
    payload: AITestConnectionRequest | None = None,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    override = payload.model_dump(exclude_unset=True) if payload else None
    with get_conn() as conn:
        return test_ai_connection(conn, override=override)


@router.get("/ai/lora-export")
def ai_lora_export(
    include_unrated: bool = Query(default=False),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> PlainTextResponse:
    with get_conn() as conn:
        jsonl_content = export_lora_jsonl(
            conn, int(current_user["id"]), include_unrated=include_unrated
        )
    return PlainTextResponse(
        content=jsonl_content,
        media_type="application/x-ndjson; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="lora_dataset.jsonl"'},
    )
