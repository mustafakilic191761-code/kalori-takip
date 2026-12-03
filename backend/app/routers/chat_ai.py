"""AI Coach chat sessions, persistent memory, feedback, AI settings & LoRA JSONL export."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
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
    get_ai_settings,
    get_session_messages,
    list_chat_sessions,
    send_chat_message,
    test_ai_connection,
    update_ai_settings,
)
from app.utils import now_iso

router = APIRouter(prefix="/api", tags=["chat-ai"])


# ---------- Chat Sessions & Messages ----------
@router.get("/chat/sessions")
def get_sessions() -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_chat_sessions(conn)


@router.post("/chat/sessions", status_code=201)
def post_session(payload: ChatSessionCreate | None = None) -> dict[str, Any]:
    title = payload.title if payload else None
    with get_conn() as conn:
        return create_chat_session(conn, title)


@router.get("/chat/sessions/{session_id}/messages")
def get_messages(session_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return get_session_messages(conn, session_id)


@router.delete("/chat/sessions/{session_id}")
def delete_session(session_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Sohbet oturumu bulunamadı (id={session_id}).")
        conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    return {"status": "deleted", "id": session_id}


@router.post("/chat/send")
def chat_send(payload: ChatSendRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return send_chat_message(conn, payload.model_dump())


@router.post("/chat/messages/{message_id}/feedback")
def submit_feedback(message_id: int, payload: MessageFeedbackRequest) -> dict[str, Any]:
    with get_conn() as conn:
        msg = conn.execute("SELECT id FROM chat_messages WHERE id = ?", (message_id,)).fetchone()
        if msg is None:
            raise HTTPException(status_code=404, detail=f"Mesaj bulunamadı (id={message_id}).")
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
def get_memory() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM ai_memory ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


@router.post("/memory", status_code=201)
def post_memory(payload: MemoryCreate) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO ai_memory (category, fact, source, created_at) VALUES (?, ?, ?, ?)",
            (payload.category.strip() or "genel", payload.fact.strip(), payload.source or "manual", now_iso()),
        )
        row = conn.execute("SELECT * FROM ai_memory WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.delete("/memory/{memory_id}")
def delete_memory(memory_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM ai_memory WHERE id = ?", (memory_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Hafıza kaydı bulunamadı (id={memory_id}).")
        conn.execute("DELETE FROM ai_memory WHERE id = ?", (memory_id,))
    return {"status": "deleted", "id": memory_id}


# ---------- AI Settings, Connection Test & LoRA Export ----------
@router.get("/ai/settings")
def read_ai_settings() -> dict[str, Any]:
    with get_conn() as conn:
        return get_ai_settings(conn)


@router.put("/ai/settings")
def write_ai_settings(payload: AISettingsUpdate) -> dict[str, Any]:
    with get_conn() as conn:
        return update_ai_settings(conn, payload.model_dump(exclude_unset=True))


@router.post("/ai/test-connection")
def ai_test_connection(payload: AITestConnectionRequest | None = None) -> dict[str, Any]:
    override = payload.model_dump(exclude_unset=True) if payload else None
    with get_conn() as conn:
        return test_ai_connection(conn, override=override)


@router.get("/ai/lora-export")
def ai_lora_export() -> PlainTextResponse:
    with get_conn() as conn:
        jsonl_content = export_lora_jsonl(conn)
    return PlainTextResponse(
        content=jsonl_content,
        media_type="application/x-ndjson; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="lora_dataset.jsonl"'},
    )
