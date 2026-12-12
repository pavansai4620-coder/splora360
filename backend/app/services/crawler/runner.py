import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Dict, List, Set
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.ssrf import SSRFError, validate_public_url
from app.models import CrawlJob, CrawledPage, PageLink, Project
from app.services.crawler.fetcher import fetch_page_httpx, fetch_page_playwright, run_scrapy_crawl
from app.services.crawler.parser import (
    canonical_crawl_key,
    is_html_content_type,
    is_non_html_url,
    normalize_url,
    parse_html_page,
)
from app.services.aeo_geo import compute_aeo_geo_eeat_scores, evaluate_ai_bots_robots
from app.services.advanced_seo import notify_webhook_if_configured
from app.services.crawler.robots import fetch_robots_and_sitemap, inspect_ssl
from app.services.keywords import extract_onpage_keywords
from app.services.seo.rules import evaluate_seo_rules
from app.services.seo.scoring import compute_scores


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _is_same_domain(url: str, project_domain: str) -> bool:
    host = (urlparse(url).hostname or "").lower().lstrip("www.")
    base = project_domain.lower().lstrip("www.")
    return host == base or host.endswith(f".{base}")


def execute_crawl_job(job_id: int) -> None:
    """
    Run a full persistent crawl job in the background, storing pages, links,
    47 SEO audit issues, 5-pillar scores, and extracted keywords.
    """
    db: Session = SessionLocal()
    settings = get_settings()
    try:
        job = db.get(CrawlJob, job_id)
        if not job:
            return
        project = db.get(Project, job.project_id)
        if not project:
            job.status = "failed"
            job.error_message = "Parent project no longer exists."
            db.commit()
            return

        job.status = "running"
        job.started_at = _utcnow()
        db.commit()

        max_pages = min(project.max_pages, settings.CRAWLER_MAX_PAGES_LIMIT)
        max_depth = min(project.max_depth, settings.CRAWLER_MAX_DEPTH_LIMIT)

        # 1. Inspect SSL & robots.txt / sitemap.xml
        parsed_base = urlparse(project.base_url)
        if parsed_base.scheme == "https" and parsed_base.hostname:
            ssl_valid, ssl_issuer, ssl_exp = inspect_ssl(parsed_base.hostname, parsed_base.port or 443)
            job.ssl_valid = ssl_valid
            job.ssl_issuer = ssl_issuer[:255] if ssl_issuer else None
            job.ssl_expires_at = ssl_exp[:64] if ssl_exp else None
        else:
            job.ssl_valid = None

        robots_info = fetch_robots_and_sitemap(project.base_url, respect_robots=project.respect_robots)
        job.robots_txt_found = robots_info["robots_found"]
        job.robots_txt_content = robots_info["robots_content"]
        job.sitemap_found = robots_info["sitemap_found"]
        job.sitemap_urls_count = robots_info["sitemap_urls_count"]
        job.sitemap_urls_json = robots_info.get("sitemap_urls", [])[:500]
        job.llms_txt_found = robots_info.get("llms_txt_found", False)
        job.llms_txt_content = robots_info.get("llms_txt_content")
        job.ai_bots_policy_json = evaluate_ai_bots_robots(job.robots_txt_found, job.robots_txt_content)
        crawl_logs: List[dict] = []
        job.crawl_log_json = crawl_logs
        can_fetch = robots_info["can_fetch"]
        db.commit()

        crawled_pages: List[CrawledPage] = []
        raw_links_buffer: List[dict] = []
        tech_stack_all: Set[str] = set()
        status_cache: Dict[str, int] = {}
        persisted_keys: Set[str] = set()

        if job.engine == "scrapy":
            scrapy_items = run_scrapy_crawl(
                start_url=project.base_url,
                allowed_domain=project.domain,
                max_pages=max_pages,
                max_depth=max_depth,
                respect_robots=project.respect_robots,
                crawl_delay_ms=project.crawl_delay_ms,
            )
            job.pages_discovered = len(scrapy_items)
            for raw in scrapy_items:
                db.refresh(job)
                if job.status == "cancelled":
                    return
                status_cache[normalize_url(raw["url"])] = raw["status_code"]
                status_cache[normalize_url(raw["final_url"])] = raw["status_code"]
                if not is_html_content_type(raw.get("content_type")):
                    continue
                final_key = canonical_crawl_key(raw["final_url"])
                if final_key in persisted_keys:
                    continue
                persisted_keys.add(final_key)

                parsed_data = parse_html_page(
                    url=raw["url"],
                    final_url=raw["final_url"],
                    html=raw.get("html", ""),
                    status_code=raw["status_code"],
                    headers=raw.get("headers", {}),
                    project_domain=project.domain,
                )
                page_obj = _persist_crawled_page(
                    db, job, project, raw, parsed_data, depth=raw.get("depth", 0)
                )
                crawled_pages.append(page_obj)
                tech_stack_all.update(parsed_data.get("tech_stack", []))
                crawl_logs.append(
                    {
                        "url": page_obj.final_url,
                        "status": page_obj.status_code,
                        "ms": page_obj.response_time_ms,
                        "words": page_obj.word_count,
                    }
                )
                job.crawl_log_json = crawl_logs[-100:]
                for lnk in parsed_data.get("links", []):
                    raw_links_buffer.append({"source_page": page_obj, **lnk})
                job.pages_crawled = len(crawled_pages)
                db.commit()
        else:
            # BFS Crawl using httpx_bs4 or playwright
            visited_keys: Set[str] = set()
            queue: deque[tuple[str, int]] = deque()
            start_norm = normalize_url(project.base_url)
            start_key = canonical_crawl_key(start_norm)
            queue.append((start_norm, 0))
            seen_keys: Set[str] = {start_key}

            # Seed up to 10 sitemap URLs at depth 1 if discovered
            for sm_url in robots_info.get("sitemap_urls", [])[:10]:
                if _is_same_domain(sm_url, project.domain) and not is_non_html_url(sm_url):
                    sm_norm = normalize_url(sm_url)
                    sm_key = canonical_crawl_key(sm_norm)
                    if sm_key not in seen_keys:
                        seen_keys.add(sm_key)
                        queue.append((sm_norm, 1))

            job.pages_discovered = len(seen_keys)
            db.commit()

            while queue and len(crawled_pages) < max_pages:
                db.refresh(job)
                if job.status == "cancelled":
                    return

                current_url, depth = queue.popleft()
                current_key = canonical_crawl_key(current_url)
                if current_key in visited_keys or depth > max_depth:
                    continue
                if not can_fetch(current_url):
                    continue

                visited_keys.add(current_key)
                try:
                    if job.engine == "playwright" or project.use_playwright:
                        raw = fetch_page_playwright(current_url)
                    else:
                        raw = fetch_page_httpx(current_url)
                except SSRFError:
                    continue
                except Exception as exc:
                    if len(crawled_pages) == 0:
                        raise RuntimeError(f"Failed to fetch start URL '{current_url}': {exc}") from exc
                    continue

                norm_final = normalize_url(raw["final_url"])
                status_cache[current_url] = raw["status_code"]
                status_cache[norm_final] = raw["status_code"]

                # Skip binary/file downloads (e.g. CSV, PDF) from HTML page auditing
                if not is_html_content_type(raw.get("content_type")) and raw["status_code"] < 400:
                    continue

                final_key = canonical_crawl_key(norm_final)
                visited_keys.add(final_key)
                if final_key in persisted_keys:
                    continue
                persisted_keys.add(final_key)

                parsed_data = parse_html_page(
                    url=raw["url"],
                    final_url=raw["final_url"],
                    html=raw.get("html", ""),
                    status_code=raw["status_code"],
                    headers=raw.get("headers", {}),
                    project_domain=project.domain,
                )
                page_obj = _persist_crawled_page(db, job, project, raw, parsed_data, depth=depth)
                crawled_pages.append(page_obj)
                tech_stack_all.update(parsed_data.get("tech_stack", []))
                crawl_logs.append(
                    {
                        "url": page_obj.final_url,
                        "status": page_obj.status_code,
                        "ms": page_obj.response_time_ms,
                        "words": page_obj.word_count,
                    }
                )
                job.crawl_log_json = crawl_logs[-100:]

                for lnk in parsed_data.get("links", []):
                    raw_links_buffer.append({"source_page": page_obj, **lnk})
                    target = lnk["target_url"]
                    target_key = canonical_crawl_key(target)
                    if lnk["is_internal"] and target_key not in seen_keys and depth + 1 <= max_depth:
                        if not is_non_html_url(target):
                            seen_keys.add(target_key)
                            queue.append((target, depth + 1))

                job.pages_discovered = len(seen_keys)
                job.pages_crawled = len(crawled_pages)
                db.commit()

                if project.crawl_delay_ms > 0 and queue and len(crawled_pages) < max_pages:
                    time.sleep(project.crawl_delay_ms / 1000.0)

        if not crawled_pages:
            raise RuntimeError("No pages could be crawled. Check domain reachability or robots.txt restrictions.")

        # 2. Check a sample of un-crawled target links for broken 4xx/5xx status
        unchecked_targets = list(
            {
                item["target_url"]
                for item in raw_links_buffer
                if item["target_url"] not in status_cache
            }
        )[:25]

        if unchecked_targets:
            with httpx.Client(timeout=5.0, follow_redirects=True, headers={"User-Agent": settings.CRAWLER_USER_AGENT}) as client:
                for t_url in unchecked_targets:
                    try:
                        validate_public_url(t_url, resolve_dns=False)
                        r = client.head(t_url)
                        if r.status_code == 405:
                            r = client.get(t_url)
                        status_cache[t_url] = r.status_code
                    except Exception:
                        continue

        persisted_links: List[PageLink] = []
        for item in raw_links_buffer:
            src_page: CrawledPage = item["source_page"]
            pl = PageLink(
                crawl_job_id=job.id,
                source_page_id=src_page.id,
                source_url=src_page.final_url,
                target_url=item["target_url"],
                anchor_text=item["anchor_text"],
                is_internal=item["is_internal"],
                is_nofollow=item["is_nofollow"],
                status_code=status_cache.get(item["target_url"]),
            )
            db.add(pl)
            persisted_links.append(pl)
        db.commit()

        # 3. Evaluate 47 SEO Rules & Compute 5-Pillar Scores
        issues = evaluate_seo_rules(job, crawled_pages, persisted_links, project.base_url)
        for iss in issues:
            db.add(iss)
        db.flush()

        compute_scores(job, crawled_pages, issues)
        aeo_geo = compute_aeo_geo_eeat_scores(job, crawled_pages, project)
        job.aeo_score = aeo_geo["aeo_score"]
        job.geo_score = aeo_geo["geo_score"]
        job.eeat_score = aeo_geo["eeat_score"]
        job.tech_stack_json = sorted(tech_stack_all)
        job.status = "completed"
        job.completed_at = _utcnow()
        db.commit()

        # 4. Extract on-page keywords automatically & fire optional webhooks
        extract_onpage_keywords(db, project.id, job.id)
        notify_webhook_if_configured(project, job)

    except Exception as exc:
        db.rollback()
        job = db.get(CrawlJob, job_id)
        if job and job.status != "cancelled":
            job.status = "failed"
            job.error_message = str(exc)[:1000]
            job.completed_at = _utcnow()
            db.commit()
    finally:
        db.close()


