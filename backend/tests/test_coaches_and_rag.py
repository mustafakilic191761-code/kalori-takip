"""Tests for coaches copyright removal (/api/coaches 404) & FTS5 RAG knowledge base."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import get_conn
from app.services.rag import search_knowledge


def test_coaches_endpoints_removed_for_copyright_safety(client: TestClient) -> None:
    """Real-person / influencer /api/coaches routes MUST NOT be exposed."""
    r_list = client.get("/api/coaches")
    assert r_list.status_code == 404

    r_comp = client.get("/api/coaches/compare", params={"topic": "fasted_cardio"})
    assert r_comp.status_code == 404


def test_rag_fts5_knowledge_base(client: TestClient) -> None:
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        assert count >= 40

        # Query 1: Green tea vs black tea
        tea_hits = search_knowledge(conn, "yeşil çay mı siyah çay mı yağ yakımı", limit=3)
        assert len(tea_hits) >= 1
        assert any("çay" in d["title"].lower() for d in tea_hits)

        # Query 2: Calorie banking 180 kcal -> tomorrow potatoes
        bank_hits = search_knowledge(conn, "180 kalori kaldı yarın patates yesem olur mu", limit=3)
        assert any("bankacılığı" in d["title"].lower() or "patates" in d["title"].lower() for d in bank_hits)

        # Query 3: Fasted cardio
        fc_hits = search_knowledge(conn, "sabah aç karnına kardiyo yağ yakar mı", limit=3)
        assert any("aç karnına" in d["title"].lower() for d in fc_hits)
