from datetime import datetime, timezone

from app.models import (
    CompetitorAnalysis,
    CrawlJob,
    CrawledPage,
    GSCMetric,
    Keyword,
    PageLink,
)
from app.services.aeo_geo import evaluate_ai_bots_robots
from app.services.crawler.parser import parse_html_page


def test_parser_aeo_geo_accessibility_signals():
    html = """
    <html lang="en">
      <head>
        <title>What Is Technical SEO?</title>
        <meta name="description" content="Complete technical SEO and AEO guide." />
        <meta name="author" content="Splora Team" />
        <link rel="alternate" hreflang="en-US" href="https://example.org/en-us" />
        <link rel="alternate" hreflang="en_UK" href="https://example.org/uk" />
        <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "sameAs": ["https://x.com/splora360"],
            "author": {"@type": "Person", "name": "Priya"},
            "datePublished": "2026-01-10"
          }
        </script>
      </head>
      <body>
        <h1>What Is Technical SEO?</h1>
        <h2>How does AEO improve visibility?</h2>
        <h4>Skipped heading level</h4>
        <p>Answer Engine Optimization structures concise facts directly beneath question headings so search engines and AI models extract clean answers with 42% higher citation accuracy in 2026 studies across enterprise web properties and SaaS hubs.</p>
        <ul><li>Step 1</li><li>Step 2</li></ul>
        <img src="/hero.webp" alt="Architecture diagram" />
        <img src="/legacy.jpg" alt="Old photo" />
        <a href="https://example.org/contact">click here</a>
        <a href="https://example.org/about"></a>
      </body>
    </html>
    """
    parsed = parse_html_page(
        url="https://example.org/",
        final_url="https://example.org/",
        html=html,
        status_code=200,
        headers={"content-encoding": "gzip"},
        project_domain="example.org",
    )
    sig = parsed["aeo_geo_signals"]
    assert sig["question_headings"] >= 1
    assert sig["list_count"] == 1
    assert sig["concise_answers"] >= 1
    assert sig["stats_mentions"] >= 2
    assert sig["has_author_or_date"] is True
    assert sig["has_sameas"] is True
    assert sig["heading_skips"] >= 1
    assert sig["generic_anchors"] >= 1
    assert sig["icon_links_missing_label"] >= 1
    assert sig["modern_images"] == 1
    assert sig["legacy_images"] == 1
    assert "FAQPage" in parsed["schema_types_json"]


def test_ai_bots_robots_matrix():
    robots = (
        "User-agent: GPTBot\nDisallow: /\n\n"
        "User-agent: PerplexityBot\nAllow: /\n\n"
        "User-agent: *\nAllow: /\n"
    )
    matrix = evaluate_ai_bots_robots(True, robots)
    assert matrix["GPTBot"]["allowed"] is False
    assert matrix["GPTBot"]["status"] == "blocked"
    assert matrix["PerplexityBot"]["allowed"] is True
    assert matrix["PerplexityBot"]["status"] == "explicitly_allowed"
    assert matrix["OAI-SearchBot"]["allowed"] is True
    assert matrix["OAI-SearchBot"]["status"] == "default_allowed"


