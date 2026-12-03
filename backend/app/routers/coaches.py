"""Turkish athletes & coaches comparative library endpoints (shared catalog, requires auth)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.seed_coaches import TOPIC_META
from app.services.auth_service import get_current_user
from app.utils import matches_tr_query, normalize_tr

router = APIRouter(prefix="/api/coaches", tags=["coaches"])


@router.get("/topics")
def list_topics(_current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, str]]:
    return [
        {
            "topic": key,
            "topic_title": meta["topic_title"],
            "scientific_verdict": meta["scientific_verdict"],
        }
        for key, meta in TOPIC_META.items()
    ]


@router.get("/compare")
def compare_coaches(
    topic: str = Query(default="fasted_cardio"),
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if topic not in TOPIC_META:
        raise HTTPException(
            status_code=400,
            detail=f"Geçersiz konu anahtarı: '{topic}'. Geçerli konular: {', '.join(TOPIC_META.keys())}",
        )
    meta = TOPIC_META[topic]
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.id AS coach_id, c.name AS coach_name, c.school,
                   cs.stance, cs.summary, cs.detail
            FROM coach_stances cs
            JOIN coaches c ON c.id = cs.coach_id
            WHERE cs.topic = ?
            ORDER BY c.id ASC
            """,
            (topic,),
        ).fetchall()

    return {
        "topic": topic,
        "topic_title": meta["topic_title"],
        "scientific_verdict": meta["scientific_verdict"],
        "entries": [dict(r) for r in rows],
    }


@router.get("")
def list_coaches(
    q: str = Query(default=""),
    school: str = Query(default=""),
    topic: str = Query(default=""),
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        coaches = conn.execute("SELECT * FROM coaches ORDER BY id ASC").fetchall()
        stances_rows = conn.execute("SELECT * FROM coach_stances ORDER BY id ASC").fetchall()

    stances_by_coach: dict[int, dict[str, dict[str, str]]] = {}
    for s in stances_rows:
        stances_by_coach.setdefault(s["coach_id"], {})[s["topic"]] = {
            "topic": s["topic"],
            "topic_title": TOPIC_META.get(s["topic"], {}).get("topic_title", s["topic"]),
            "stance": s["stance"],
            "summary": s["summary"],
            "detail": s["detail"],
        }

    school_norm = normalize_tr(school)
    out: list[dict[str, Any]] = []
    for c in coaches:
        if school_norm and school_norm not in normalize_tr(c["school"]):
            continue
        c_stances = stances_by_coach.get(c["id"], {})
        if topic and topic not in c_stances:
            continue
        if q and not matches_tr_query(
            [
                c["name"],
                c["aliases"],
                c["school"],
                c["specialty"],
                c["bio"],
                c["known_for"],
                c["search_norm"],
            ],
            q,
        ):
            continue

        out.append(
            {
                "id": c["id"],
                "slug": c["slug"],
                "name": c["name"],
                "aliases": c["aliases"],
                "school": c["school"],
                "specialty": c["specialty"],
                "specialties": [s.strip() for s in (c["specialty"] or "").split(",") if s.strip()],
                "bio": c["bio"],
                "philosophy": f"{c['training_style']} {c['nutrition_style']}".strip(),
                "training_style": c["training_style"],
                "nutrition_style": c["nutrition_style"],
                "known_for": c["known_for"],
                "stances": list(c_stances.values()),
            }
        )
    return out
