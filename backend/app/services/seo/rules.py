from collections import Counter
from typing import Any, Dict, List
from urllib.parse import urlparse

from app.models import CrawlJob, CrawledPage, PageLink, SEOIssue

RULE_CATALOG: List[Dict[str, str]] = [
    # Indexability (10)
    {"rule_id": "IDX-001", "category": "indexability", "severity": "warning", "title": "Missing robots.txt file"},
    {"rule_id": "IDX-002", "category": "indexability", "severity": "warning", "title": "Missing XML sitemap"},
    {"rule_id": "IDX-003", "category": "indexability", "severity": "critical", "title": "HTTP 5xx server error"},
    {"rule_id": "IDX-004", "category": "indexability", "severity": "critical", "title": "HTTP 4xx client error"},
    {"rule_id": "IDX-005", "category": "indexability", "severity": "warning", "title": "Multi-hop redirect chain detected"},
    {"rule_id": "IDX-006", "category": "indexability", "severity": "warning", "title": "Missing canonical tag"},
    {"rule_id": "IDX-007", "category": "indexability", "severity": "info", "title": "Non-self-referencing canonical URL"},
    {"rule_id": "IDX-008", "category": "indexability", "severity": "warning", "title": "Meta robots noindex directive"},
    {"rule_id": "IDX-009", "category": "indexability", "severity": "warning", "title": "X-Robots-Tag noindex header"},
    {"rule_id": "IDX-010", "category": "indexability", "severity": "warning", "title": "Malformed canonical URL"},
    # Technical & Security (11)
    {"rule_id": "TECH-001", "category": "technical", "severity": "critical", "title": "Site not served over HTTPS"},
    {"rule_id": "TECH-002", "category": "technical", "severity": "critical", "title": "Invalid or unverified SSL/TLS certificate"},
    {"rule_id": "TECH-003", "category": "technical", "severity": "critical", "title": "Missing mobile viewport meta tag"},
    {"rule_id": "TECH-004", "category": "technical", "severity": "warning", "title": "Missing charset declaration"},
    {"rule_id": "TECH-005", "category": "technical", "severity": "warning", "title": "Missing HTML lang attribute"},
    {"rule_id": "TECH-006", "category": "technical", "severity": "info", "title": "Missing favicon link"},
    {"rule_id": "TECH-007", "category": "technical", "severity": "warning", "title": "Missing HSTS security header"},
    {"rule_id": "TECH-008", "category": "technical", "severity": "info", "title": "Missing X-Content-Type-Options header"},
    {"rule_id": "TECH-009", "category": "technical", "severity": "info", "title": "Missing Content-Security-Policy header"},
    {"rule_id": "TECH-010", "category": "technical", "severity": "info", "title": "Missing X-Frame-Options header"},
    {"rule_id": "TECH-011", "category": "technical", "severity": "warning", "title": "Deep crawl depth (> 3 clicks)"},
    # Content & On-Page (13)
    {"rule_id": "CNT-001", "category": "content", "severity": "critical", "title": "Missing page title tag"},
    {"rule_id": "CNT-002", "category": "content", "severity": "warning", "title": "Title tag too short (< 30 chars)"},
    {"rule_id": "CNT-003", "category": "content", "severity": "warning", "title": "Title tag too long (> 60 chars)"},
    {"rule_id": "CNT-004", "category": "content", "severity": "warning", "title": "Duplicate page title"},
    {"rule_id": "CNT-005", "category": "content", "severity": "warning", "title": "Missing meta description"},
    {"rule_id": "CNT-006", "category": "content", "severity": "info", "title": "Meta description too short (< 70 chars)"},
    {"rule_id": "CNT-007", "category": "content", "severity": "info", "title": "Meta description too long (> 160 chars)"},
    {"rule_id": "CNT-008", "category": "content", "severity": "warning", "title": "Duplicate meta description"},
    {"rule_id": "CNT-009", "category": "content", "severity": "critical", "title": "Missing H1 heading"},
    {"rule_id": "CNT-010", "category": "content", "severity": "warning", "title": "Multiple H1 headings on page"},
    {"rule_id": "CNT-011", "category": "content", "severity": "warning", "title": "Thin page content (< 300 words)"},
    {"rule_id": "CNT-012", "category": "content", "severity": "info", "title": "Low text-to-HTML ratio (< 10%)"},
    {"rule_id": "CNT-013", "category": "content", "severity": "info", "title": "Incomplete social meta tags (OG/Twitter)"},
    # Performance & Assets (7)
    {"rule_id": "PERF-001", "category": "performance", "severity": "warning", "title": "High Time to First Byte (> 600 ms)"},
    {"rule_id": "PERF-002", "category": "performance", "severity": "critical", "title": "Slow page response (> 2000 ms)"},
    {"rule_id": "PERF-003", "category": "performance", "severity": "warning", "title": "Large HTML document (> 150 KB)"},
    {"rule_id": "PERF-004", "category": "performance", "severity": "warning", "title": "HTTP compression disabled"},
    {"rule_id": "PERF-005", "category": "performance", "severity": "info", "title": "Missing Cache-Control header"},
    {"rule_id": "PERF-006", "category": "performance", "severity": "warning", "title": "High external script count (> 15)"},
    {"rule_id": "PERF-007", "category": "performance", "severity": "info", "title": "High external stylesheet count (> 8)"},
    # Links, Images & Structured Data (6)
    {"rule_id": "LNK-001", "category": "links", "severity": "warning", "title": "Images missing alt attributes"},
    {"rule_id": "LNK-002", "category": "links", "severity": "critical", "title": "Broken links detected on page"},
    {"rule_id": "LNK-003", "category": "links", "severity": "warning", "title": "Orphaned page with no inbound internal links"},
    {"rule_id": "LNK-004", "category": "links", "severity": "info", "title": "Low outgoing internal links (< 2)"},
    {"rule_id": "LNK-005", "category": "links", "severity": "info", "title": "Excessive external links (> 50)"},
    {"rule_id": "LNK-006", "category": "links", "severity": "info", "title": "No JSON-LD structured data found"},
]

