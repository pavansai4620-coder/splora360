from datetime import datetime, timedelta, timezone
from app.models import CrawlJob, CrawledPage, Project, SEOIssue


def test_advanced_intelligence_endpoints(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.projects.validate_public_url",
        lambda url, resolve_dns=True: ("https://example.org/", "example.org"),
    )

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "intel@example.com", "full_name": "Intel Admin", "password": "Password123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Intel Site", "base_url": "https://example.org", "auto_crawl_frequency": "weekly"},
    ).json()
    pid = proj["id"]
    assert proj["auto_crawl_frequency"] == "weekly"

    now = datetime.now(timezone.utc)
    # Older crawl (score 75) with an issue that gets fixed in newer crawl
    j1 = CrawlJob(
        project_id=pid,
        status="completed",
        engine="httpx_bs4",
        overall_score=75.0,
        technical_score=75.0,
        content_score=75.0,
        performance_score=75.0,
        links_score=75.0,
        indexability_score=75.0,
        pages_crawled=1,
        completed_at=now - timedelta(hours=1),
    )
    j2 = CrawlJob(
        project_id=pid,
        status="completed",
        engine="httpx_bs4",
        overall_score=88.0,
        technical_score=90.0,
        content_score=85.0,
        performance_score=90.0,
        links_score=85.0,
        indexability_score=90.0,
        pages_crawled=2,
        robots_txt_found=True,
        robots_txt_content="User-agent: *\nDisallow: /private/\nAllow: /\n",
        sitemap_found=True,
        sitemap_urls_json=["https://example.org/", "https://example.org/missing-from-crawl"],
        completed_at=now,
    )
    db_session.add_all([j1, j2])
    db_session.commit()

    p1 = CrawledPage(
        crawl_job_id=j2.id,
        project_id=pid,
        url="https://example.org/",
        final_url="https://example.org/",
        path="/",
        depth=0,
        status_code=200,
        html_bytes=1500,
        title="Technical SEO Guide",
        title_length=19,
        h1_text="Technical SEO Guide",
        h1_count=1,
        word_count=400,
        body_text_sample="technical seo guide optimization audit tools " * 8,
    )
    p2 = CrawledPage(
        crawl_job_id=j2.id,
        project_id=pid,
        url="https://example.org/seo-guide",
        final_url="https://example.org/seo-guide",
        path="/seo-guide",
        depth=1,
        status_code=200,
        html_bytes=1500,
        title="Technical SEO Guide Checklist",
        title_length=29,
        h1_text="Technical SEO Guide Checklist",
        h1_count=1,
        word_count=380,
        body_text_sample="technical seo guide optimization audit tools " * 8,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    iss_old = SEOIssue(
        crawl_job_id=j1.id,
        project_id=pid,
        rule_id="CNT-009",
        category="content",
        severity="critical",
        title="Missing H1",
        description="Missing H1",
        recommendation="Add H1",
        affected_url="https://example.org/",
    )
    iss_new = SEOIssue(
        crawl_job_id=j2.id,
        project_id=pid,
        page_id=p1.id,
        rule_id="CNT-002",
        category="content",
        severity="warning",
        title="Title too short",
        description="Short title",
        recommendation="Expand title",
        affected_url="https://example.org/",
    )
    db_session.add_all([iss_old, iss_new])
    db_session.commit()

    # 1. Cannibalization & near duplicates
    cann = client.get(f"/api/v1/projects/{pid}/cannibalization", headers=headers)
    assert cann.status_code == 200
    assert len(cann.json()["cannibalization_groups"]) >= 1
    assert len(cann.json()["near_duplicates"]) >= 1

    # 2. Sitemap health
    sm = client.get(f"/api/v1/projects/{pid}/sitemap-health", headers=headers)
    assert sm.status_code == 200
    assert "https://example.org/missing-from-crawl" in sm.json()["in_sitemap_not_crawled"]
    assert "https://example.org/seo-guide" in sm.json()["crawled_missing_from_sitemap"]

    # 3. Robots tester
    rt_blocked = client.post(
        f"/api/v1/projects/{pid}/robots-test",
        headers=headers,
        json={"path": "/private/secret", "user_agent": "*"},
    )
    assert rt_blocked.status_code == 200
    assert rt_blocked.json()["allowed"] is False

    rt_ok = client.post(
        f"/api/v1/projects/{pid}/robots-test",
        headers=headers,
        json={"path": "/seo-guide", "user_agent": "*"},
    )
    assert rt_ok.json()["allowed"] is True

    # 4. Crawl diff & alerts
    diff = client.get(f"/api/v1/projects/{pid}/crawl-diff?base_crawl_id={j1.id}&target_crawl_id={j2.id}", headers=headers)
    assert diff.status_code == 200
    assert diff.json()["score_deltas"]["overall"] == 13.0
    assert diff.json()["fixed_count"] == 1
    assert diff.json()["new_count"] == 1

    alerts = client.get(f"/api/v1/projects/{pid}/alerts", headers=headers)
    assert alerts.status_code == 200
    assert len(alerts.json()["alerts"]) >= 1

    # 5. JSON-LD template & AI Issue Fix
    schema_resp = client.get(f"/api/v1/crawls/{j2.id}/pages/{p1.id}/schema-template", headers=headers)
    assert schema_resp.status_code == 200
    assert schema_resp.json()["@type"] == "Organization"

    fix_resp = client.post(f"/api/v1/projects/{pid}/issues/{iss_new.id}/ai-fix", headers=headers)
    assert fix_resp.status_code == 200
    assert fix_resp.json()["response"] is not None
