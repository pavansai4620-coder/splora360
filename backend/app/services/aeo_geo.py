import re
from typing import Any, Dict, List, Optional
from urllib.robotparser import RobotFileParser

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import CrawlJob, CrawledPage, Project
from app.services.ai_assistant import run_ollama_prompt

AI_BOTS = [
    ("GPTBot", "OpenAI Training Crawler"),
    ("OAI-SearchBot", "OpenAI ChatGPT Search"),
    ("PerplexityBot", "Perplexity AI Answer Engine"),
    ("ClaudeBot", "Anthropic Claude Crawler"),
    ("Google-Extended", "Google Gemini / AI Training"),
    ("CCBot", "Common Crawl Open Corpus"),
]

QUESTION_PREFIX_RE = re.compile(
    r"^(what|how|why|when|where|which|who|can|does|do|is|are|should|will)\b|\?$",
    re.IGNORECASE,
)


def evaluate_ai_bots_robots(robots_found: Optional[bool], robots_content: Optional[str]) -> Dict[str, Any]:
    """Evaluate robots.txt directives for major AI & generative search crawlers."""
    result: Dict[str, Any] = {}
    if not robots_found or not robots_content:
        for bot, desc_txt in AI_BOTS:
            result[bot] = {"status": "default_allowed", "allowed": True, "description": desc_txt}
        return result

    lower_txt = robots_content.lower()
    for bot, desc_txt in AI_BOTS:
        rp = RobotFileParser()
        rp.parse(robots_content.splitlines())
        allowed = rp.can_fetch(bot, "/")
        explicitly_named = f"user-agent: {bot.lower()}" in lower_txt
        status_label = (
            "blocked" if not allowed else ("explicitly_allowed" if explicitly_named else "default_allowed")
        )
        result[bot] = {"status": status_label, "allowed": allowed, "description": desc_txt}
    return result


def _extract_fallback_signals(page: CrawledPage) -> Dict[str, Any]:
    """Fallback AEO/GEO/E-E-A-T derivation for crawls completed before migration."""
    if page.aeo_geo_signals_json:
        return page.aeo_geo_signals_json

    headings = page.headings_json or {}
    q_headings = sum(
        1
        for lvl in ("h2", "h3")
        for txt in headings.get(lvl, [])
        if QUESTION_PREFIX_RE.search(txt.strip())
    )
    body = page.body_text_sample or ""
    stats_cnt = len(re.findall(r"\b\d+(?:\.\d+)?%|\b20[12]\d\b", body))
    return {
        "question_headings": q_headings,
        "list_count": 0,
        "table_count": 0,
        "concise_answers": 1 if (page.word_count >= 120 and (page.readability_score or 0) >= 45) else 0,
        "stats_mentions": stats_cnt,
        "has_author_or_date": False,
        "has_sameas": False,
        "heading_skips": 0,
        "generic_anchors": 0,
        "icon_links_missing_label": 0,
        "legacy_images": 0,
        "modern_images": 0,
        "schema_raw_items": [],
    }


