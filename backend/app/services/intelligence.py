import math
import re
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import CrawlJob, CrawledPage, Project, SEOIssue
from app.services.ai_assistant import run_ollama_prompt
from app.services.crawler.parser import canonical_crawl_key

STOP_WORDS = {
    "the", "and", "for", "with", "from", "your", "that", "this", "are", "was", "were",
    "have", "has", "will", "not", "but", "you", "our", "all", "can", "into", "more",
    "page", "home", "index", "com", "www", "http", "https",
}
TOKEN_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9-]{2,}\b")


def _tokenize(text: str) -> List[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOP_WORDS]


def _cosine_sim(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    dot = sum(c1[k] * c2[k] for k in common)
    mag1 = math.sqrt(sum(v * v for v in c1.values()))
    mag2 = math.sqrt(sum(v * v for v in c2.values()))
    if mag1 == 0 or mag2 == 0:
        return 0.0
    return round(dot / (mag1 * mag2), 3)


def detect_cannibalization_and_duplicates(db: Session, project_id: int) -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if not latest:
        return {"has_crawl": False, "cannibalization_groups": [], "near_duplicates": []}

    pages = db.scalars(
        select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id, CrawledPage.status_code < 400)
    ).all()

    # 1. Keyword cannibalization across title + H1 + URL slug tokens
    topic_pages: defaultdict[str, List[Dict[str, Any]]] = defaultdict(list)
    body_vectors: List[tuple[CrawledPage, Counter]] = []

    for p in pages:
        intent_tokens = _tokenize(f"{p.title or ''} {p.h1_text or ''} {p.path.replace('/', ' ').replace('-', ' ')}")
        bigrams = [f"{intent_tokens[i]} {intent_tokens[i+1]}" for i in range(len(intent_tokens) - 1)]
        for term in set(bigrams):
            topic_pages[term].append(
                {
                    "page_id": p.id,
                    "url": p.final_url,
                    "path": p.path,
                    "title": p.title,
                    "h1": p.h1_text,
                    "word_count": p.word_count,
                    "page_score": p.page_score,
                }
            )

        body_tokens = _tokenize(p.body_text_sample or "")
        if len(body_tokens) >= 25:
            body_vectors.append((p, Counter(body_tokens)))

    cannibalization_groups = [
        {
            "topic": topic,
            "competing_count": len(plist),
            "pages": plist[:8],
        }
        for topic, plist in topic_pages.items()
        if len(plist) >= 2
    ]
    cannibalization_groups.sort(key=lambda x: x["competing_count"], reverse=True)

    # 2. Near-duplicate body similarity pairs
    near_duplicates: List[Dict[str, Any]] = []
    sample = body_vectors[:60]
    for i in range(len(sample)):
        p1, v1 = sample[i]
        for j in range(i + 1, len(sample)):
            p2, v2 = sample[j]
            sim = _cosine_sim(v1, v2)
            if sim >= 0.78:
                near_duplicates.append(
                    {
                        "url_a": p1.final_url,
                        "url_b": p2.final_url,
                        "path_a": p1.path,
                        "path_b": p2.path,
                        "similarity": round(sim * 100.0, 1),
                    }
                )
    near_duplicates.sort(key=lambda x: x["similarity"], reverse=True)

    return {
        "has_crawl": True,
        "crawl_id": latest.id,
        "cannibalization_groups": cannibalization_groups[:20],
        "near_duplicates": near_duplicates[:20],
    }


def analyze_sitemap_vs_crawl(db: Session, project_id: int) -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if not latest:
        return {
            "has_crawl": False,
            "robots_txt_found": None,
            "robots_txt_content": None,
            "sitemap_found": None,
            "sitemap_total": 0,
            "in_sitemap_not_crawled": [],
            "crawled_missing_from_sitemap": [],
            "broken_in_sitemap": [],
        }

    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
    sitemap_urls: List[str] = latest.sitemap_urls_json or []
    sitemap_map = {canonical_crawl_key(u): u for u in sitemap_urls}
    crawled_map = {canonical_crawl_key(p.final_url): p for p in pages}

    in_sitemap_not_crawled = [
        url for key, url in sitemap_map.items() if key not in crawled_map
    ]
    crawled_missing_from_sitemap = [
        p.final_url
        for key, p in crawled_map.items()
        if key not in sitemap_map
        and p.status_code < 400
        and not (p.meta_robots and "noindex" in p.meta_robots.lower())
    ]
    broken_in_sitemap = [
        {"url": p.final_url, "status_code": p.status_code}
        for key, p in crawled_map.items()
        if key in sitemap_map and p.status_code >= 400
    ]

    return {
        "has_crawl": True,
        "crawl_id": latest.id,
        "robots_txt_found": latest.robots_txt_found,
        "robots_txt_content": latest.robots_txt_content,
        "sitemap_found": latest.sitemap_found,
        "sitemap_total": len(sitemap_urls),
        "in_sitemap_not_crawled": in_sitemap_not_crawled[:50],
        "crawled_missing_from_sitemap": crawled_missing_from_sitemap[:50],
        "broken_in_sitemap": broken_in_sitemap[:30],
    }


