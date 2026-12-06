"""DB-agnostic pure-Python Turkish-stemmed BM25 RAG over knowledge_docs and Turkish coaches."""

from __future__ import annotations

import math
import re
import threading
from collections import Counter
from typing import Any

from app.utils import normalize_tr, tokenize_tr

# Raw Turkish demonstrative "şu" stripped BEFORE normalize_tr so "su" (water!) is preserved!
_RAW_SU_DEMONSTRATIVE_RE = re.compile(r"\b[Şş]u(?:nu|na|nda|ndan|nlar|nlari)?\b")

# Note: "su" (water) is intentionally NOT a stopword!
_STOPWORDS = {
    "mi", "mu", "ve", "ile", "icin", "gibi", "daha", "cok", "az", "bir",
    "bu", "o", "ne", "nasil", "neden", "niye", "ben", "sen", "biz", "benim",
    "bugun", "yarin", "dun", "var", "yok", "olur", "olurmu", "oluyor", "eder", "yapsam",
    "yesem", "icsem", "gitsem", "kadar", "gore", "ama", "fakat", "veya", "ya", "da", "de",
    "ki", "en", "her", "sey", "hakinda", "hakkinda", "acaba", "sizce", "sence", "abi",
    "abicigim", "hocam", "koc", "bana", "bunu", "sunu", "olan", "olarak", "etmek",
    "yapmak", "istiyorum", "lazim", "gerek", "sadece", "kendi", "boyle", "soyle",
}

# Domain-specific Turkish morphological stems & synonym expansions
_EXACT_STEM_MAP: dict[str, list[str]] = {
    "kardiyoya": ["kardiyo"],
    "kardiyoyu": ["kardiyo"],
    "kardiyodan": ["kardiyo"],
    "kardiyoda": ["kardiyo"],
    "kardiyom": ["kardiyo"],
    "sodyumdan": ["sodyum"],
    "sodyumu": ["sodyum"],
    "sodyumun": ["sodyum"],
    "sodyumla": ["sodyum"],
    "proteinim": ["protein"],
    "proteini": ["protein"],
    "proteinin": ["protein"],
    "proteinler": ["protein"],
    "agirligim": ["agirlik"],
    "agirligi": ["agirlik"],
    "agirliklar": ["agirlik"],
    "agirliklarim": ["agirlik"],
    "tutuyorum": ["tutum", "su"],
    "tutuyor": ["tutum"],
    "tutma": ["tutum"],
    "tutmasi": ["tutum"],
    "tutumu": ["tutum"],
    "tutumuna": ["tutum"],
    "kacirdim": ["kacamak", "cheat"],
    "kacirdik": ["kacamak", "cheat"],
    "kacirmak": ["kacamak", "cheat"],
    "bozdum": ["kacamak", "cheat"],
    "bozmak": ["kacamak", "cheat"],
    "dokulmesi": ["dokulme"],
    "dokuluyor": ["dokulme"],
    "dokulur": ["dokulme"],
    "kaslarim": ["kas"],
    "kaslari": ["kas"],
    "kasim": ["kas"],
    "kaslar": ["kas"],
    "agriyor": ["agri", "toparlanma"],
    "agrisi": ["agri", "toparlanma"],
    "uykusuzluk": ["uyku"],
    "uykum": ["uyku"],
    "uyuyamiyorum": ["uyku"],
    "uyudum": ["uyku"],
    "kalorim": ["kalori"],
    "kalorisi": ["kalori"],
    "kaloriler": ["kalori"],
    "kaloriyi": ["kalori"],
    "karbonhidrati": ["karbonhidrat", "karb"],
    "karbonhidratim": ["karbonhidrat", "karb"],
    "karbonhidratlar": ["karbonhidrat", "karb"],
    "yagim": ["yag"],
    "yaglari": ["yag"],
    "yaglanma": ["yag"],
    "tartida": ["tarti"],
    "tartim": ["tarti"],
    "tartiya": ["tarti"],
    "odemi": ["odem"],
    "odemim": ["odem"],
    "kreatini": ["kreatin"],
    "kreatinin": ["kreatin"],
    "kreatinle": ["kreatin"],
    "antrenmanda": ["antrenman"],
    "antrenmani": ["antrenman"],
    "antrenmanim": ["antrenman"],
    "diyette": ["diyet", "definasyon"],
    "diyetim": ["diyet", "definasyon"],
    "diyetimde": ["diyet", "definasyon"],
    "definasyonda": ["definasyon", "cutting"],
    "cuttingde": ["cutting", "definasyon"],
    "patatesi": ["patates"],
    "pirinci": ["pirinc"],
    "baklavayi": ["baklava", "kacamak"],
    "baklava": ["baklava", "kacamak"],
    "lahmacunu": ["lahmacun", "kacamak"],
    "lahmacun": ["lahmacun", "kacamak"],
    "cayi": ["cay"],
    "caylar": ["cay"],
    "kahveyi": ["kahve", "kafein"],
    "suyu": ["su"],
    "suyum": ["su"],
}

