"""Live free scientific article (EuropePMC / PubMed) and DuckDuckGo web search with resilient error reporting."""

from __future__ import annotations

import html
import logging
import re
from typing import Any

import httpx

from app.services.rag import extract_keywords
from app.utils import normalize_tr

logger = logging.getLogger(__name__)

EUROPEPMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
_HTML_TAG_RE = re.compile(r"<[^>]+>")

# Concise 1-2 word English scientific terms (keeps EuropePMC latency ~350-800ms!)
_SCI_TERM_MAP: list[tuple[str, str]] = [
    ("sac dokul", '"hair loss" OR "DHT"'),
    ("dht", '"DHT" OR "hair loss"'),
    ("kreatin", '"creatine"'),
    ("ac karnina", '"fasted cardio"'),
    ("yesil cay", '"green tea"'),
    ("siyah cay", '"black tea"'),
    ("su tut", '"water retention"'),
    ("odem", '"fluid retention"'),
    ("sodyum", '"sodium"'),
    ("tuz", '"sodium"'),
    ("kalori bankaciligi", '"calorie shifting"'),
    ("patates", '"potato" AND "satiety"'),
    ("uyku", '"sleep restriction"'),
    ("protein", '"dietary protein"'),
    ("refeed", '"refeed"'),
    ("guc kayb", '"strength" AND "caloric restriction"'),
    ("plato", '"metabolic adaptation"'),
    ("kafein", '"caffeine"'),
    ("aralikli oruc", '"intermittent fasting"'),
    ("testosteron", '"testosterone"'),
    ("kortizol", '"cortisol"'),
    ("kardiyo", '"aerobic exercise"'),
    ("glikojen", '"glycogen"'),
    ("tatlandirici", '"non-nutritive sweeteners"'),
    ("alkol", '"alcohol" AND "protein synthesis"'),
]


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    unescaped = html.unescape(text)
    stripped = _HTML_TAG_RE.sub("", unescaped)
    return re.sub(r"\s+", " ", stripped).strip().rstrip(".")


def _build_pubmed_query(query: str) -> str:
    """Build a crisp, indexed TITLE_ABS query (1-2 core concepts) so EuropePMC answers in <1s."""
    q_norm = normalize_tr(query)
    matched_terms: list[str] = []
    for tr_key, en_clause in _SCI_TERM_MAP:
        if tr_key in q_norm and en_clause not in matched_terms:
            matched_terms.append(en_clause)
        if len(matched_terms) >= 2:
            break

    if len(matched_terms) == 2:
        return f"TITLE_ABS:({matched_terms[0]}) AND TITLE_ABS:({matched_terms[1]}) AND (SRC:MED)"
    if len(matched_terms) == 1:
        return f"TITLE_ABS:({matched_terms[0]}) AND (SRC:MED)"

    # Fallback: pick top 2-3 clean keywords
    kws = [k for k in extract_keywords(query) if len(k) >= 3][:3]
    if kws:
        core = " AND ".join(f'"{k}"' for k in kws[:2])
        return f"TITLE_ABS:({core}) AND (SRC:MED)"
    return 'TITLE_ABS:("nutrition" AND "exercise") AND (SRC:MED)'


