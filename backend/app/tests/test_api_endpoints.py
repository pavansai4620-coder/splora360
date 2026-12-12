from app.models import CrawlJob, CrawledPage, Project


def test_full_api_surface_integration(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.projects.validate_public_url",
        lambda url, resolve_dns=True: ("https://example.org/", "example.org"),
    )

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "api@example.com", "full_name": "API Admin", "password": "Password123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj_resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "API Site", "base_url": "https://example.org"},
    )
    assert proj_resp.status_code == 201
    pid = proj_resp.json()["id"]

    # Seed a completed crawl & page in DB to verify all audit/report/graph endpoints over HTTP
    job = CrawlJob(
        project_id=pid,
        status="completed",
        engine="httpx_bs4",
        pages_discovered=1,
        pages_crawled=1,
        overall_score=82.5,
        technical_score=85.0,
        content_score=80.0,
        performance_score=90.0,
        links_score=75.0,
        indexability_score=80.0,
    )
    db_session.add(job)
    db_session.commit()

    page = CrawledPage(
        crawl_job_id=job.id,
        project_id=pid,
        url="https://example.org/",
        final_url="https://example.org/",
        path="/",
        depth=0,
        status_code=200,
        html_bytes=2048,
        title="Example Home",
        title_length=12,
        word_count=350,
        page_score=84.0,
    )
    db_session.add(page)
    db_session.commit()

    assert client.get(f"/api/v1/crawls/{job.id}/rules", headers=headers).status_code == 200
    assert len(client.get(f"/api/v1/crawls/{job.id}/rules", headers=headers).json()) >= 40
    assert client.get(f"/api/v1/crawls/{job.id}/score-breakdown", headers=headers).status_code == 200
    assert client.get(f"/api/v1/crawls/{job.id}/pages", headers=headers).status_code == 200
    assert client.get(f"/api/v1/projects/{pid}/backlinks", headers=headers).status_code == 200
    assert client.get(f"/api/v1/projects/{pid}/backlinks/internal-graph", headers=headers).status_code == 200
    assert client.get(f"/api/v1/projects/{pid}/gsc/summary", headers=headers).status_code == 200
    assert client.get("/api/v1/ai/status", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/stats", headers=headers).status_code == 200

    pdf = client.get(f"/api/v1/projects/{pid}/reports/pdf", headers=headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    xlsx = client.get(f"/api/v1/projects/{pid}/reports/xlsx", headers=headers)
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"

    csv_r = client.get(f"/api/v1/projects/{pid}/reports/csv?dataset=pages", headers=headers)
    assert csv_r.status_code == 200 and b"url,status_code" in csv_r.content
