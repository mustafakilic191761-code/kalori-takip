"""SQLite FTS5 + Turkish-normalized RAG search over knowledge_docs and Turkish coaches."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from app.utils import normalize_tr, tokenize_tr

_STOPWORDS = {
    "mi", "mu", "mı", "mü", "ve", "ile", "icin", "gibi", "daha", "cok", "az", "bir",
    "bu", "su", "o", "ne", "nasil", "neden", "niye", "ben", "sen", "biz", "benim",
    "bugun", "yarin", "dun", "var", "yok", "olur", "olurmu", "oluyor", "eder", "yapsam",
    "yesem", "icsem", "gitsem", "kadar", "gore", "ama", "fakat", "veya", "ya", "da", "de",
    "ki", "en", "her", "sey", "hakinda", "hakkinda", "acaba", "sizce", "sence", "abi",
    "abicigim", "hocam", "koc", "bana", "bunu", "sunu",
}

_TOPIC_KEYWORDS: dict[str, list[str]] = {
    "fasted_cardio": ["ac karnina", "fasted", "sabah kardiyo", "ac kardiyo", "sabah yuruyus"],
    "carb_strategy": ["karbonhidrat", "karb", "pirinc", "patates", "glisemik", "bulgur", "yulaf"],
    "protein_target": ["protein", "losin", "kas koruma", "tavuk", "whey", "gram protein"],
    "deficit_size": ["kalori acigi", "acik", "hizli kilo", "haftalik kilo", "definasyon", "cut"],
    "refeed": ["refeed", "cheat", "diet break", "kacamak", "yukleme", "odul ogunu"],
    "cardio_type": ["hiit", "liss", "egimli yuruyus", "kosu", "bisiklet", "kardiyo turu", "adim"],
    "training_in_cut": ["antrenman", "agirlik", "guc kaybi", "bench", "squat", "tekrar", "hacim", "rpe"],
    "water_sodium": ["su tutumu", "odem", "sodyum", "tuz", "tarti", "su icmek", "kreatin su"],
    "supplements": ["supplement", "takviye", "kreatin", "kafein", "whey", "magnezyum", "omega", "d vitamini"],
}


def _extract_keywords(query: str) -> list[str]:
    tokens = tokenize_tr(query)
    filtered = [t for t in tokens if len(t) >= 2 and t not in _STOPWORDS]
    return filtered if filtered else tokens


def search_knowledge(
    conn: sqlite3.Connection, query: str, limit: int = 4
) -> list[dict[str, Any]]:
    """Query SQLite FTS5 knowledge_fts with Turkish normalization + token scoring fallback."""
    keywords = _extract_keywords(query)
    if not keywords:
        return []

    # Safe FTS5 OR prefix query
    fts_terms = []
    for kw in keywords[:10]:
        safe = re.sub(r"[^a-z0-9]", "", kw)
        if len(safe) >= 2:
            fts_terms.append(f"{safe}*")

    results: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    if fts_terms:
        fts_query = " OR ".join(fts_terms)
        try:
            rows = conn.execute(
                """
                SELECT kd.*, bm25(knowledge_fts) AS rank_score
                FROM knowledge_fts
                JOIN knowledge_docs kd ON kd.id = knowledge_fts.rowid
                WHERE knowledge_fts MATCH ?
                ORDER BY rank_score ASC
                LIMIT ?
                """,
                (fts_query, limit * 2),
            ).fetchall()
            # Re-rank by exact keyword hit count + bm25 so multi-keyword matches win
            scored: list[tuple[float, dict[str, Any]]] = []
            for r in rows:
                d = dict(r)
                hay = d["search_norm"]
                title_norm = normalize_tr(d["title"] + " " + d["tags"])
                hit_count = sum(1 for kw in keywords if kw in hay)
                title_hits = sum(2 for kw in keywords if kw in title_norm)
                score = hit_count + title_hits - float(d.get("rank_score") or 0.0) * 0.15
                scored.append((score, d))
            scored.sort(key=lambda x: -x[0])
            for _, d in scored[:limit]:
                seen_ids.add(d["id"])
                results.append(
                    {
                        "id": d["id"],
                        "slug": d["slug"],
                        "title": d["title"],
                        "category": d["category"],
                        "summary": d["summary"],
                        "content": d["content"],
                        "source_ref": d["source_ref"],
                    }
                )
        except sqlite3.OperationalError:
            pass

    # Fallback scan if FTS returned fewer than limit
    if len(results) < limit:
        all_rows = conn.execute("SELECT * FROM knowledge_docs").fetchall()
        scored_fb: list[tuple[int, dict[str, Any]]] = []
        for r in all_rows:
            if r["id"] in seen_ids:
                continue
            hay = r["search_norm"]
            hits = sum(1 for kw in keywords if kw in hay)
            if hits > 0:
                scored_fb.append((hits, dict(r)))
        scored_fb.sort(key=lambda x: -x[0])
        for _, d in scored_fb[: limit - len(results)]:
            results.append(
                {
                    "id": d["id"],
                    "slug": d["slug"],
                    "title": d["title"],
                    "category": d["category"],
                    "summary": d["summary"],
                    "content": d["content"],
                    "source_ref": d["source_ref"],
                }
            )

    return results


def find_relevant_coach_refs(
    conn: sqlite3.Connection, query: str, limit: int = 3
) -> list[dict[str, Any]]:
    """Find Turkish coaches explicitly mentioned OR holding stances on the query's topic."""
    q_norm = normalize_tr(query)
    if not q_norm:
        return []

    refs: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()

    # 1. Detect matching topic(s)
    matched_topics: list[str] = []
    for topic, kws in _TOPIC_KEYWORDS.items():
        if any(kw in q_norm for kw in kws):
            matched_topics.append(topic)

    # 2. Check if user explicitly named any coach (including aliases like "Şahan Aydın")
    coaches = conn.execute("SELECT * FROM coaches").fetchall()
    named_coaches: list[sqlite3.Row] = []
    for c in coaches:
        name_variants = [c["name"]] + [a.strip() for a in (c["aliases"] or "").split(",") if a.strip()]
        for v in name_variants:
            v_norm = normalize_tr(v)
            if len(v_norm) >= 4 and v_norm in q_norm:
                named_coaches.append(c)
                break
            # Check individual surname/nickname token for unique matches
            parts = [p for p in v_norm.split() if len(p) >= 5]
            if any(p in q_norm for p in parts):
                named_coaches.append(c)
                break

    # Add explicit coach matches first
    for c in named_coaches:
        topic_to_use = matched_topics[0] if matched_topics else "training_in_cut"
        st = conn.execute(
            "SELECT * FROM coach_stances WHERE coach_id = ? AND topic = ?",
            (c["id"], topic_to_use),
        ).fetchone()
        key = (c["id"], topic_to_use)
        if key in seen:
            continue
        seen.add(key)
        refs.append(
            {
                "coach_id": c["id"],
                "coach_name": c["name"],
                "school": c["school"],
                "topic": topic_to_use,
                "stance": st["stance"] if st else c["school"],
                "summary": st["summary"] if st else c["bio"],
                "detail": st["detail"] if st else c["nutrition_style"],
            }
        )
        if len(refs) >= limit:
            return refs

    # 3. Otherwise pull diverse perspectives for the detected topic
    if matched_topics:
        primary_topic = matched_topics[0]
        rows = conn.execute(
            """
            SELECT c.id AS coach_id, c.name AS coach_name, c.school,
                   cs.topic, cs.stance, cs.summary, cs.detail
            FROM coach_stances cs
            JOIN coaches c ON c.id = cs.coach_id
            WHERE cs.topic = ?
            ORDER BY c.id ASC
            """,
            (primary_topic,),
        ).fetchall()
        # Pick contrasting schools (e.g., index 0, 2, 5 -> evidence-based, medical, modern/classic)
        picks = [rows[i] for i in (0, 2, 5, 8, 1) if i < len(rows)]
        for r in picks:
            key = (r["coach_id"], r["topic"])
            if key in seen:
                continue
            seen.add(key)
            refs.append(dict(r))
            if len(refs) >= limit:
                break

    return refs