def _persist_crawled_page(
    db: Session,
    job: CrawlJob,
    project: Project,
    raw: dict,
    parsed: dict,
    depth: int,
) -> CrawledPage:
    page = CrawledPage(
        crawl_job_id=job.id,
        project_id=project.id,
        url=raw["url"][:1024],
        final_url=raw["final_url"][:1024],
        path=parsed["path"][:512],
        depth=depth,
        status_code=parsed["status_code"],
        content_type=raw.get("content_type")[:120] if raw.get("content_type") else None,
        redirect_chain_json=raw.get("redirect_chain", []),
        response_time_ms=raw.get("response_time_ms"),
        ttfb_ms=raw.get("ttfb_ms"),
        html_bytes=parsed["html_bytes"],
        script_count=parsed["script_count"],
        stylesheet_count=parsed["stylesheet_count"],
        has_compression=parsed["has_compression"],
        cache_control=parsed["cache_control"][:255] if parsed.get("cache_control") else None,
        security_headers_json=parsed["security_headers_json"],
        title=parsed["title"],
        title_length=parsed["title_length"],
        meta_description=parsed["meta_description"],
        meta_description_length=parsed["meta_description_length"],
        canonical_url=parsed["canonical_url"],
        meta_robots=parsed["meta_robots"],
        x_robots_tag=parsed["x_robots_tag"][:255] if parsed.get("x_robots_tag") else None,
        lang=parsed["lang"],
        has_viewport=parsed["has_viewport"],
        has_charset=parsed["has_charset"],
        has_favicon=parsed["has_favicon"],
        h1_count=parsed["h1_count"],
        h1_text=parsed["h1_text"],
        headings_json=parsed["headings_json"],
        word_count=parsed["word_count"],
        text_to_html_ratio=parsed["text_to_html_ratio"],
        readability_score=parsed["readability_score"],
        images_count=parsed["images_count"],
        images_missing_alt=parsed["images_missing_alt"],
        internal_links_count=parsed["internal_links_count"],
        external_links_count=parsed["external_links_count"],
        nofollow_links_count=parsed["nofollow_links_count"],
        broken_links_count=0,
        has_og_tags=parsed["has_og_tags"],
        has_twitter_tags=parsed["has_twitter_tags"],
        has_schema_jsonld=parsed["has_schema_jsonld"],
        schema_types_json=parsed["schema_types_json"],
        hreflang_json=parsed["hreflang_json"],
        aeo_geo_signals_json=parsed.get("aeo_geo_signals"),
        body_text_sample=parsed["body_text_sample"],
    )
    db.add(page)
    db.flush()
    return page


def launch_crawl_job_async(job_id: int) -> None:
    """Spawn a daemon worker thread so crawl jobs run persistently in background."""
    thread = threading.Thread(target=execute_crawl_job, args=(job_id,), daemon=True)
    thread.start()