_CANONICAL_ROOTS = {
    "kreatin", "protein", "kafein", "kazein", "losin", "glikojen",
    "sodyum", "potasyum", "magnezyum", "kalsiyum", "insulin", "kortizol",
    "testosteron", "leptin", "ghrelin", "definasyon", "hidrasyon", "elektrolit",
    "metabolizma", "karbonhidrat", "kardiyo", "antrenman", "kalori", "patates",
    "pirinc", "bulgur", "yulaf", "baklava", "lahmacun", "tarcin", "kimyon",
    "somon", "tavuk", "yumurta", "yogurt", "peynir", "salata", "brokoli",
    "uyku", "stres", "plato", "refeed", "recomp", "cutting", "bulking",
}

_TR_SUFFIXES = (
    "larimdan", "lerimden", "larindan", "lerinden",
    "larimiz", "lerimiz", "larim", "lerim", "larin", "lerin",
    "indan", "inden", "undan", "unden",
    "iyor", "uyor", "iyorum", "uyorum",
    "masi", "mesi", "mak", "mek",
    "dan", "den", "tan", "ten", "nin", "nun",
    "lar", "ler", "lik", "luk", "siz", "suz",
    "iya", "iye", "iyi", "iyu", "yla", "yle",
    "ya", "ye", "yi", "yu", "da", "de", "ta", "te",
    "im", "um", "in", "un", "si", "su",
)


def _stem_token(tok: str) -> list[str]:
    """Return [original, stemmed_roots...] for a normalized Turkish token."""
    out: list[str] = [tok]
    if tok in _CANONICAL_ROOTS:
        return out
    if tok in _EXACT_STEM_MAP:
        for s in _EXACT_STEM_MAP[tok]:
            if s not in out:
                out.append(s)
        return out

    # Lightweight general Turkish suffix stripping for longer words
    if len(tok) >= 6:
        for suf in _TR_SUFFIXES:
            if tok.endswith(suf) and len(tok) - len(suf) >= 4:
                root = tok[: -len(suf)]
                # Handle consonant softening (g -> k for agirlig -> agirlik)
                if root.endswith("g"):
                    alt = root[:-1] + "k"
                    if alt not in out:
                        out.append(alt)
                if root not in out:
                    out.append(root)
                break
    return out


def extract_keywords(query: str) -> list[str]:
    """Extract normalized Turkish keywords + stemmed roots while keeping 'su' (water)."""
    cleaned = _RAW_SU_DEMONSTRATIVE_RE.sub(" ", query or "")
    tokens = tokenize_tr(cleaned)
    raw_filtered = [t for t in tokens if len(t) >= 2 and t not in _STOPWORDS]
    if not raw_filtered:
        raw_filtered = [t for t in tokens if len(t) >= 2]

    expanded: list[str] = []
    for tok in raw_filtered:
        for stem in _stem_token(tok):
            if stem not in _STOPWORDS and stem not in expanded:
                expanded.append(stem)
    return expanded


