"""What-If simulator, dynamic plan apply, and craving rescue endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.db import get_conn
from app.schemas import WhatIfApplyRequest, WhatIfSimulateRequest
from app.services.ai_coach import generate_whatif_ai_comment
from app.services.whatif import apply_whatif_plan, get_craving_rescue, simulate_whatif
from app.utils import today_iso

router = APIRouter(prefix="/api/whatif", tags=["whatif"])


@router.post("/simulate")
def whatif_simulate(payload: WhatIfSimulateRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return simulate_whatif(
            conn,
            payload.model_dump(),
            ai_comment_fn=generate_whatif_ai_comment if payload.include_ai_comment else None,
        )


@router.post("/apply")
def whatif_apply(payload: WhatIfApplyRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return apply_whatif_plan(conn, payload.model_dump())


@router.get("/craving-rescue")
def whatif_craving_rescue(date: str | None = Query(default=None)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_craving_rescue(conn, date or today_iso())
