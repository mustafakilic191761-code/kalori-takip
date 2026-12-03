"""Live free scientific article (EuropePMC / PubMed) and DuckDuckGo web search with graceful fallback."""

from __future__ import annotations

from typing import Any

import httpx

EUROPEPMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

# Quick Turkish -> English scientific keyword enrichments for PubMed/EuropePMC
_SCI_HINTS: dict[str, str] = {
    "ac karnina": "fasted cardio fat oxidation",
    "kardiyo": "aerobic exercise fat loss",
    "yesil cay": "green tea EGCG thermogenesis fat oxidation",
    "siyah cay": "black tea catechins caffeine metabolism",
    "su tutumu": "glycogen water retention sodium",
    "odem": "sodium fluid retention cortisol",
    "kalori bankaciligi": "intermittent energy restriction calorie shifting",
    "patates": "potato satiety glycogen",
    "kreatin": "creatine monohydrate resistance training body composition",
    "uyku": "sleep restriction fat loss lean mass",
    "protein": "dietary protein resistance training energy deficit",
    "refeed": "refeed diet break energy deficit resistance training",
    "guc kaybi": "strength loss caloric restriction resistance training",
    "plato": "weight loss plateau metabolic adaptation NEAT",
    "kafein": "caffeine ergogenic resistance exercise",
}


def _build_pubmed_query(query: str) -> str:
    from app.utils import normalize_tr

    q_norm = normalize_tr(query)
    hints = [en for tr, en in _SCI_HINTS.items() if tr in q_norm]
    if hints:
        return " ".join(hints[:2])
    return f"{query} nutrition exercise physiology"


def search_europepmc(query: str, max_results: int = 3, timeout: float = 5.0) -> list[dict[str, Any]]:
    """Query EuropePMC (open PubMed index) without any API key; returns [] on any network error."""
    pm_query = _build_pubmed_query(query)
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(
                EUROPEPMC_URL,
                params={
                    "query": f"({pm_query}) AND (SRC:MED)",
                    "format": "json",
                    "pageSize": max_results,
                    "resultType": "lite",
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return []

    results: list[dict[str, Any]] = []
    for item in data.get("resultList", {}).get("result", [])[:max_results]:
        pmid = item.get("pmid") or item.get("id") or ""
        title = (item.get("title") or "").strip().rstrip(".")
        journal = item.get("journalTitle") or ""
        year = item.get("pubYear") or ""
        authors = item.get("authorString") or ""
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
    return results


def search_duckduckgo(query: str, max_results: int = 3) -> list[dict[str, Any]]:
    """Query DuckDuckGo via ddgs package; returns [] gracefully if unavailable/offline."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except ImportError:
            return []

    results: list[dict[str, Any]] = []
    try:
        with DDGS(timeout=5) as ddgs:
            hits = list(ddgs.text(f"{query} beslenme fitness", region="tr-tr", max_results=max_results))
            for h in hits[:max_results]:
                title = (h.get("title") or "").strip()
                url = (h.get("href") or h.get("link") or "").strip()
                body = (h.get("body") or h.get("snippet") or "").strip()
                if title and url:
                    results.append(
                        {
                            "source": "Web",
                            "title": title,
                            "url": url,
                            "snippet": body[:240],
                        }
                    )
    except Exception:
        return []
    return results


def search_live_sources(query: str, max_total: int = 4) -> list[dict[str, Any]]:
    """Combine EuropePMC scientific articles and DuckDuckGo web results safely."""
    papers = search_europepmc(query, max_results=2)
    web = search_duckduckgo(query, max_results=max(1, max_total - len(papers)))
    combined = papers + web
    return combined[:max_total]