def search_europepmc(
    query: str, max_results: int = 3, timeout: float = 6.0
) -> tuple[list[dict[str, Any]], str | None]:
    """Query EuropePMC (open PubMed index) without any API key; returns (results, error)."""
    pm_query = _build_pubmed_query(query)
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(
                EUROPEPMC_URL,
                params={
                    "query": pm_query,
                    "format": "json",
                    "pageSize": max_results,
                    "resultType": "lite",
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.warning("EuropePMC search failed (query=%s): %s", pm_query, exc)
        return [], f"EuropePMC arama hatası: {type(exc).__name__}"

    results: list[dict[str, Any]] = []
    for item in data.get("resultList", {}).get("result", [])[:max_results]:
        pmid = item.get("pmid") or item.get("id") or ""
        title = _clean_text(item.get("title"))
        journal = _clean_text(item.get("journalTitle"))
        year = item.get("pubYear") or ""
        authors = _clean_text(item.get("authorString"))
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "https://europepmc.org/"
        snippet = f"{authors} ({year}) — {journal}".strip(" —")
        if title:
            results.append(
                {
                    "source": "PubMed / EuropePMC",
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                }
            )
    return results, None


_DDG_FILLER = {
    "kullanirken", "kullanimi", "hakkinda", "guncel", "arastirmalar", "arastirma",
    "bilimsel", "diyor", "nedir", "midir", "olur", "yapar", "miyim", "mı", "mu",
    "icmeliyim", "yemeliyim", "gitmeliyim", "istiyorum", "gercekten", "dogru",
    "yanlis", "farki", "nelerdir", "nasil", "neden", "sence", "sizce",
}


def _build_ddg_query(query: str) -> str:
    """Distill long conversational Turkish prompts into 3-4 clean search keywords (no duplicate stems)."""
    from app.utils import tokenize_tr

    raw_tokens = tokenize_tr(query)
    # Keep only unique meaningful original words (avoid injecting partial stems into DuckDuckGo)
    core: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 2 or tok in _DDG_FILLER:
            continue
        if tok in {"ve", "ile", "icin", "gibi", "daha", "cok", "az", "bir", "bu", "su", "ne", "mi", "da", "de", "en", "her"} and tok != "su":
            continue
        if tok not in core:
            core.append(tok)
        if len(core) >= 4:
            break
    if not core:
        return (query or "").strip()[:70]
    if len(core) <= 2:
        return " ".join(core) + " beslenme fitness"
    return " ".join(core)


def search_duckduckgo(
    query: str, max_results: int = 3
) -> tuple[list[dict[str, Any]], str | None]:
    """Query DuckDuckGo via ddgs package with distilled keywords & 3-word retry; returns (results, error)."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except ImportError:
            return [], "ddgs paketi yüklü değil"

    ddg_q = _build_ddg_query(query)
    words = ddg_q.split()
    candidates = [ddg_q]
    if len(words) > 3:
        candidates.append(" ".join(words[:3]))

    results: list[dict[str, Any]] = []
    last_err: str | None = None
    for q_try in candidates:
        try:
            with DDGS(timeout=6) as ddgs:
                hits = list(ddgs.text(q_try, region="tr-tr", max_results=max_results))
                for h in hits[:max_results]:
                    title = _clean_text(h.get("title"))
                    url = (h.get("href") or h.get("link") or "").strip()
                    body = _clean_text(h.get("body") or h.get("snippet"))
                    if title and url:
                        results.append(
                            {
                                "source": "Web",
                                "title": title,
                                "url": url,
                                "snippet": body[:240],
                            }
                        )
            if results:
                return results, None
        except Exception as exc:
            last_err = f"Web arama hatası: {type(exc).__name__}"
            logger.warning("DuckDuckGo search failed (query=%s): %s", q_try, exc)

    return results, last_err if not results else None


def search_live_sources_with_meta(
    query: str, max_total: int = 4
) -> tuple[list[dict[str, Any]], str | None]:
    """Combine EuropePMC scientific articles and DuckDuckGo web results with transparent error info."""
    papers, pm_err = search_europepmc(query, max_results=2)
    web, ddg_err = search_duckduckgo(query, max_results=max(1, max_total - len(papers)))
    combined = (papers + web)[:max_total]

    err_parts = [e for e in (pm_err, ddg_err) if e]
    web_error = "; ".join(err_parts) if (not combined and err_parts) else None
    return combined, web_error


def search_live_sources(query: str, max_total: int = 4) -> list[dict[str, Any]]:
    """Backward-compatible wrapper returning combined live results list."""
    results, _ = search_live_sources_with_meta(query, max_total=max_total)
    return results
