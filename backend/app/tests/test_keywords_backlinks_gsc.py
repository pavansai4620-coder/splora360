from app.models import CrawledPage, CrawlJob, Project, User
from app.services.ai_assistant import check_ollama_status
from app.services.backlinks import build_internal_link_graph, import_backlinks_csv
from app.services.gsc import get_gsc_summary, import_gsc_csv
from app.services.keywords import extract_onpage_keywords


def test_keywords_gsc_backlinks_and_ai_fallback(db_session):
    user = User(email="seo@test.local", full_name="SEO Pro", hashed_password="x", role="user")
    db_session.add(user)
    db_session.commit()

    project = Project(
        owner_id=user.id,
        name="Analytics Project",
        domain="example.org",
        base_url="https://example.org/",
    )
    db_session.add(project)
    db_session.commit()

    job = CrawlJob(project_id=project.id, status="completed", engine="httpx_bs4")
    db_session.add(job)
    db_session.commit()

    page = CrawledPage(
        crawl_job_id=job.id,
        project_id=project.id,
        url="https://example.org/",
        final_url="https://example.org/",
        path="/",
        depth=0,
        status_code=200,
        html_bytes=1200,
        title="Technical SEO Audit Guide",
        title_length=25,
        meta_description="Complete technical seo audit checklist and crawl guide.",
        meta_description_length=57,
        h1_count=1,
        h1_text="Technical SEO Audit",
        word_count=320,
        body_text_sample="technical seo audit guide crawl budget technical seo audit checklist optimization " * 8,
    )
    db_session.add(page)
    db_session.commit()

    kws = extract_onpage_keywords(db_session, project.id, job.id)
    assert len(kws) > 0
    assert all(k.search_volume is None for k in kws)

    gsc_csv = b"Query,Page,Clicks,Impressions,CTR,Position\nseo audit,https://example.org/,120,2400,5.0%,4.2\n"
    imported_gsc = import_gsc_csv(db_session, project.id, gsc_csv)
    assert imported_gsc == 1
    summary = get_gsc_summary(db_session, project.id)
    assert summary["total_clicks"] == 120
    assert summary["total_impressions"] == 2400

    bl_csv = b"source_url,target_url,anchor_text,rel_type\nhttps://partner.org/post,https://example.org/,SEO Guide,follow\n"
    imported_bl = import_backlinks_csv(db_session, project.id, bl_csv)
    assert imported_bl == 1

    graph = build_internal_link_graph(db_session, project.id)
    assert graph["has_crawl"] is True
    assert len(graph["nodes"]) == 1

    ollama = check_ollama_status(db_session)
    assert "available" in ollama