# Word-boundary-safe topic patterns (matched on normalized text with \b boundaries!)
_TOPIC_PATTERNS: dict[str, list[str]] = {
    "fasted_cardio": [
        r"\bac\s+karnina\b",
        r"\bfasted\b",
        r"\bsabah\s+kardiyo\w*\b",
        r"\bac\s+kardiyo\w*\b",
        r"\bsabah\s+yuruyus\w*\b",
    ],
    "supplements": [
        r"\bsupplement\w*\b",
        r"\btakviye\w*\b",
        r"\bkreatin\w*\b",
        r"\bkafein\w*\b",
        r"\bwhey\b",
        r"\bmagnezyum\w*\b",
        r"\bomega\s*3\b",
        r"\bd\s*vitamini\b",
        r"\bpre\s*workout\b",
    ],
    "water_sodium": [
        r"\bsu\s+tut\w*\b",
        r"\bodem\w*\b",
        r"\bsodyum\w*\b",
        r"\btuz\b",
        r"\btuzlu\w*\b",
        r"\btarti\w*\b",
        r"\bsu\s+ic\w*\b",
    ],
    "carb_strategy": [
        r"\bkarbonhidrat\w*\b",
        r"\bkarb\b",
        r"\bpirinc\w*\b",
        r"\bpatates\w*\b",
        r"\bglisemik\b",
        r"\bbulgur\w*\b",
        r"\byulaf\w*\b",
    ],
    "protein_target": [
        r"\bprotein\w*\b",
        r"\blosin\b",
        r"\bkas\s+koru\w*\b",
        r"\bgram\s+protein\b",
    ],
    "refeed": [
        r"\brefeed\b",
        r"\bcheat\w*\b",
        r"\bdiet\s+break\b",
        r"\bkacamak\w*\b",
        r"\bkacirdim\b",
        r"\bbaklava\w*\b",
        r"\blahmacun\w*\b",
        r"\bodul\s+ogunu\b",
    ],
    "deficit_size": [
        r"\bkalori\s+acig\w*\b",
        r"\bhizli\s+kilo\b",
        r"\bhaftalik\s+kilo\b",
        r"\bdefinasyon\w*\b",
        r"\bcutting\w*\b",
        r"\bcut\b",
        r"\bplato\w*\b",
    ],
    "cardio_type": [
        r"\bhiit\b",
        r"\bliss\b",
        r"\begimli\s+yuruyus\w*\b",
        r"\bkardiyo\s+tur\w*\b",
        r"\bkardiyo\w*\b",
        r"\badim\s+sayisi\b",
        r"\b10000\s+adim\b",
        r"\bkosu\b",
    ],
    "training_in_cut": [
        r"\bantrenman\w*\b",
        r"\bagirlik\w*\b",
        r"\bguc\s+kayb\w*\b",
        r"\bbench\b",
        r"\bsquat\b",
        r"\bdeadlift\b",
        r"\bhacim\b",
        r"\brpe\b",
        r"\bkaslarim\b",
    ],
}

# Shared surnames that must NOT trigger standalone single-token matching across different coaches
_AMBIGUOUS_SURNAMES = {"aydin", "kaya", "guler", "okan", "baris", "fitness"}

_RAG_CACHE_LOCK = threading.RLock()
_KNOWLEDGE_INDEX_CACHE: dict[str, Any] | None = None
_COACHES_CACHE: dict[str, Any] | None = None


def invalidate_rag_cache() -> None:
    """Clear module-level RAM caches for knowledge BM25 index and coach stances."""
    global _KNOWLEDGE_INDEX_CACHE, _COACHES_CACHE
    with _RAG_CACHE_LOCK:
        _KNOWLEDGE_INDEX_CACHE = None
        _COACHES_CACHE = None


def _doc_tokens(text: str) -> list[str]:
    return [t for t in tokenize_tr(text) if len(t) >= 2]


def _get_knowledge_index(conn: Any) -> dict[str, Any] | None:
    """Load and cache prepared BM25 structures for knowledge_docs (never caches empty tables)."""
    global _KNOWLEDGE_INDEX_CACHE
    with _RAG_CACHE_LOCK:
        if _KNOWLEDGE_INDEX_CACHE is not None:
            return _KNOWLEDGE_INDEX_CACHE

    all_rows = conn.execute("SELECT * FROM knowledge_docs ORDER BY id ASC").fetchall()
    if not all_rows:
        return None

    docs_prepared: list[tuple[dict[str, Any], Counter[str], Counter[str], int]] = []
    total_len = 0
    for r in all_rows:
        d = dict(r)
        body_toks = _doc_tokens(d["search_norm"])
        title_toks = _doc_tokens(f"{d['title']} {d['tags']}")
        body_tf = Counter(body_toks)
        title_tf = Counter(title_toks)
        doc_len = max(1, len(body_toks))
        total_len += doc_len
        docs_prepared.append((d, body_tf, title_tf, doc_len))

    n_docs = len(docs_prepared)
    avgdl = max(1.0, total_len / n_docs)
    index_data = {
        "docs": docs_prepared,
        "n_docs": n_docs,
        "avgdl": avgdl,
    }
    with _RAG_CACHE_LOCK:
        _KNOWLEDGE_INDEX_CACHE = index_data
    return index_data