def test_robots_txt(db: Session, project: Project, test_path: str, user_agent: str = "*") -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )
    if not latest:
        return {"has_crawl": False, "allowed": True, "reason": "No completed crawl yet."}

    target_url = test_path if test_path.startswith("http") else urljoin(project.base_url, test_path.lstrip("/"))
    if not latest.robots_txt_found or not latest.robots_txt_content:
        return {
            "has_crawl": True,
            "robots_found": False,
            "tested_url": target_url,
            "user_agent": user_agent,
            "allowed": True,
            "reason": "No robots.txt found on domain — crawlers allow all paths by default.",
        }

    rp = RobotFileParser()
    rp.parse(latest.robots_txt_content.splitlines())
    allowed = rp.can_fetch(user_agent, target_url)
    parsed_path = urlparse(target_url).path or "/"
    matching_lines = [
        line.strip()
        for line in latest.robots_txt_content.splitlines()
        if any(line.lower().strip().startswith(prefix) for prefix in ("disallow:", "allow:", "user-agent:"))
        and (parsed_path.startswith(line.split(":", 1)[1].strip() or "__none__") or line.lower().strip().startswith("user-agent:"))
    ][:12]

    return {
        "has_crawl": True,
        "robots_found": True,
        "tested_url": target_url,
        "user_agent": user_agent,
        "allowed": allowed,
        "matching_directives": matching_lines,
        "reason": "Allowed by robots.txt rules." if allowed else "Blocked by a matching Disallow directive in robots.txt.",
    }


def compute_crawl_diff(
    db: Session,
    project_id: int,
    base_crawl_id: Optional[int] = None,
    target_crawl_id: Optional[int] = None,
) -> Dict[str, Any]:
    completed = list(
        db.scalars(
            select(CrawlJob)
            .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
            .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
            .limit(15)
        ).all()
    )
    if len(completed) < 2:
        return {
            "has_comparison": False,
            "available_crawls": [
                {"id": c.id, "completed_at": c.completed_at.isoformat() if c.completed_at else None, "overall_score": c.overall_score}
                for c in completed
            ],
            "message": "Run at least 2 completed crawls to compare improvements and regressions.",
        }

    newer = next((c for c in completed if c.id == target_crawl_id), completed[0])
    older = next((c for c in completed if c.id == base_crawl_id and c.id != newer.id), None)
    if not older:
        older = next((c for c in completed if c.id != newer.id), completed[1])

    older_issues = db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == older.id)).all()
    newer_issues = db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == newer.id)).all()

    def _sig(iss: SEOIssue) -> tuple[str, str]:
        return (iss.rule_id, canonical_crawl_key(iss.affected_url or "site-wide"))

    old_map = {_sig(i): i for i in older_issues}
    new_map = {_sig(i): i for i in newer_issues}

    fixed = [
        {"rule_id": i.rule_id, "severity": i.severity, "title": i.title, "affected_url": i.affected_url}
        for k, i in old_map.items()
        if k not in new_map
    ]
    introduced = [
        {"rule_id": i.rule_id, "severity": i.severity, "title": i.title, "affected_url": i.affected_url}
        for k, i in new_map.items()
        if k not in old_map
    ]
    persisting = sum(1 for k in new_map if k in old_map)

    def _delta(a: Optional[float], b: Optional[float]) -> Optional[float]:
        if a is None or b is None:
            return None
        return round(b - a, 1)

    return {
        "has_comparison": True,
        "available_crawls": [
            {"id": c.id, "completed_at": c.completed_at.isoformat() if c.completed_at else None, "overall_score": c.overall_score}
            for c in completed
        ],
        "base_crawl": {"id": older.id, "overall_score": older.overall_score, "pages_crawled": older.pages_crawled},
        "target_crawl": {"id": newer.id, "overall_score": newer.overall_score, "pages_crawled": newer.pages_crawled},
        "score_deltas": {
            "overall": _delta(older.overall_score, newer.overall_score),
            "technical": _delta(older.technical_score, newer.technical_score),
            "content": _delta(older.content_score, newer.content_score),
            "performance": _delta(older.performance_score, newer.performance_score),
            "links": _delta(older.links_score, newer.links_score),
            "indexability": _delta(older.indexability_score, newer.indexability_score),
        },
        "fixed_count": len(fixed),
        "new_count": len(introduced),
        "persisting_count": persisting,
        "fixed_issues": fixed[:30],
        "new_issues": introduced[:30],
    }


