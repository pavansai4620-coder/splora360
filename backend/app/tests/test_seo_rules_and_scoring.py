from app.models import CrawlJob, CrawledPage
from app.services.crawler.parser import parse_html_page
from app.services.seo.rules import RULE_CATALOG, evaluate_seo_rules
from app.services.seo.scoring import compute_scores


def test_rule_catalog_has_at_least_40_rules():
    assert len(RULE_CATALOG) >= 40
    rule_ids = [r["rule_id"] for r in RULE_CATALOG]
    assert len(rule_ids) == len(set(rule_ids))


def test_parser_rules_and_scoring():
    html = """<!doctype html>
    <html>
      <head>
        <title>Short</title>
        <meta name="robots" content="noindex" />
      </head>
      <body>
        <img src="/hero.png" />
        <a href="https://example.com/about">About</a>
        <p>Tiny text content here.</p>
      </body>
    </html>"""
    parsed = parse_html_page(
        url="http://example.com/",
        final_url="http://example.com/",
        html=html,
        status_code=200,
        headers={},
        project_domain="example.com",
    )
    assert parsed["title"] == "Short"
    assert parsed["h1_count"] == 0
    assert parsed["images_missing_alt"] == 1
    assert parsed["has_viewport"] is False

    job = CrawlJob(id=1, project_id=1, robots_txt_found=False, sitemap_found=False, ssl_valid=False)
    page = CrawledPage(
        id=1,
        crawl_job_id=1,
        project_id=1,
        url="http://example.com/",
        final_url="http://example.com/",
        path="/",
        depth=0,
        status_code=200,
        response_time_ms=2500.0,
        ttfb_ms=850.0,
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

    issues = evaluate_seo_rules(job, [page], [], "http://example.com/")
    triggered_ids = {i.rule_id for i in issues}
    assert {"IDX-001", "IDX-002", "IDX-006", "IDX-008", "TECH-001", "TECH-003", "CNT-002", "CNT-005", "CNT-009", "PERF-001", "PERF-002", "LNK-001"} <= triggered_ids

    scores = compute_scores(job, [page], issues)
    assert 0 <= scores["overall"] < 100
    assert job.overall_score == scores["overall"]