def test_advanced_endpoints_end_to_end(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.projects.validate_public_url",
        lambda url, resolve_dns=True: ("https://example.org/", "example.org"),
    )

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "adv@example.com", "full_name": "Adv User", "password": "Password123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Adv Site", "base_url": "https://example.org"},
    ).json()
    pid = proj["id"]

    # White-label & webhook update
    upd = client.put(
        f"/api/v1/projects/{pid}",
        headers=headers,
        json={"brand_name": "Push Digital Agency", "brand_color": "#0EA5E9", "min_score_threshold": 80.0},
    )
    assert upd.status_code == 200
    assert upd.json()["brand_name"] == "Push Digital Agency"

    now = datetime.now(timezone.utc)
    job = CrawlJob(
        project_id=pid,
        status="completed",
        engine="httpx_bs4",
        overall_score=86.5,
        technical_score=88.0,
        content_score=84.0,
        performance_score=90.0,
        links_score=82.0,
        indexability_score=89.0,
        pages_crawled=3,
        robots_txt_found=True,
        robots_txt_content="User-agent: GPTBot\nDisallow: /\nUser-agent: *\nAllow: /\n",
        llms_txt_found=True,
        llms_txt_content="# Adv Site\n> Official docs",
        completed_at=now,
    )
    db_session.add(job)
    db_session.commit()

    p1 = CrawledPage(
        crawl_job_id=job.id,
        project_id=pid,
        url="https://example.org/",
        final_url="https://example.org/",
        path="/",
        depth=0,
        status_code=200,
        html_bytes=2000,
        title="How to Scale SEO",
        h1_count=1,
        word_count=900,
        readability_score=60.0,
        external_links_count=2,
        has_og_tags=True,
        schema_types_json=["Organization", "FAQPage"],
        page_score=91.0,
        aeo_geo_signals_json={
            "question_headings": 2,
            "list_count": 2,
            "table_count": 1,
            "concise_answers": 2,
            "stats_mentions": 4,
            "has_author_or_date": True,
            "has_sameas": True,
            "heading_skips": 0,
            "generic_anchors": 0,
            "icon_links_missing_label": 0,
            "legacy_images": 1,
            "modern_images": 2,
            "schema_raw_items": [{"@type": "Organization", "url": False}],
        },
    )
    p2 = CrawledPage(
        crawl_job_id=job.id,
        project_id=pid,
        url="https://example.org/about",
        final_url="https://example.org/about",
        path="/about",
        depth=1,
        status_code=200,
        html_bytes=1200,
        title="About Adv Site",
        h1_count=1,
        word_count=450,
        page_score=82.0,
        redirect_chain_json=["http://example.org/about"],
        hreflang_json=[{"hreflang": "en_UK", "href": "https://example.org/uk"}],
    )
    p3 = CrawledPage(
        crawl_job_id=job.id,
        project_id=pid,
        url="https://example.org/services",
        final_url="https://example.org/services",
        path="/services",
        depth=1,
        status_code=200,
        html_bytes=1300,
        title="SEO Services",
        h1_count=1,
        word_count=500,
        page_score=80.0,
    )
    db_session.add_all([p1, p2, p3])
    db_session.commit()

    # Links: homepage links to /about, /services has 0 inbound links
    db_session.add_all([
        PageLink(crawl_job_id=job.id, source_page_id=p1.id, source_url=p1.final_url, target_url=p2.final_url, is_internal=True, is_nofollow=False, status_code=200),
        PageLink(crawl_job_id=job.id, source_page_id=p2.id, source_url=p2.final_url, target_url="https://broken.example.net/404", is_internal=False, is_nofollow=False, status_code=404),
    ])

    # Competitor with Product schema
    db_session.add(
        CompetitorAnalysis(
            project_id=pid,
            competitor_domain="rival.com",
            competitor_url="https://rival.com/",
            status="completed",
            overall_score=78.0,
            summary_json={"schema_types": ["Organization", "Product", "BreadcrumbList"], "tech_stack": ["Next.js"]},
        )
    )
    # GSC striking distance row
    db_session.add(
        GSCMetric(
            project_id=pid,
            query="enterprise technical seo",
            page="https://example.org/services",
            clicks=10,
            impressions=1000,
            ctr=1.0,
            position=7.5,
        )
    )
    db_session.add(
        Keyword(project_id=pid, keyword="technical seo", source="title", frequency=3, tf_idf_score=0.92, in_title=True, in_h1=True)
    )
    db_session.commit()

    # 1. AEO · GEO · E-E-A-T
    aeo = client.get(f"/api/v1/projects/{pid}/aeo-geo", headers=headers)
    assert aeo.status_code == 200
    aeo_data = aeo.json()
    assert aeo_data["has_crawl"] is True
    assert aeo_data["llms_txt"]["found"] is True
    assert "# Adv Site" in aeo_data["llms_txt"]["recommended_template"]
    assert aeo_data["ai_crawlers"]["GPTBot"]["allowed"] is False

    # 2. Internal Link Opportunities
    opps = client.get(f"/api/v1/projects/{pid}/link-opportunities", headers=headers)
    assert opps.status_code == 200
    assert any(o["target_path"] == "/services" for o in opps.json()["opportunities"])

    # 3. Competitor Gap
    gap = client.get(f"/api/v1/projects/{pid}/competitor-gap", headers=headers)
    assert gap.status_code == 200
    assert "Product" in gap.json()["missing_schemas"]

    # 4. GSC Striking Distance
    gsc = client.get(f"/api/v1/projects/{pid}/gsc/opportunities", headers=headers)
    assert gsc.status_code == 200
    assert gsc.json()["opportunities"][0]["estimated_gain_clicks"] > 0

    # 5. Deep Diagnostics
    diag = client.get(f"/api/v1/projects/{pid}/deep-diagnostics", headers=headers)
    assert diag.status_code == 200
    djson = diag.json()
    assert len(djson["redirects"]) == 1
    assert len(djson["broken_links"]) == 1
    assert len(djson["hreflang_issues"]) == 1
    assert len(djson["schema_validations"]) == 1

    # 6. Bot Log Analyzer
    sample_log = b'66.249.66.1 - - [10/Dec/2026:10:00:00 +0000] "GET /services HTTP/1.1" 200 1234 "-" "Googlebot/2.1"\n1.2.3.4 - - [10/Dec/2026:10:01:00 +0000] "GET /old-404 HTTP/1.1" 404 321 "-" "GPTBot/1.0"\n'
    log_resp = client.post(
        f"/api/v1/projects/{pid}/logs/analyze",
        headers=headers,
        files={"file": ("access.log", sample_log, "text/plain")},
    )
    assert log_resp.status_code == 200
    assert log_resp.json()["total_bot_hits"] == 2
    assert log_resp.json()["crawl_waste_4xx_5xx"][0]["path"] == "/old-404"

    # 7. Public Share Link (no auth)
    share_create = client.post(f"/api/v1/projects/{pid}/share-link", headers=headers)
    assert share_create.status_code == 200
    token = share_create.json()["token"]
    pub = client.get(f"/api/v1/share/{token}")
    assert pub.status_code == 200
    assert pub.json()["project"]["name"] == "Push Digital Agency"

    # 8. CI/CD Gate
    tok_resp = client.post(f"/api/v1/projects/{pid}/ci-token", headers=headers)
    assert tok_resp.status_code == 200
    ci_token = tok_resp.json()["ci_api_token"]
    gate = client.post(f"/api/v1/ci/projects/{pid}/check", headers={"X-CI-Token": ci_token})
    assert gate.status_code == 200
    assert gate.json()["passed"] is True

    # 9. White-label PDF & Excel export
    pdf = client.get(f"/api/v1/projects/{pid}/reports/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    xlsx = client.get(f"/api/v1/projects/{pid}/reports/xlsx", headers=headers)
    assert xlsx.status_code == 200