def get_project_alerts(db: Session, project_id: int) -> List[Dict[str, Any]]:
    alerts: List[Dict[str, Any]] = []
    diff = compute_crawl_diff(db, project_id)
    if diff.get("has_comparison"):
        d = diff["score_deltas"]["overall"]
        if d is not None and d < 0:
            alerts.append(
                {
                    "id": f"score-drop-{diff['target_crawl']['id']}",
                    "type": "warning",
                    "title": f"Overall Score dropped by {abs(d)} pts",
                    "detail": f"Crawl #{diff['target_crawl']['id']} scored {diff['target_crawl']['overall_score']} vs {diff['base_crawl']['overall_score']} previously.",
                }
            )
        elif d is not None and d > 0:
            alerts.append(
                {
                    "id": f"score-up-{diff['target_crawl']['id']}",
                    "type": "success",
                    "title": f"Overall Score improved by +{d} pts",
                    "detail": f"Fixed {diff['fixed_count']} issue(s) since Crawl #{diff['base_crawl']['id']}.",
                }
            )
        if diff["new_count"] > 0:
            alerts.append(
                {
                    "id": f"new-issues-{diff['target_crawl']['id']}",
                    "type": "info",
                    "title": f"{diff['new_count']} new audit issue(s) detected",
                    "detail": "Inspect them in Site Audit -> Crawl Diff.",
                }
            )

    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if latest:
        crit_4xx = db.scalars(
            select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id, SEOIssue.rule_id.in_(["IDX-003", "IDX-004"]))
        ).all()
        if crit_4xx:
            alerts.append(
                {
                    "id": f"broken-urls-{latest.id}",
                    "type": "error",
                    "title": f"{len(crit_4xx)} broken HTTP 4xx/5xx URL(s) found",
                    "detail": crit_4xx[0].affected_url or "",
                }
            )
    return alerts


def generate_jsonld_template(page: CrawledPage, project: Project) -> Dict[str, Any]:
    is_home = page.path in ("/", "")
    if is_home:
        return {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": project.name,
            "url": project.base_url,
            "description": page.meta_description or f"{project.name} official website",
        }
    return {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": page.title or page.h1_text or page.path,
        "description": page.meta_description or "",
        "url": page.final_url,
        "isPartOf": {
            "@type": "WebSite",
            "name": project.name,
            "url": project.base_url,
        },
    }


def generate_issue_ai_fix(db: Session, project: Project, issue: SEOIssue) -> Dict[str, Any]:
    page = db.get(CrawledPage, issue.page_id) if issue.page_id else None
    page_info = (
        f"Page Title: {page.title} ({page.title_length} chars)\n"
        f"Meta Description: {page.meta_description} ({page.meta_description_length} chars)\n"
        f"H1: {page.h1_text} | Word Count: {page.word_count} | TTFB: {page.ttfb_ms} ms"
        if page
        else "Site-wide check"
    )
    prompt = (
        f"Provide a concrete step-by-step fix for this specific SEO audit finding:\n"
        f"Rule: {issue.rule_id} ({issue.severity.upper()} / {issue.category})\n"
        f"Title: {issue.title}\n"
        f"Affected URL: {issue.affected_url or project.base_url}\n"
        f"Evidence: {issue.evidence or 'N/A'}\n"
        f"{page_info}\n\n"
        f"Include exact copy-paste HTML/config/rewrite examples tailored to this URL."
    )
    return run_ollama_prompt(db, project, prompt)
