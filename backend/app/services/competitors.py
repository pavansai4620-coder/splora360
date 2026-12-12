from collections import deque
from typing import List, Set
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.ssrf import SSRFError, validate_public_url
from app.models import CompetitorAnalysis, CrawlJob, CrawledPage, PageLink
from app.services.crawler.fetcher import fetch_page_httpx
from app.services.crawler.parser import (
    canonical_crawl_key,
    is_html_content_type,
    is_non_html_url,
    normalize_url,
    parse_html_page,
)
from app.services.crawler.robots import fetch_robots_and_sitemap, inspect_ssl
from app.services.seo.rules import evaluate_seo_rules
from app.services.seo.scoring import compute_scores


def analyze_competitor(
    db: Session,
    project_id: int,
    competitor_url: str,
    max_pages: int = 8,
) -> CompetitorAnalysis:
    """
    Crawl and score a competitor website using the exact same deterministic
    crawler and 47-rule scoring engine for fair side-by-side benchmarking.
    """
    normalized_url, domain = validate_public_url(competitor_url, resolve_dns=True)

    record = CompetitorAnalysis(
        project_id=project_id,
        competitor_domain=domain,
        competitor_url=normalized_url,
        status="running",
        pages_analyzed=0,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    try:
        robots_info = fetch_robots_and_sitemap(normalized_url, respect_robots=True)
        parsed_base = urlparse(normalized_url)
        ssl_valid = None
        if parsed_base.scheme == "https" and parsed_base.hostname:
            ssl_valid, _, _ = inspect_ssl(parsed_base.hostname, parsed_base.port or 443)

        visited_keys: Set[str] = set()
        persisted_keys: Set[str] = set()
        start_norm = normalize_url(normalized_url)
        queue = deque([(start_norm, 0)])
        seen_keys: Set[str] = {canonical_crawl_key(start_norm)}

        # Ephemeral in-memory CrawlJob / CrawledPage objects to reuse exact rules & scoring
        temp_job = CrawlJob(
            id=0,
            project_id=project_id,
            robots_txt_found=robots_info["robots_found"],
            sitemap_found=robots_info["sitemap_found"],
            ssl_valid=ssl_valid,
        )
        temp_pages: List[CrawledPage] = []
        temp_links: List[PageLink] = []
        tech_stack: Set[str] = set()
        schema_types: Set[str] = set()

        while queue and len(temp_pages) < max_pages:
            cur_url, depth = queue.popleft()
            cur_key = canonical_crawl_key(cur_url)
            if cur_key in visited_keys or depth > 2:
                continue
            if not robots_info["can_fetch"](current_url := cur_url):
                continue
            visited_keys.add(cur_key)
            try:
                raw = fetch_page_httpx(current_url)
            except (SSRFError, Exception):
                continue

            if not is_html_content_type(raw.get("content_type")) and raw["status_code"] < 400:
                continue
            final_key = canonical_crawl_key(raw["final_url"])
            visited_keys.add(final_key)
            if final_key in persisted_keys:
                continue
            persisted_keys.add(final_key)

            parsed = parse_html_page(
                url=raw["url"],
                final_url=raw["final_url"],
                html=raw.get("html", ""),
                status_code=raw["status_code"],
                headers=raw.get("headers", {}),
                project_domain=domain,
            )
            page = CrawledPage(
                id=len(temp_pages) + 1,
                crawl_job_id=0,
                project_id=project_id,
                url=raw["url"],
                final_url=raw["final_url"],
                path=parsed["path"],
                depth=depth,
                status_code=parsed["status_code"],
                response_time_ms=raw.get("response_time_ms"),
                ttfb_ms=raw.get("ttfb_ms"),
                html_bytes=parsed["html_bytes"],
                script_count=parsed["script_count"],
                stylesheet_count=parsed["stylesheet_count"],
                has_compression=parsed["has_compression"],
                cache_control=parsed["cache_control"],
                security_headers_json=parsed["security_headers_json"],
                title=parsed["title"],
                title_length=parsed["title_length"],
                meta_description=parsed["meta_description"],
                meta_description_length=parsed["meta_description_length"],
                canonical_url=parsed["canonical_url"],
                meta_robots=parsed["meta_robots"],
                x_robots_tag=parsed["x_robots_tag"],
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
            )
            temp_pages.append(page)
            tech_stack.update(parsed.get("tech_stack", []))
            schema_types.update(parsed.get("schema_types_json", []))

            for lnk in parsed.get("links", []):
                temp_links.append(
                    PageLink(
                        crawl_job_id=0,
                        source_page_id=page.id,
                        source_url=page.final_url,
                        target_url=lnk["target_url"],
                        anchor_text=lnk["anchor_text"],
                        is_internal=lnk["is_internal"],
                        is_nofollow=lnk["is_nofollow"],
                    )
                )
                target_key = canonical_crawl_key(lnk["target_url"])
                if (
                    lnk["is_internal"]
                    and target_key not in seen_keys
                    and depth + 1 <= 2
                    and not is_non_html_url(lnk["target_url"])
                ):
                    seen_keys.add(target_key)
                    queue.append((lnk["target_url"], depth + 1))

        if not temp_pages:
            raise RuntimeError("Competitor site returned no crawlable pages.")

        issues = evaluate_seo_rules(temp_job, temp_pages, temp_links, normalized_url)
        scores = compute_scores(temp_job, temp_pages, issues)

        avg_words = round(sum(p.word_count for p in temp_pages) / len(temp_pages), 1)
        resp_times = [p.response_time_ms for p in temp_pages if p.response_time_ms is not None]
        avg_resp = round(sum(resp_times) / len(resp_times), 1) if resp_times else None

        record.status = "completed"
        record.overall_score = scores["overall"]
        record.technical_score = scores["technical"]
        record.content_score = scores["content"]
        record.performance_score = scores["performance"]
        record.links_score = scores["links"]
        record.indexability_score = scores["indexability"]
        record.pages_analyzed = len(temp_pages)
        record.avg_word_count = avg_words
        record.avg_response_ms = avg_resp
        record.summary_json = {
            "robots_txt_found": robots_info["robots_found"],
            "sitemap_found": robots_info["sitemap_found"],
            "ssl_valid": ssl_valid,
            "tech_stack": sorted(tech_stack),
            "schema_types": sorted(schema_types),
            "issues_count": len(issues),
            "critical_issues": sum(1 for i in issues if i.severity == "critical"),
            "homepage_title": temp_pages[0].title if temp_pages else None,
            "homepage_h1": temp_pages[0].h1_text if temp_pages else None,
        }
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except Exception as exc:
        record.status = "failed"
        record.error_message = str(exc)[:1000]
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
