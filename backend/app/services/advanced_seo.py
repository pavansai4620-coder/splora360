import csv
import io
import re
import secrets
from collections import Counter
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ssrf import SSRFError, validate_public_url
from app.models import (
    CompetitorAnalysis,
    CrawlJob,
    CrawledPage,
    GSCMetric,
    Keyword,
    PageLink,
    PageSpeedSnapshot,
    Project,
    SEOIssue,
    ShareLink,
)
from app.services.aeo_geo import compute_aeo_geo_eeat_scores
from app.services.ai_assistant import run_ollama_prompt
from app.services.backlinks import build_internal_link_graph
from app.services.crawler.fetcher import fetch_page_httpx, fetch_page_playwright
from app.services.crawler.parser import parse_html_page


# ---------- 1. Google PageSpeed Insights / Core Web Vitals ----------
def fetch_pagespeed_insights(
    db: Session,
    project: Project,
    target_url: Optional[str] = None,
    strategy: str = "mobile",
) -> PageSpeedSnapshot:
    url = target_url or project.base_url
    validate_public_url(url)

    params: Dict[str, Any] = {
        "url": url,
        "strategy": strategy,
        "category": ["performance", "accessibility", "best-practices", "seo"],
    }
    api_url = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

    with httpx.Client(timeout=45.0) as client:
        resp = client.get(api_url, params=params)
        if resp.status_code != 200:
            raise RuntimeError(f"PageSpeed Insights API returned HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()

    lh = data.get("lighthouseResult", {})
    cats = lh.get("categories", {})
    audits = lh.get("audits", {})

    def _cat(name: str) -> Optional[float]:
        score = cats.get(name, {}).get("score")
        return round(float(score) * 100.0, 1) if score is not None else None

    def _audit_ms(name: str) -> Optional[float]:
        val = audits.get(name, {}).get("numericValue")
        return round(float(val), 1) if val is not None else None

    cls_val = audits.get("cumulative-layout-shift", {}).get("numericValue")
    inp_val = audits.get("interaction-to-next-paint", {}).get("numericValue") or _audit_ms("max-potential-fid")

    snap = PageSpeedSnapshot(
        project_id=project.id,
        url=url[:1024],
        strategy=strategy,
        lcp_ms=_audit_ms("largest-contentful-paint"),
        cls=round(float(cls_val), 3) if cls_val is not None else None,
        inp_ms=round(float(inp_val), 1) if inp_val is not None else None,
        fcp_ms=_audit_ms("first-contentful-paint"),
        speed_index_ms=_audit_ms("speed-index"),
        perf_score=_cat("performance"),
        accessibility_score=_cat("accessibility"),
        best_practices_score=_cat("best-practices"),
        seo_score=_cat("seo"),
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap


# ---------- 2. JS Rendering Diff (Raw HTTPX vs Playwright DOM) ----------
def run_js_render_diff(project: Project, target_url: Optional[str] = None) -> Dict[str, Any]:
    url = target_url or project.base_url
    validate_public_url(url)

    raw_resp = fetch_page_httpx(url)
    raw_parsed = parse_html_page(
        url=raw_resp["url"],
        final_url=raw_resp["final_url"],
        html=raw_resp.get("html", ""),
        status_code=raw_resp["status_code"],
        headers=raw_resp.get("headers", {}),
        project_domain=project.domain,
    )

    try:
        js_resp = fetch_page_playwright(url)
        js_parsed = parse_html_page(
            url=js_resp["url"],
            final_url=js_resp["final_url"],
            html=js_resp.get("html", ""),
            status_code=js_resp["status_code"],
            headers=js_resp.get("headers", {}),
            project_domain=project.domain,
        )
    except Exception as exc:
        return {
            "url": url,
            "playwright_available": False,
            "error": str(exc),
            "raw": {
                "title": raw_parsed["title"],
                "h1": raw_parsed["h1_text"],
                "word_count": raw_parsed["word_count"],
                "internal_links": raw_parsed["internal_links_count"],
                "schema_types": raw_parsed["schema_types_json"],
            },
        }

    return {
        "url": url,
        "playwright_available": True,
        "raw": {
            "title": raw_parsed["title"],
            "h1": raw_parsed["h1_text"],
            "word_count": raw_parsed["word_count"],
            "internal_links": raw_parsed["internal_links_count"],
            "schema_types": raw_parsed["schema_types_json"],
        },
        "rendered": {
            "title": js_parsed["title"],
            "h1": js_parsed["h1_text"],
            "word_count": js_parsed["word_count"],
            "internal_links": js_parsed["internal_links_count"],
            "schema_types": js_parsed["schema_types_json"],
        },
        "diffs": {
            "title_changed": raw_parsed["title"] != js_parsed["title"],
            "h1_changed": raw_parsed["h1_text"] != js_parsed["h1_text"],
            "word_count_delta": js_parsed["word_count"] - raw_parsed["word_count"],
            "links_delta": js_parsed["internal_links_count"] - raw_parsed["internal_links_count"],
            "js_only_schemas": sorted(
                set(js_parsed["schema_types_json"]) - set(raw_parsed["schema_types_json"])
            ),
        },
    }


# ---------- 3. Internal Link Equity Simulator ("Where to Add Links") ----------
def compute_internal_link_opportunities(db: Session, project_id: int) -> Dict[str, Any]:
    graph = build_internal_link_graph(db, project_id)
    if not graph.get("has_crawl"):
        return {"has_crawl": False, "opportunities": []}

    nodes = graph["nodes"]
    edges = {(e["source"], e["target"]) for e in graph["edges"]}
    high_equity = [n for n in nodes if n["internal_equity"] >= 35.0][:10]
    low_inbound = sorted([n for n in nodes if n["inbound_count"] <= 2 and n["path"] != "/"], key=lambda x: x["inbound_count"])[:15]

    opportunities: List[Dict[str, Any]] = []
    for src in high_equity:
        for tgt in low_inbound:
            if src["id"] == tgt["id"] or (src["id"], tgt["id"]) in edges:
                continue
            suggested_anchor = (tgt["title"] or tgt["path"]).split("|")[0].split("-")[0].strip()[:60]
            opportunities.append(
                {
                    "source_path": src["path"],
                    "source_equity": src["internal_equity"],
                    "target_path": tgt["path"],
                    "target_inbound": tgt["inbound_count"],
                    "suggested_anchor": suggested_anchor,
                    "impact": "High" if src["internal_equity"] >= 65 and tgt["inbound_count"] == 0 else "Medium",
                }
            )
            if len(opportunities) >= 25:
                break
        if len(opportunities) >= 25:
            break

    return {"has_crawl": True, "opportunities": opportunities}


# ---------- 4. Multi-Competitor Topic & Schema Gap Matrix ----------
def compute_competitor_gap_matrix(db: Session, project_id: int) -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    competitors = db.scalars(
        select(CompetitorAnalysis).where(
            CompetitorAnalysis.project_id == project_id, CompetitorAnalysis.status == "completed"
        )
    ).all()

    if not latest or not competitors:
        return {"ready": False, "missing_schemas": [], "competitor_details": []}

    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
    our_schemas = {s for p in pages for s in (p.schema_types_json or [])}
    our_tech = set(latest.tech_stack_json or [])

    comp_schemas: set[str] = set()
    comp_details = []
    for c in competitors:
        s = c.summary_json or {}
        c_schemas = set(s.get("schema_types", []))
        comp_schemas.update(c_schemas)
        comp_details.append(
            {
                "domain": c.competitor_domain,
                "overall_score": c.overall_score,
                "schema_types": sorted(c_schemas),
                "tech_stack": s.get("tech_stack", []),
                "missing_from_ours": sorted(c_schemas - our_schemas),
            }
        )

    return {
        "ready": True,
        "our_schemas": sorted(our_schemas),
        "our_tech": sorted(our_tech),
        "missing_schemas": sorted(comp_schemas - our_schemas),
        "competitor_details": comp_details,
    }


# ---------- 5. Topic Cluster & AI Content Brief Architect ----------
def generate_content_brief(db: Session, project: Project, target_topic: str) -> Dict[str, Any]:
    keywords = db.scalars(
        select(Keyword).where(Keyword.project_id == project.id).order_by(Keyword.tf_idf_score.desc()).limit(15)
    ).all()
    related_kws = [k.keyword for k in keywords if any(w in k.keyword for w in target_topic.lower().split())][:6]
    if not related_kws:
        related_kws = [k.keyword for k in keywords[:5]]

    prompt = (
        f"Create a complete SEO + AEO + GEO Content Brief for the target topic: '{target_topic}'.\n"
        f"Website: {project.name} ({project.base_url})\n"
        f"Related measured site keywords: {', '.join(related_kws) or target_topic}\n\n"
        f"Include:\n"
        f"1. Recommended SEO Title (<= 60 chars) and Meta Description (<= 155 chars)\n"
        f"2. H1 and structured H2/H3 outline with question-based AEO subheadings\n"
        f"3. 3 FAQ questions to include as `FAQPage` schema\n"
        f"4. Key entities & internal link suggestions."
    )
    return run_ollama_prompt(db, project, prompt)


# ---------- 6. AI Share-of-Voice Probe ----------
def run_ai_share_of_voice(db: Session, project: Project, queries: List[str]) -> Dict[str, Any]:
    results = []
    brand_tokens = [t for t in re.split(r"[\s.\-]+", f"{project.name} {project.domain}".lower()) if len(t) >= 3]
    cited_count = 0

    for q in queries[:6]:
        res = run_ollama_prompt(
            db,
            project,
            f"Answer this user search query concisely with top recommendations/sources (do not invent URLs): {q}",
        )
        text = (res.get("response") or "").lower()
        cited = project.domain.lower() in text or project.name.lower() in text or (
            len(brand_tokens) >= 2 and all(bt in text for bt in brand_tokens[:2])
        )
        if cited:
            cited_count += 1
        results.append(
            {
                "query": q,
                "cited": cited,
                "provider": res.get("provider"),
                "model": res.get("model"),
                "excerpt": (res.get("response") or res.get("error") or "")[:360],
            }
        )

    return {
        "brand": project.name,
        "domain": project.domain,
        "queries_tested": len(results),
        "cited_count": cited_count,
        "share_of_voice_pct": round((cited_count / max(1, len(results))) * 100.0, 1),
        "results": results,
    }


# ---------- 7. GSC "Striking Distance" Click Opportunity Finder ----------
def compute_gsc_striking_distance(db: Session, project_id: int) -> Dict[str, Any]:
    rows = db.scalars(select(GSCMetric).where(GSCMetric.project_id == project_id)).all()
    if not rows:
        return {"has_data": False, "opportunities": []}

    opportunities = []
    for r in rows:
        if 4.0 <= r.position <= 20.0 and r.impressions >= 20:
            # Conservative benchmark CTR target based on moving to top-3 (~5%)
            target_ctr = max(r.ctr + 1.5, 4.5 if r.position <= 10 else 2.5)
            potential_clicks = int(round(r.impressions * (target_ctr / 100.0))) - r.clicks
            if potential_clicks > 0:
                opportunities.append(
                    {
                        "query": r.query or r.page or "—",
                        "page": r.page,
                        "clicks": r.clicks,
                        "impressions": r.impressions,
                        "ctr": r.ctr,
                        "position": r.position,
                        "estimated_gain_clicks": potential_clicks,
                    }
                )
    opportunities.sort(key=lambda x: x["estimated_gain_clicks"], reverse=True)
    return {"has_data": True, "opportunities": opportunities[:30]}


# ---------- 8. Bot & Crawl Budget Log Analyzer ----------
BOT_PATTERNS = [
    ("Googlebot", re.compile(r"googlebot", re.I)),
    ("GPTBot", re.compile(r"gptbot", re.I)),
    ("OAI-SearchBot", re.compile(r"oai-searchbot", re.I)),
    ("PerplexityBot", re.compile(r"perplexitybot", re.I)),
    ("ClaudeBot", re.compile(r"claudebot|anthropic-ai", re.I)),
    ("Bingbot", re.compile(r"bingbot", re.I)),
]
LOG_LINE_RE = re.compile(r'"(?:GET|POST|HEAD)\s+([^\s?"]+)[^"]*"\s+(\d{3})')


def analyze_bot_logs(raw_bytes: bytes) -> Dict[str, Any]:
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip()][:25000]
    if not lines:
        raise ValueError("Log file is empty.")

    bot_counts: Counter = Counter()
    waste_4xx_5xx: Counter = Counter()
    top_urls: Counter = Counter()
    total_bot_hits = 0

    for ln in lines:
        matched_bot = None
        for bot_name, pat in BOT_PATTERNS:
            if pat.search(ln):
                matched_bot = bot_name
                break
        if not matched_bot:
            continue
        total_bot_hits += 1
        bot_counts[matched_bot] += 1
        m = LOG_LINE_RE.search(ln)
        if m:
            path, status = m.group(1), int(m.group(2))
            top_urls[path] += 1
            if status >= 400:
                waste_4xx_5xx[path] += 1

    # Fallback CSV parsing if Nginx regex didn't match
    if total_bot_hits == 0 and "," in lines[0]:
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            ua = row.get("user_agent") or row.get("ua") or row.get("bot") or ""
            path = row.get("path") or row.get("url") or "/"
            status = int(row.get("status") or row.get("status_code") or 200)
            for bot_name, pat in BOT_PATTERNS:
                if pat.search(ua):
                    total_bot_hits += 1
                    bot_counts[bot_name] += 1
                    top_urls[path] += 1
                    if status >= 400:
                        waste_4xx_5xx[path] += 1
                    break

    return {
        "lines_scanned": len(lines),
        "total_bot_hits": total_bot_hits,
        "bots": [{"bot": b, "hits": c} for b, c in bot_counts.most_common()],
        "top_crawled_paths": [{"path": p, "hits": c} for p, c in top_urls.most_common(15)],
        "crawl_waste_4xx_5xx": [{"path": p, "hits": c} for p, c in waste_4xx_5xx.most_common(15)],
    }


# ---------- 9. Deep Diagnostics (Redirects, Broken Links, hreflang, Accessibility, Schema Validator, Local SEO) ----------
ISO_LANG_RE = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$|^x-default$")


def compute_deep_diagnostics(db: Session, project_id: int) -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if not latest:
        return {"has_crawl": False}

    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
    links = db.scalars(select(PageLink).where(PageLink.crawl_job_id == latest.id)).all()

    redirects = [
        {"url": p.url, "final_url": p.final_url, "hops": p.redirect_chain_json}
        for p in pages
        if p.redirect_chain_json
    ]

    broken_links = [
        {"source_url": l.source_url, "target_url": l.target_url, "status_code": l.status_code, "is_internal": l.is_internal}
        for l in links
        if l.status_code is not None and l.status_code >= 400
    ]

    # hreflang checks
    hreflang_issues = []
    for p in pages:
        for item in (p.hreflang_json or []):
            code = item.get("hreflang", "")
            if code and not ISO_LANG_RE.match(code):
                hreflang_issues.append({"url": p.final_url, "hreflang": code, "issue": "Non-standard language/region code"})

    # Accessibility & Modern Image Formats & Schema Validation
    accessibility_summary = {"heading_skips": 0, "generic_anchors": 0, "icon_links_missing_label": 0, "legacy_images": 0, "modern_images": 0}
    schema_validations = []
    local_seo = {"has_local_business_schema": False, "phone_detected": False}

    for p in pages:
        sig = p.aeo_geo_signals_json or {}
        accessibility_summary["heading_skips"] += sig.get("heading_skips", 0)
        accessibility_summary["generic_anchors"] += sig.get("generic_anchors", 0)
        accessibility_summary["icon_links_missing_label"] += sig.get("icon_links_missing_label", 0)
        accessibility_summary["legacy_images"] += sig.get("legacy_images", 0)
        accessibility_summary["modern_images"] += sig.get("modern_images", 0)

        for raw_sc in sig.get("schema_raw_items", []):
            stype = str(raw_sc.get("@type", "Unknown"))
            if "localbusiness" in stype.lower():
                local_seo["has_local_business_schema"] = True
            missing_props = []
            if stype.lower() == "organization" and not raw_sc.get("url"):
                missing_props.append("url")
            if stype.lower() in ("article", "blogposting") and not raw_sc.get("author"):
                missing_props.append("author")
            if stype.lower() in ("article", "blogposting") and not raw_sc.get("datePublished"):
                missing_props.append("datePublished")
            if missing_props:
                schema_validations.append({"url": p.path, "type": stype, "missing": missing_props})

        if p.body_text_sample and re.search(r"\+?\d[\d\s\-()]{8,}\d", p.body_text_sample):
            local_seo["phone_detected"] = True

    return {
        "has_crawl": True,
        "redirects": redirects[:40],
        "broken_links": broken_links[:50],
        "hreflang_issues": hreflang_issues[:30],
        "accessibility_media": accessibility_summary,
        "schema_validations": schema_validations[:30],
        "local_seo": local_seo,
    }


# ---------- 10. Share Links & CI/CD Webhook Gate ----------
def create_or_get_share_link(db: Session, project: Project) -> ShareLink:
    existing = db.scalar(
        select(ShareLink).where(ShareLink.project_id == project.id, ShareLink.is_active.is_(True))
    )
    if existing:
        return existing
    link = ShareLink(project_id=project.id, token=secrets.token_urlsafe(18), is_active=True)
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def get_public_share_payload(db: Session, token: str) -> Optional[Dict[str, Any]]:
    link = db.scalar(select(ShareLink).where(ShareLink.token == token, ShareLink.is_active.is_(True)))
    if not link:
        return None
    project = db.get(Project, link.project_id)
    if not project:
        return None
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all() if latest else []
    issues = db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id).limit(20)).all() if latest else []
    aeo_geo = compute_aeo_geo_eeat_scores(latest, pages, project) if latest else None

    return {
        "project": {
            "name": project.brand_name or project.name,
            "domain": project.domain,
            "base_url": project.base_url,
            "brand_color": project.brand_color or "#5146D8",
        },
        "crawl": {
            "id": latest.id,
            "completed_at": latest.completed_at,
            "pages_crawled": latest.pages_crawled,
            "overall_score": latest.overall_score,
            "technical_score": latest.technical_score,
            "content_score": latest.content_score,
            "performance_score": latest.performance_score,
            "links_score": latest.links_score,
            "indexability_score": latest.indexability_score,
            "aeo_score": aeo_geo["aeo_score"] if aeo_geo else None,
            "geo_score": aeo_geo["geo_score"] if aeo_geo else None,
            "eeat_score": aeo_geo["eeat_score"] if aeo_geo else None,
        }
        if latest
        else None,
        "top_issues": [
            {"rule_id": i.rule_id, "severity": i.severity, "title": i.title, "affected_url": i.affected_url}
            for i in issues
        ],
    }


def notify_webhook_if_configured(project: Project, job: CrawlJob) -> None:
    if not project.webhook_url:
        return
    try:
        validate_public_url(project.webhook_url)
        passed = (job.overall_score or 0) >= project.min_score_threshold
        status_emoji = "PASS" if passed else "ALERT"
        msg = (
            f"[Splora360 {status_emoji}] **{project.domain}** crawl #{job.id} completed: "
            f"SEO={job.overall_score}/100 | AEO={job.aeo_score}/100 | GEO={job.geo_score}/100 "
            f"(Threshold: {project.min_score_threshold})"
        )
        with httpx.Client(timeout=5.0) as client:
            client.post(project.webhook_url, json={"content": msg, "text": msg})
    except (SSRFError, Exception):
        pass