def _get_coaches_cache(conn: Any) -> dict[str, Any] | None:
    """Load and cache coaches and coach_stances in RAM (never caches empty tables)."""
    global _COACHES_CACHE
    with _RAG_CACHE_LOCK:
        if _COACHES_CACHE is not None:
            return _COACHES_CACHE

    coach_rows = conn.execute("SELECT * FROM coaches ORDER BY id ASC").fetchall()
    if not coach_rows:
        return None

    stance_rows = conn.execute(
        "SELECT * FROM coach_stances ORDER BY coach_id ASC, id ASC"
    ).fetchall()

    coaches = [dict(r) for r in coach_rows]
    coaches_by_id = {c["id"]: c for c in coaches}
    stances_by_coach_topic: dict[tuple[int, str], dict[str, Any]] = {}
    stances_by_topic: dict[str, list[dict[str, Any]]] = {}

    for s_row in stance_rows:
        s = dict(s_row)
        cid = s["coach_id"]
        topic = s["topic"]
        stances_by_coach_topic[(cid, topic)] = s
        coach = coaches_by_id.get(cid)
        if coach is not None:
            stances_by_topic.setdefault(topic, []).append(
                {
                    "coach_id": coach["id"],
                    "coach_name": coach["name"],
                    "school": coach["school"],
                    "topic": topic,
                    "stance": s["stance"],
                    "summary": s["summary"],
                    "detail": s["detail"],
                }
            )

    for rows_list in stances_by_topic.values():
        rows_list.sort(key=lambda item: item["coach_id"])

    cache_data = {
        "coaches": coaches,
        "stances_by_coach_topic": stances_by_coach_topic,
        "stances_by_topic": stances_by_topic,
    }
    if coaches and stance_rows:
        with _RAG_CACHE_LOCK:
            _COACHES_CACHE = cache_data
    return cache_data


def search_knowledge(
    conn: Any, query: str, limit: int = 4
) -> list[dict[str, Any]]:
    """Pure-Python Turkish-stemmed BM25/TF-IDF search (100% identical on SQLite & PostgreSQL, <1ms)."""
    keywords = extract_keywords(query)
    if not keywords:
        return []

    index_data = _get_knowledge_index(conn)
    if not index_data:
        return []

    docs_prepared: list[tuple[dict[str, Any], Counter[str], Counter[str], int]] = index_data["docs"]
    n_docs: int = index_data["n_docs"]
    avgdl: float = index_data["avgdl"]
    doc_freq: Counter[str] = Counter()

    for _, body_tf, _, _ in docs_prepared:
        # Count document frequency per query keyword (prefix-aware for Turkish morphology)
        for kw in keywords:
            if kw in body_tf or any(bt.startswith(kw) for bt in body_tf):
                doc_freq[kw] += 1

    k1 = 1.5
    b = 0.75

    scored: list[tuple[float, dict[str, Any]]] = []
    for d, body_tf, title_tf, doc_len in docs_prepared:
        bm25_score = 0.0
        matched_kws = 0
        for kw in keywords:
            df = doc_freq.get(kw, 0)
            if df == 0:
                continue
            # Exact token match + prefix match on stemmed Turkish forms
            tf_body = body_tf.get(kw, 0)
            if tf_body == 0:
                tf_body = sum(cnt for bt, cnt in body_tf.items() if bt.startswith(kw))
            if tf_body == 0:
                continue

            matched_kws += 1
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = tf_body + k1 * (1.0 - b + b * (doc_len / avgdl))
            bm25_score += idf * ((tf_body * (k1 + 1.0)) / denom)

            # Strong title/tag relevance boost
            tf_title = title_tf.get(kw, 0)
            if tf_title == 0:
                tf_title = sum(cnt for tt, cnt in title_tf.items() if tt.startswith(kw))
            if tf_title > 0:
                bm25_score += idf * 1.85

        if bm25_score > 0:
            # Bonus for matching multiple distinct query concepts
            final_score = bm25_score + matched_kws * 0.45
            scored.append((final_score, d))

    scored.sort(key=lambda x: -x[0])
    return [
        {
            "id": d["id"],
            "slug": d["slug"],
            "title": d["title"],
            "category": d["category"],
            "summary": d["summary"],
            "content": d["content"],
            "source_ref": d["source_ref"],
        }
        for _, d in scored[:limit]
    ]


