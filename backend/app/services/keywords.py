import math
import re
from collections import Counter, defaultdict
from typing import List
from urllib.parse import urlparse

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import CrawlJob, CrawledPage, Keyword

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "have", "are", "was",
    "were", "will", "would", "could", "should", "about", "into", "more", "than", "then",
    "them", "they", "their", "there", "what", "when", "where", "which", "while", "who",
    "how", "all", "any", "can", "not", "but", "you", "our", "out", "use", "using", "used",
    "also", "been", "being", "both", "each", "few", "has", "had", "her", "his", "its",
    "may", "most", "much", "must", "new", "now", "off", "one", "only", "other", "over",
    "own", "per", "same", "see", "she", "some", "such", "two", "very", "way", "well",
    "www", "http", "https", "com", "org", "net", "html", "page", "home",
}

TOKEN_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9-]{2,}\b")


def extract_onpage_keywords(db: Session, project_id: int, crawl_job_id: int, limit: int = 80) -> List[Keyword]:
    """
    Extract real keywords (unigrams & bigrams) from crawled pages using TF-IDF
    and track presence in title, H1, meta description, and URL path.
    """
    pages = db.scalars(
        select(CrawledPage).where(CrawledPage.crawl_job_id == crawl_job_id, CrawledPage.status_code < 400)
    ).all()
    if not pages:
        return []

    doc_tokens: List[List[str]] = []
    term_freq: Counter = Counter()
    doc_freq: Counter = Counter()
    in_title_map: defaultdict[str, bool] = defaultdict(bool)
    in_h1_map: defaultdict[str, bool] = defaultdict(bool)
    in_meta_map: defaultdict[str, bool] = defaultdict(bool)
    in_url_map: defaultdict[str, bool] = defaultdict(bool)

    for p in pages:
        combined_text = " ".join(
            filter(None, [p.title, p.h1_text, p.meta_description, p.body_text_sample or ""])
        ).lower()
        words = [w for w in TOKEN_RE.findall(combined_text) if w not in STOP_WORDS and not w.isdigit()]
        bigrams = [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]
        tokens = words + bigrams
        doc_tokens.append(tokens)

        unique_in_doc = set(tokens)
        for tok in unique_in_doc:
            doc_freq[tok] += 1
        for tok in tokens:
            term_freq[tok] += 1

        title_l = (p.title or "").lower()
        h1_l = (p.h1_text or "").lower()
        meta_l = (p.meta_description or "").lower()
        url_l = (p.path or "").lower().replace("-", " ").replace("/", " ")

        for tok in unique_in_doc:
            if tok in title_l:
                in_title_map[tok] = True
            if tok in h1_l:
                in_h1_map[tok] = True
            if tok in meta_l:
                in_meta_map[tok] = True
            if tok in url_l:
                in_url_map[tok] = True

    total_docs = len(pages)
    scored: List[tuple[str, float, int]] = []
    for term, freq in term_freq.items():
        if freq < 2 and total_docs > 1:
            continue
        tf = freq / max(1, sum(len(d) for d in doc_tokens))
        idf = math.log((1 + total_docs) / (1 + doc_freq[term])) + 1.0
        bonus = 1.0
        if in_title_map[term]:
            bonus += 0.35
        if in_h1_map[term]:
            bonus += 0.25
        if in_meta_map[term]:
            bonus += 0.15
        score = round(tf * idf * bonus * 1000.0, 3)
        scored.append((term, score, freq))

    scored.sort(key=lambda x: x[1], reverse=True)

    # Replace previous measured_onpage keywords for this project
    db.execute(
        delete(Keyword).where(Keyword.project_id == project_id, Keyword.source == "measured_onpage")
    )

    created: List[Keyword] = []
    for term, score, freq in scored[:limit]:
        kw = Keyword(
            project_id=project_id,
            crawl_job_id=crawl_job_id,
            keyword=term[:255],
            source="measured_onpage",
            frequency=freq,
            tf_idf_score=score,
            in_title=in_title_map[term],
            in_h1=in_h1_map[term],
            in_meta=in_meta_map[term],
            in_url=in_url_map[term],
            search_volume=None,
            difficulty=None,
            cpc=None,
        )
        db.add(kw)
        created.append(kw)
    db.commit()
    return created


def fetch_free_autocomplete_suggestions(seeds: List[str]) -> List[str]:
    """
    Query free public DuckDuckGo / Google Suggest autocomplete endpoints for
    seed keyword expansion. Never fabricates search volume or CPC.
    """
    suggestions: List[str] = []
    seen: set[str] = set()

    with httpx.Client(timeout=5.0, headers={"User-Agent": "Splora360/1.0"}) as client:
        for seed in seeds[:5]:
            seed_clean = seed.strip()
            if not seed_clean:
                continue
            try:
                resp = client.get(
                    "https://duckduckgo.com/ac/",
                    params={"q": seed_clean, "type": "list"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list):
                        for item in data[1]:
                            s = str(item).strip().lower()
                            if s and s not in seen:
                                seen.add(s)
                                suggestions.append(s)
            except Exception:
                continue
    return suggestions


def discover_project_keywords(
    db: Session,
    project_id: int,
    seed_keywords: List[str],
    include_autocomplete: bool = True,
) -> List[Keyword]:
    latest_crawl = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(CrawlJob.completed_at.desc())
        .limit(1)
    )

    if latest_crawl:
        extract_onpage_keywords(db, project_id, latest_crawl.id)

    if include_autocomplete:
        effective_seeds = [s.strip() for s in seed_keywords if s.strip()]
        if not effective_seeds:
            top_existing = db.scalars(
                select(Keyword.keyword)
                .where(Keyword.project_id == project_id, Keyword.source == "measured_onpage")
                .order_by(Keyword.tf_idf_score.desc())
                .limit(3)
            ).all()
            effective_seeds = list(top_existing)

        if effective_seeds:
            suggestions = fetch_free_autocomplete_suggestions(effective_seeds)
            existing_terms = set(
                db.scalars(select(Keyword.keyword).where(Keyword.project_id == project_id)).all()
            )
            for idx, sug in enumerate(suggestions[:40]):
                if sug not in existing_terms:
                    existing_terms.add(sug)
                    db.add(
                        Keyword(
                            project_id=project_id,
                            crawl_job_id=latest_crawl.id if latest_crawl else None,
                            keyword=sug[:255],
                            source="estimated_autocomplete",
                            frequency=1,
                            tf_idf_score=round(max(1.0, 20.0 - idx * 0.4), 2),
                            in_title=False,
                            in_h1=False,
                            in_meta=False,
                            in_url=False,
                            search_volume=None,
                            difficulty=None,
                            cpc=None,
                        )
                    )
            db.commit()

    return list(
        db.scalars(
            select(Keyword)
            .where(Keyword.project_id == project_id)
            .order_by(Keyword.tf_idf_score.desc().nulls_last(), Keyword.frequency.desc())
        ).all()
    )
