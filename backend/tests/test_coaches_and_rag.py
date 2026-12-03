"""Tests for 12 Turkish coaches library, 9 comparison topics, alias search & FTS5 RAG knowledge base."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import get_conn
from app.services.rag import find_relevant_coach_refs, search_knowledge


def test_12_turkish_coaches_and_alias_search(client: TestClient) -> None:
    coaches = client.get("/api/coaches").json()
    assert len(coaches) == 12

    names = [c["name"] for c in coaches]
    expected_fragments = [
        "Ağırsağlam",
        "Ege Fitness",
        "Güray Aydın",
        "Berkay Türkkan",
        "Savaş Cebeci",
        "Gökalaf",
        "Serdar Aktolga",
        "Tuna Tavus",
        "Cenk Koçak",
        "Barış Okan Belovacıklı",
        "Şahan Yağcı",
        "Tunahan Güler",
    ]
    for frag in expected_fragments:
        assert any(frag in n for n in names), f"Eksik koç: {frag}"

    # Verify each coach has all 9 stances as an array (matching frontend contract)
    for c in coaches:
        assert isinstance(c["stances"], list)
        assert len(c["stances"]) == 9

    # Alias search: "Şahan Aydın" MUST match "Şahan Yağcı"!
    sahan = client.get("/api/coaches", params={"q": "Şahan Aydın"}).json()
    assert len(sahan) == 1
    assert "Şahan Yağcı" in sahan[0]["name"]

    # Compare endpoint across all 9 required topics
    topics = [
        "fasted_cardio",
        "carb_strategy",
        "protein_target",
        "deficit_size",
        "refeed",
        "cardio_type",
        "training_in_cut",
        "water_sodium",
        "supplements",
    ]
    for t in topics:
        comp = client.get("/api/coaches/compare", params={"topic": t}).json()
        assert comp["topic"] == t
        assert len(comp["scientific_verdict"]) > 40
        assert len(comp["entries"]) == 12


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

        # Query 3: Fasted cardio + coach references
        fc_hits = search_knowledge(conn, "sabah aç karnına kardiyo yağ yakar mı", limit=3)
        assert any("aç karnına" in d["title"].lower() for d in fc_hits)
        coach_refs = find_relevant_coach_refs(conn, "Dr Güray Aydın aç karnına kardiyo hakkında ne diyor?")
        assert any("Güray Aydın" in r["coach_name"] for r in coach_refs)