def _detect_topics(q_norm: str) -> list[str]:
    matched: list[str] = []
    for topic, patterns in _TOPIC_PATTERNS.items():
        if any(re.search(pat, q_norm) for pat in patterns):
            matched.append(topic)
    return matched


def find_relevant_coach_refs(
    conn: Any, query: str, limit: int = 3
) -> list[dict[str, Any]]:
    """Find Turkish coaches explicitly mentioned OR holding stances across matched topics."""
    cleaned = _RAW_SU_DEMONSTRATIVE_RE.sub(" ", query or "")
    q_norm = normalize_tr(cleaned)
    if not q_norm:
        return []

    cache_data = _get_coaches_cache(conn)
    if not cache_data:
        return []

    coaches: list[dict[str, Any]] = cache_data["coaches"]
    stances_by_coach_topic: dict[tuple[int, str], dict[str, Any]] = cache_data["stances_by_coach_topic"]
    stances_by_topic: dict[str, list[dict[str, Any]]] = cache_data["stances_by_topic"]

    refs: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()

    matched_topics = _detect_topics(q_norm)

    # Pass 1: Exact full name or full alias match (prevents "Güray Aydın" pulling "Şahan Aydın"!)
    named_coaches: list[dict[str, Any]] = []
    named_ids: set[int] = set()

    for c in coaches:
        # Build clean normalized name & alias phrases (strip parentheses like "Ağırsağlam (Furkan Kaya)")
        raw_variants = [c["name"]] + [
            a.strip() for a in (c["aliases"] or "").split(",") if a.strip()
        ]
        # Also split parenthesized parts
        variants: list[str] = []
        for rv in raw_variants:
            variants.append(rv)
            for part in re.findall(r"[^()]+", rv):
                if part.strip():
                    variants.append(part.strip())

        matched_full = False
        for v in variants:
            v_norm = normalize_tr(v)
            if len(v_norm) >= 4 and re.search(rf"\b{re.escape(v_norm)}\b", q_norm):
                matched_full = True
                break
        if matched_full:
            named_coaches.append(c)
            named_ids.add(c["id"])

    # Pass 2: Unambiguous unique single-word tokens (only if not matched in Pass 1 and NOT an ambiguous surname!)
    for c in coaches:
        if c["id"] in named_ids:
            continue
        raw_variants = [c["name"]] + [
            a.strip() for a in (c["aliases"] or "").split(",") if a.strip()
        ]
        tokens: set[str] = set()
        for rv in raw_variants:
            for tok in tokenize_tr(rv):
                if len(tok) >= 5 and tok not in _AMBIGUOUS_SURNAMES:
                    tokens.add(tok)
        if any(re.search(rf"\b{re.escape(tok)}\b", q_norm) for tok in tokens):
            named_coaches.append(c)
            named_ids.add(c["id"])

    # Add explicit coach matches first (across primary matched topic)
    for c in named_coaches:
        topic_to_use = matched_topics[0] if matched_topics else "training_in_cut"
        st = stances_by_coach_topic.get((c["id"], topic_to_use))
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

    # If user explicitly named coaches, don't pad with unrelated coaches unless only 1 coach and multiple topics?
    # Better: if user asked specifically "Güray Aydın ve Ağırsağlam ne diyor?", return ONLY those explicitly asked coaches!
    if named_coaches:
        return refs

    # Pass 3: Pull diverse perspectives evenly across ALL matched topics (at least 1 per topic!)
    if matched_topics:
        pick_indices = (0, 2, 5, 8, 1)  # Evidence-based, Medical, Modern, Powerlifting, Practical

        # Round-robin across matched topics so every matched topic gets representation
        for round_idx in range(len(pick_indices)):
            for t_idx, t in enumerate(matched_topics):
                rows = stances_by_topic.get(t) or []
                idx = pick_indices[(round_idx + t_idx) % len(pick_indices)]
                if idx >= len(rows):
                    continue
                r = rows[idx]
                key = (r["coach_id"], r["topic"])
                if key in seen:
                    continue
                seen.add(key)
                refs.append(dict(r))
                if len(refs) >= limit:
                    return refs

    return refs