RULE_META = {r["rule_id"]: r for r in RULE_CATALOG}


def _make_issue(
    job: CrawlJob,
    rule_id: str,
    description: str,
    recommendation: str,
    page: CrawledPage | None = None,
    evidence: str | None = None,
) -> SEOIssue:
    meta = RULE_META[rule_id]
    return SEOIssue(
        crawl_job_id=job.id,
        project_id=job.project_id,
        page_id=page.id if page else None,
        rule_id=rule_id,
        category=meta["category"],
        severity=meta["severity"],
        title=meta["title"],
        description=description,
        recommendation=recommendation,
        affected_url=page.url if page else None,
        evidence=evidence,
    )


def evaluate_seo_rules(
    job: CrawlJob,
    pages: List[CrawledPage],
    links: List[PageLink],
    base_url: str,
) -> List[SEOIssue]:
    """Run all 47 deterministic technical & on-page SEO validation rules."""
    issues: List[SEOIssue] = []
    parsed_base = urlparse(base_url)

    # Site-level checks
    if job.robots_txt_found is False:
        issues.append(
            _make_issue(
                job,
                "IDX-001",
                "No robots.txt file returned HTTP 200 at the domain root.",
                "Publish a valid /robots.txt file specifying crawl directives and your XML sitemap location.",
                evidence=f"{parsed_base.scheme}://{parsed_base.netloc}/robots.txt",
            )
        )
    if job.sitemap_found is False:
        issues.append(
            _make_issue(
                job,
                "IDX-002",
                "No valid XML sitemap was discovered via robots.txt or /sitemap.xml.",
                "Generate an XML sitemap listing canonical indexable URLs and reference it inside robots.txt.",
                evidence=f"{parsed_base.scheme}://{parsed_base.netloc}/sitemap.xml",
            )
        )
    if parsed_base.scheme != "https":
        issues.append(
            _make_issue(
                job,
                "TECH-001",
                f"The project base URL uses '{parsed_base.scheme}' instead of HTTPS.",
                "Configure TLS/SSL certificates and enforce permanent 301 redirects from HTTP to HTTPS.",
                evidence=base_url,
            )
        )
    elif job.ssl_valid is False:
        issues.append(
            _make_issue(
                job,
                "TECH-002",
                "TLS handshake or certificate validation failed for this domain.",
                "Verify your SSL certificate chain and renewal status using a trusted Certificate Authority.",
                evidence=parsed_base.netloc,
            )
        )

    # Duplicate tracking & inbound link graph
    title_counts = Counter(p.title.strip().lower() for p in pages if p.title and p.status_code < 400)
    desc_counts = Counter(
        p.meta_description.strip().lower() for p in pages if p.meta_description and p.status_code < 400
    )
    inbound_internal = Counter(
        lnk.target_url.rstrip("/") for lnk in links if lnk.is_internal
    )
    broken_by_source = Counter(
        lnk.source_page_id for lnk in links if lnk.status_code is not None and lnk.status_code >= 400
    )

    for page in pages:
        # Status & redirect rules
        if page.status_code >= 500:
            issues.append(
                _make_issue(
                    job,
                    "IDX-003",
                    f"URL returned server error HTTP {page.status_code}.",
                    "Investigate application or upstream server errors causing 5xx responses.",
                    page,
                    f"HTTP {page.status_code}",
                )
            )
            continue
        if page.status_code >= 400:
            issues.append(
                _make_issue(
                    job,
                    "IDX-004",
                    f"URL returned client error HTTP {page.status_code}.",
                    "Fix the broken target, update internal links, or configure a relevant 301 redirect.",
                    page,
                    f"HTTP {page.status_code}",
                )
            )
            continue

        if page.redirect_chain_json and len(page.redirect_chain_json) >= 2:
            issues.append(
                _make_issue(
                    job,
                    "IDX-005",
                    f"URL resolved through {len(page.redirect_chain_json)} redirect hops.",
                    "Update links to point directly to the final destination URL to reduce crawl latency.",
                    page,
                    f"Hops: {len(page.redirect_chain_json)}",
                )
            )

        # Indexability
        if not page.canonical_url:
            issues.append(
                _make_issue(
                    job,
                    "IDX-006",
                    "Page lacks a <link rel='canonical'> tag.",
                    "Add an explicit self-referencing canonical URL to prevent duplicate-content ambiguity.",
                    page,
                )
            )
        else:
            parsed_canon = urlparse(page.canonical_url)
            if parsed_canon.scheme not in ("http", "https") or not parsed_canon.netloc:
                issues.append(
                    _make_issue(
                        job,
                        "IDX-010",
                        "Canonical URL is not a valid absolute HTTP(S) URL.",
                        "Use an absolute canonical URL including scheme and host.",
                        page,
                        page.canonical_url,
                    )
                )
            elif page.canonical_url.rstrip("/") != page.final_url.rstrip("/"):
                issues.append(
                    _make_issue(
                        job,
                        "IDX-007",
                        "Canonical URL points to a different URL than the page URL.",
                        "Confirm canonicalization is intentional; non-self-canonicals signal consolidation.",
                        page,
                        f"Canonical: {page.canonical_url}",
                    )
                )

        if page.meta_robots and "noindex" in page.meta_robots.lower():
            issues.append(
                _make_issue(
                    job,
                    "IDX-008",
                    "Page specifies 'noindex' in its meta robots tag.",
                    "Ensure noindex is intentional; remove it if this page should appear in search results.",
                    page,
                    page.meta_robots,
                )
            )
        if page.x_robots_tag and "noindex" in page.x_robots_tag.lower():
            issues.append(
                _make_issue(
                    job,
                    "IDX-009",
                    "HTTP response header X-Robots-Tag contains 'noindex'.",
                    "Remove the X-Robots-Tag noindex header if this URL should be indexed.",
                    page,
                    page.x_robots_tag,
                )
            )

        # Technical & Security per page
        if not page.has_viewport:
            issues.append(
                _make_issue(
                    job,
                    "TECH-003",
                    "Missing <meta name='viewport'> tag for mobile responsiveness.",
                    "Add <meta name='viewport' content='width=device-width, initial-scale=1'> in <head>.",
                    page,
                )
            )
        if not page.has_charset:
            issues.append(
                _make_issue(
                    job,
                    "TECH-004",
                    "Missing character encoding declaration (<meta charset='utf-8'>).",
                    "Declare UTF-8 character encoding early in the document <head>.",
                    page,
                )
            )
        if not page.lang:
            issues.append(
                _make_issue(
                    job,
                    "TECH-005",
                    "Missing 'lang' attribute on the <html> element.",
                    "Set <html lang='en'> (or the appropriate BCP-47 language code) for accessibility and geo-targeting.",
                    page,
                )
            )
        if not page.has_favicon:
            issues.append(
                _make_issue(
                    job,
                    "TECH-006",
                    "No favicon <link rel='icon'> declaration found.",
                    "Add a favicon link tag so browsers and search snippets render your brand mark.",
                    page,
                )
            )

        sec = page.security_headers_json or {}
        if parsed_base.scheme == "https" and not sec.get("strict-transport-security"):
            issues.append(
                _make_issue(
                    job,
                    "TECH-007",
                    "Strict-Transport-Security (HSTS) header is missing.",
                    "Enable HSTS to enforce HTTPS connections across browsers.",
                    page,
                )
            )
        if "nosniff" not in str(sec.get("x-content-type-options", "")).lower():
            issues.append(
                _make_issue(
                    job,
                    "TECH-008",
                    "X-Content-Type-Options: nosniff header is missing.",
                    "Add 'X-Content-Type-Options: nosniff' to prevent MIME-sniffing.",
                    page,
                )
            )
        if not sec.get("content-security-policy"):
            issues.append(
                _make_issue(
                    job,
                    "TECH-009",
                    "Content-Security-Policy (CSP) header is missing.",
                    "Configure a Content-Security-Policy header to harden against XSS.",
                    page,
                )
            )
        if not sec.get("x-frame-options"):
            issues.append(
                _make_issue(
                    job,
                    "TECH-010",
                    "X-Frame-Options header is missing.",
                    "Add 'X-Frame-Options: SAMEORIGIN' (or CSP frame-ancestors) to prevent clickjacking.",
                    page,
                )
            )
        if page.depth > 3:
            issues.append(
                _make_issue(
                    job,
                    "TECH-011",
                    f"Page is at crawl depth {page.depth} from the start URL.",
                    "Flatten site architecture by linking key pages closer to the homepage (<= 3 clicks).",
                    page,
                    f"Depth: {page.depth}",
                )
            )

        # Content & On-page
        if not page.title:
            issues.append(
                _make_issue(
                    job,
                    "CNT-001",
                    "Page is missing a <title> tag.",
                    "Write a unique, descriptive 45-60 character title containing the primary keyword.",
                    page,
                )
            )
        else:
            if page.title_length < 30:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-002",
                        f"Title tag is short ({page.title_length} chars).",
                        "Expand the title to 45-60 characters to capture descriptive search intent.",
                        page,
                        page.title,
                    )
                )
            elif page.title_length > 60:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-003",
                        f"Title tag is long ({page.title_length} chars) and may truncate in SERPs.",
                        "Trim title length to <= 60 characters while preserving core keywords upfront.",
                        page,
                        page.title,
                    )
                )
            if title_counts[page.title.strip().lower()] > 1:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-004",
                        "Duplicate title tag shared with another crawled page.",
                        "Differentiate page titles so each URL targets a distinct topic.",
                        page,
                        page.title,
                    )
                )

        if not page.meta_description:
            issues.append(
                _make_issue(
                    job,
                    "CNT-005",
                    "Page has no meta description.",
                    "Add a compelling 120-155 character meta description to improve organic CTR.",
                    page,
                )
            )
        else:
            if page.meta_description_length < 70:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-006",
                        f"Meta description is short ({page.meta_description_length} chars).",
                        "Expand the meta description to 120-155 characters with a clear value proposition.",
                        page,
                        page.meta_description[:160],
                    )
                )
            elif page.meta_description_length > 160:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-007",
                        f"Meta description exceeds 160 chars ({page.meta_description_length} chars).",
                        "Condense the meta description under 160 characters to prevent SERP truncation.",
                        page,
                        page.meta_description[:180],
                    )
                )
            if desc_counts[page.meta_description.strip().lower()] > 1:
                issues.append(
                    _make_issue(
                        job,
                        "CNT-008",
                        "Duplicate meta description shared across multiple pages.",
                        "Write unique meta descriptions tailored to each page's content.",
                        page,
                    )
                )

        if page.h1_count == 0:
            issues.append(
                _make_issue(
                    job,
                    "CNT-009",
                    "Page has no <h1> heading.",
                    "Include a single clear <h1> summarizing the page's primary topic.",
                    page,
                )
            )
        elif page.h1_count > 1:
            issues.append(
                _make_issue(
                    job,
                    "CNT-010",
                    f"Page contains {page.h1_count} <h1> tags.",
                    "Use a single <h1> for the primary headline and <h2>-<h6> for sub-sections.",
                    page,
                    f"H1 count: {page.h1_count}",
                )
            )

        if page.word_count < 300:
            issues.append(
                _make_issue(
                    job,
                    "CNT-011",
                    f"Low word count detected ({page.word_count} words).",
                    "Enrich the page with helpful, original content (>= 300 words where appropriate).",
                    page,
                    f"Words: {page.word_count}",
                )
            )
        if page.text_to_html_ratio < 10.0:
            issues.append(
                _make_issue(
                    job,
                    "CNT-012",
                    f"Low text-to-HTML ratio ({page.text_to_html_ratio}%).",
                    "Reduce inline scripts/markup bloat or add meaningful textual content.",
                    page,
                    f"Ratio: {page.text_to_html_ratio}%",
                )
            )
        if not page.has_og_tags or not page.has_twitter_tags:
            issues.append(
                _make_issue(
                    job,
                    "CNT-013",
                    "Missing Open Graph or Twitter Card social metadata.",
                    "Add og:title, og:description, og:image, and twitter:card tags for rich social previews.",
                    page,
                )
            )

        # Performance & Assets
        if page.ttfb_ms is not None and page.ttfb_ms > 600:
            issues.append(
                _make_issue(
                    job,
                    "PERF-001",
                    f"High Time to First Byte ({page.ttfb_ms} ms).",
                    "Optimize backend rendering, database queries, or enable edge/page caching.",
                    page,
                    f"TTFB: {page.ttfb_ms} ms",
                )
            )
        if page.response_time_ms is not None and page.response_time_ms > 2000:
            issues.append(
                _make_issue(
                    job,
                    "PERF-002",
                    f"Slow total document response ({page.response_time_ms} ms).",
                    "Reduce server processing time and HTML payload size.",
                    page,
                    f"Response: {page.response_time_ms} ms",
                )
            )
        if page.html_bytes > 150 * 1024:
            issues.append(
                _make_issue(
                    job,
                    "PERF-003",
                    f"Large HTML payload ({round(page.html_bytes / 1024, 1)} KB).",
                    "Minify HTML, externalize inline scripts/CSS, and trim excessive DOM nodes.",
                    page,
                    f"Size: {round(page.html_bytes / 1024, 1)} KB",
                )
            )
        if not page.has_compression:
            issues.append(
                _make_issue(
                    job,
                    "PERF-004",
                    "Response was not served with gzip or brotli compression.",
                    "Enable gzip or Brotli compression at your web server or CDN.",
                    page,
                )
            )
        if not page.cache_control:
            issues.append(
                _make_issue(
                    job,
                    "PERF-005",
                    "Response lacks a Cache-Control header.",
                    "Configure appropriate Cache-Control directives for HTML and static assets.",
                    page,
                )
            )
        if page.script_count > 15:
            issues.append(
                _make_issue(
                    job,
                    "PERF-006",
                    f"Page loads {page.script_count} external <script> tags.",
                    "Bundle, defer, or remove unused JavaScript dependencies.",
                    page,
                    f"Scripts: {page.script_count}",
                )
            )
        if page.stylesheet_count > 8:
            issues.append(
                _make_issue(
                    job,
                    "PERF-007",
                    f"Page loads {page.stylesheet_count} external CSS stylesheets.",
                    "Consolidate stylesheets and eliminate unused CSS rules.",
                    page,
                    f"Stylesheets: {page.stylesheet_count}",
                )
            )

        # Links, Images & Schema
        if page.images_missing_alt > 0:
            issues.append(
                _make_issue(
                    job,
                    "LNK-001",
                    f"{page.images_missing_alt} of {page.images_count} images lack alt text.",
                    "Add descriptive alt attributes to meaningful images for accessibility and image SEO.",
                    page,
                    f"Missing alt: {page.images_missing_alt}/{page.images_count}",
                )
            )

        broken_cnt = broken_by_source.get(page.id, 0)
        if broken_cnt > 0:
            page.broken_links_count = broken_cnt
            issues.append(
                _make_issue(
                    job,
                    "LNK-002",
                    f"Page links to {broken_cnt} broken destination(s) returning 4xx/5xx.",
                    "Update or remove broken href targets.",
                    page,
                    f"Broken links: {broken_cnt}",
                )
            )

        if page.depth > 0 and inbound_internal.get(page.final_url.rstrip("/"), 0) == 0:
            issues.append(
                _make_issue(
                    job,
                    "LNK-003",
                    "Page received 0 inbound internal links from other crawled pages.",
                    "Link to this page from relevant hub/category pages so crawlers and users can discover it.",
                    page,
                )
            )
        if page.internal_links_count < 2:
            issues.append(
                _make_issue(
                    job,
                    "LNK-004",
                    f"Page has only {page.internal_links_count} outgoing internal links.",
                    "Add contextual internal links to related pages to strengthen topical clustering.",
                    page,
                    f"Internal links: {page.internal_links_count}",
                )
            )
        if page.external_links_count > 50:
            issues.append(
                _make_issue(
                    job,
                    "LNK-005",
                    f"Page contains {page.external_links_count} outbound external links.",
                    "Audit outbound links and ensure sponsored/user-generated links use appropriate rel attributes.",
                    page,
                    f"External links: {page.external_links_count}",
                )
            )
        if not page.has_schema_jsonld:
            issues.append(
                _make_issue(
                    job,
                    "LNK-006",
                    "No JSON-LD structured data detected on this page.",
                    "Add Schema.org JSON-LD markup (e.g., Organization, Article, Product, BreadcrumbList).",
                    page,
                )
            )

    return issues