def compute_aeo_geo_eeat_scores(
    job: CrawlJob,
    pages: List[CrawledPage],
    project: Project,
) -> Dict[str, Any]:
    """
    Compute deterministic 0-100 AEO, GEO, and E-E-A-T scores from real measured
    crawled DOM, schema, robots.txt, and /llms.txt signals.
    """
    ok_pages = [p for p in pages if p.status_code < 400]
    n = max(1, len(ok_pages))

    ai_bots = job.ai_bots_policy_json or evaluate_ai_bots_robots(job.robots_txt_found, job.robots_txt_content)
    bots_allowed_count = sum(1 for v in ai_bots.values() if v.get("allowed"))
    bots_ratio = bots_allowed_count / max(1, len(AI_BOTS))

    q_pages = 0
    list_or_table_pages = 0
    concise_pages = 0
    faq_howto_pages = 0
    single_h1_pages = 0
    voice_readable_pages = 0

    entity_schema_pages = 0
    stats_pages = 0
    deep_pages = 0
    outbound_cite_pages = 0
    freshness_pages = 0
    sameas_found = False
    author_or_date_pages = 0

    page_readiness: List[Dict[str, Any]] = []

    for p in ok_pages:
        sig = _extract_fallback_signals(p)
        schemas_lower = {s.lower() for s in (p.schema_types_json or [])}

        has_q = sig.get("question_headings", 0) > 0
        has_struct = (sig.get("list_count", 0) + sig.get("table_count", 0)) > 0
        has_concise = sig.get("concise_answers", 0) > 0
        has_faq = bool(schemas_lower & {"faqpage", "howto", "qapage"})
        has_single_h1 = p.h1_count == 1
        has_voice_read = (p.readability_score or 0) >= 45.0

        if has_q:
            q_pages += 1
        if has_struct:
            list_or_table_pages += 1
        if has_concise:
            concise_pages += 1
        if has_faq:
            faq_howto_pages += 1
        if has_single_h1:
            single_h1_pages += 1
        if has_voice_read:
            voice_readable_pages += 1

        has_entity = bool(schemas_lower & {"organization", "person", "article", "blogposting", "newsarticle", "product", "webpage", "localbusiness"})
        has_stats = sig.get("stats_mentions", 0) >= 2
        is_deep = p.word_count >= 750
        has_outbound = p.external_links_count > 0
        has_fresh = bool(sig.get("has_author_or_date")) or p.has_og_tags
        if sig.get("has_sameas"):
            sameas_found = True
        if sig.get("has_author_or_date"):
            author_or_date_pages += 1

        if has_entity:
            entity_schema_pages += 1
        if has_stats:
            stats_pages += 1
        if is_deep:
            deep_pages += 1
        if has_outbound:
            outbound_cite_pages += 1
        if has_fresh:
            freshness_pages += 1

        p_aeo = round(
            (25 if has_q else 0)
            + (20 if has_concise else 0)
            + (20 if has_faq else 0)
            + (15 if has_struct else 0)
            + (10 if has_single_h1 else 0)
            + (10 if has_voice_read else 0),
            1,
        )
        p_geo = round(
            (20 if job.llms_txt_found else 0)
            + (20 * bots_ratio)
            + (20 if has_entity else 0)
            + (15 if has_stats else 0)
            + (15 if is_deep else (7 if p.word_count >= 350 else 0))
            + (10 if has_outbound else 0),
            1,
        )
        page_readiness.append(
            {
                "page_id": p.id,
                "url": p.final_url,
                "path": p.path,
                "title": p.title,
                "seo_score": p.page_score,
                "aeo_score": p_aeo,
                "geo_score": p_geo,
                "question_headings": sig.get("question_headings", 0),
                "has_faq_schema": has_faq,
                "stats_mentions": sig.get("stats_mentions", 0),
                "word_count": p.word_count,
            }
        )

    # Site-level AEO Score (0-100)
    aeo_score = round(
        min(
            100.0,
            (q_pages / n) * 25.0
            + (concise_pages / n) * 20.0
            + (min(1.0, (faq_howto_pages / n) * 2.0)) * 20.0
            + (list_or_table_pages / n) * 15.0
            + (single_h1_pages / n) * 10.0
            + (voice_readable_pages / n) * 10.0,
        ),
        1,
    )

    # Site-level GEO Score (0-100)
    geo_score = round(
        min(
            100.0,
            (18.0 if job.llms_txt_found else 0.0)
            + bots_ratio * 22.0
            + (entity_schema_pages / n) * 20.0
            + (stats_pages / n) * 15.0
            + (deep_pages / n) * 15.0
            + (outbound_cite_pages / n) * 10.0,
        ),
        1,
    )

    # Site-level E-E-A-T Score (0-100)
    paths_lower = {p.path.rstrip("/").lower() or "/" for p in ok_pages}
    has_about = any("about" in p for p in paths_lower)
    has_contact = any("contact" in p for p in paths_lower)
    has_privacy = any("privacy" in p or "terms" in p for p in paths_lower)
    has_https = project.base_url.startswith("https://") and (job.ssl_valid is not False)
    eeat_score = round(
        min(
            100.0,
            (15.0 if has_about else 0.0)
            + (15.0 if has_contact else 0.0)
            + (15.0 if has_privacy else 0.0)
            + (15.0 if has_https else 0.0)
            + (15.0 if sameas_found or entity_schema_pages > 0 else 0.0)
            + (author_or_date_pages / n) * 15.0
            + (outbound_cite_pages / n) * 10.0,
        ),
        1,
    )

    seo_score = job.overall_score or 0.0
    combined = round((seo_score * 0.4) + (aeo_score * 0.3) + (geo_score * 0.3), 1)

    # Ready-to-upload /llms.txt template from top pages
    top_links = sorted(ok_pages, key=lambda x: x.page_score or 0, reverse=True)[:12]
    llms_lines = [
        f"# {project.name}",
        f"> Official website: {project.base_url}",
        "",
        "## Key Pages",
    ]
    for tp in top_links:
        desc = (tp.meta_description or tp.h1_text or tp.path).replace("\n", " ")[:120]
        llms_lines.append(f"- [{tp.title or tp.path}]({tp.final_url}): {desc}")

    aeo_checks = [
        {"label": "Question-Based H2/H3 Headings", "passed": q_pages > 0, "detail": f"{q_pages}/{len(ok_pages)} pages include question headings"},
        {"label": "FAQPage / HowTo / QAPage Schema", "passed": faq_howto_pages > 0, "detail": f"{faq_howto_pages}/{len(ok_pages)} pages include answer schema"},
        {"label": "Structured Lists & Tables", "passed": list_or_table_pages > 0, "detail": f"{list_or_table_pages}/{len(ok_pages)} pages format answers with lists/tables"},
        {"label": "Single Clear H1 Topic", "passed": single_h1_pages / n >= 0.8, "detail": f"{single_h1_pages}/{len(ok_pages)} pages have exactly 1 H1"},
        {"label": "Voice-Friendly Readability", "passed": voice_readable_pages / n >= 0.5, "detail": f"{voice_readable_pages}/{len(ok_pages)} pages score >= 45 Flesch Reading Ease"},
    ]

    geo_checks = [
        {"label": "llms.txt AI Discovery File", "passed": bool(job.llms_txt_found), "detail": "Found at /llms.txt" if job.llms_txt_found else "Missing /llms.txt — copy generated template below"},
        {"label": "AI Search Bots Allowed (robots.txt)", "passed": bots_allowed_count >= 5, "detail": f"{bots_allowed_count}/{len(AI_BOTS)} major AI crawlers allowed"},
        {"label": "Entity JSON-LD (Organization/Article/Product)", "passed": entity_schema_pages > 0, "detail": f"{entity_schema_pages}/{len(ok_pages)} pages expose entity schema"},
        {"label": "Citation-Ready Stats & Data", "passed": stats_pages > 0, "detail": f"{stats_pages}/{len(ok_pages)} pages cite verifiable numeric/date data"},
        {"label": "Author / Freshness Signals", "passed": author_or_date_pages > 0 or freshness_pages > 0, "detail": f"{author_or_date_pages}/{len(ok_pages)} pages declare author or publish date"},
    ]

    eeat_checks = [
        {"label": "About / Brand Story Page", "passed": has_about, "detail": "Discovered /about page" if has_about else "Add an About page detailing team & expertise"},
        {"label": "Contact / Business Verification Page", "passed": has_contact, "detail": "Discovered /contact page" if has_contact else "Add a Contact page with address/support channels"},
        {"label": "Privacy Policy & Terms", "passed": has_privacy, "detail": "Found legal trust pages" if has_privacy else "Publish Privacy Policy & Terms pages"},
        {"label": "HTTPS + Verified TLS Certificate", "passed": has_https, "detail": "Valid HTTPS certificate" if has_https else "Enforce valid HTTPS"},
        {"label": "Organization / Author Entity Schema", "passed": sameas_found or entity_schema_pages > 0, "detail": "Entity markup present" if (sameas_found or entity_schema_pages > 0) else "Add Organization JSON-LD with sameAs social URLs"},
    ]

    return {
        "has_crawl": True,
        "crawl_id": job.id,
        "seo_score": seo_score,
        "aeo_score": aeo_score,
        "geo_score": geo_score,
        "eeat_score": eeat_score,
        "combined_score": combined,
        "ai_crawlers": ai_bots,
        "llms_txt": {
            "found": job.llms_txt_found,
            "content_preview": (job.llms_txt_content or "")[:2000] if job.llms_txt_found else None,
            "recommended_template": "\n".join(llms_lines),
        },
        "aeo_checks": aeo_checks,
        "geo_checks": geo_checks,
        "eeat_checks": eeat_checks,
        "page_readiness": sorted(page_readiness, key=lambda x: (x["aeo_score"] + x["geo_score"]))[:50],
    }


def get_project_aeo_geo(db: Session, project: Project) -> Dict[str, Any]:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if not latest:
        return {"has_crawl": False}
    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
    return compute_aeo_geo_eeat_scores(latest, pages, project)


def optimize_page_aeo_geo_ai(db: Session, project: Project, page: CrawledPage) -> Dict[str, Any]:
    prompt = (
        f"Optimize this specific webpage for Answer Engine Optimization (AEO: Featured Snippets & Voice) "
        f"and Generative Engine Optimization (GEO: ChatGPT, Perplexity, AI Overviews):\n"
        f"URL: {page.final_url}\n"
        f"Title: {page.title}\n"
        f"H1: {page.h1_text}\n"
        f"Meta Description: {page.meta_description}\n"
        f"Word Count: {page.word_count}\n\n"
        f"Provide:\n"
        f"1. A concise 45-word direct-answer summary paragraph ideal for AI citation.\n"
        f"2. 3 question-based H2 headings + brief answers.\n"
        f"3. Complete valid `FAQPage` JSON-LD script ready to paste in `<head>`."
    )
    return run_ollama_prompt(db, project, prompt)
