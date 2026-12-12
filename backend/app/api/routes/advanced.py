import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.api.routes.crawls import _get_owned_crawl
from app.core.database import get_db
from app.core.ssrf import SSRFError
from app.models import CrawlJob, CrawledPage, PageSpeedSnapshot, Project, ShareLink
from app.services.advanced_seo import (
    analyze_bot_logs,
    compute_competitor_gap_matrix,
    compute_deep_diagnostics,
    compute_gsc_striking_distance,
    compute_internal_link_opportunities,
    create_or_get_share_link,
    fetch_pagespeed_insights,
    generate_content_brief,
    get_public_share_payload,
    notify_webhook_if_configured,
    run_ai_share_of_voice,
    run_js_render_diff,
)
from app.services.aeo_geo import get_project_aeo_geo, optimize_page_aeo_geo_ai

router = APIRouter(tags=["Advanced Intelligence & Enterprise SEO"])


class PageSpeedRequest(BaseModel):
    target_url: Optional[str] = Field(default=None, max_length=1024)
    strategy: str = Field(default="mobile", pattern="^(mobile|desktop)$")


class JsDiffRequest(BaseModel):
    target_url: Optional[str] = Field(default=None, max_length=1024)


class ContentBriefRequest(BaseModel):
    target_topic: str = Field(min_length=2, max_length=240)


class ShareOfVoiceRequest(BaseModel):
    queries: List[str] = Field(min_length=1, max_length=6)


# ---------- 1. AEO · SEO · GEO & E-E-A-T ----------
@router.get("/projects/{project_id}/aeo-geo")
def get_aeo_geo_report(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return get_project_aeo_geo(db, project)


@router.post("/crawls/{job_id}/pages/{page_id}/aeo-geo-ai")
def run_page_aeo_geo_ai_optimizer(
    job_id: int,
    page_id: int,
    db: Session = Depends(get_db),
    job: CrawlJob = Depends(_get_owned_crawl),
):
    page = db.scalar(
        select(CrawledPage).where(CrawledPage.id == page_id, CrawledPage.crawl_job_id == job.id)
    )
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crawled page not found.")
    project = db.get(Project, job.project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return optimize_page_aeo_geo_ai(db, project, page)


# ---------- 2. Core Web Vitals & PageSpeed Insights ----------
@router.get("/projects/{project_id}/pagespeed")
def list_pagespeed_snapshots(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    snaps = db.scalars(
        select(PageSpeedSnapshot)
        .where(PageSpeedSnapshot.project_id == project.id)
        .order_by(desc(PageSpeedSnapshot.created_at))
        .limit(20)
    ).all()
    return [
        {
            "id": s.id,
            "url": s.url,
            "strategy": s.strategy,
            "lcp_ms": s.lcp_ms,
            "cls": s.cls,
            "inp_ms": s.inp_ms,
            "fcp_ms": s.fcp_ms,
            "speed_index_ms": s.speed_index_ms,
            "perf_score": s.perf_score,
            "accessibility_score": s.accessibility_score,
            "best_practices_score": s.best_practices_score,
            "seo_score": s.seo_score,
            "created_at": s.created_at,
        }
        for s in snaps
    ]


@router.post("/projects/{project_id}/pagespeed")
def trigger_pagespeed_check(
    payload: PageSpeedRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    try:
        snap = fetch_pagespeed_insights(
            db, project, target_url=payload.target_url, strategy=payload.strategy
        )
    except SSRFError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {
        "id": snap.id,
        "url": snap.url,
        "strategy": snap.strategy,
        "lcp_ms": snap.lcp_ms,
        "cls": snap.cls,
        "inp_ms": snap.inp_ms,
        "fcp_ms": snap.fcp_ms,
        "speed_index_ms": snap.speed_index_ms,
        "perf_score": snap.perf_score,
        "accessibility_score": snap.accessibility_score,
        "best_practices_score": snap.best_practices_score,
        "seo_score": snap.seo_score,
        "created_at": snap.created_at,
    }


# ---------- 3. JS Rendering Diff ----------
@router.post("/projects/{project_id}/js-render-diff")
def check_js_render_diff(
    payload: JsDiffRequest,
    project: Project = Depends(get_owned_project),
):
    try:
        return run_js_render_diff(project, target_url=payload.target_url)
    except SSRFError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


# ---------- 4. Internal Link Equity Opportunities ----------
@router.get("/projects/{project_id}/link-opportunities")
def get_link_opportunities(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return compute_internal_link_opportunities(db, project.id)


# ---------- 5. Multi-Competitor Schema & Tech Gap Matrix ----------
@router.get("/projects/{project_id}/competitor-gap")
def get_competitor_gap(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return compute_competitor_gap_matrix(db, project.id)


# ---------- 6. Content Brief Architect & AI Share-of-Voice ----------
@router.post("/projects/{project_id}/ai/content-brief")
def create_ai_content_brief(
    payload: ContentBriefRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return generate_content_brief(db, project, payload.target_topic)


@router.post("/projects/{project_id}/ai/share-of-voice")
def probe_ai_share_of_voice(
    payload: ShareOfVoiceRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    clean_queries = [q.strip() for q in payload.queries if q.strip()]
    if not clean_queries:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one prompt.")
    return run_ai_share_of_voice(db, project, clean_queries)


# ---------- 7. GSC Striking Distance ----------
@router.get("/projects/{project_id}/gsc/opportunities")
def get_gsc_striking_distance(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return compute_gsc_striking_distance(db, project.id)


# ---------- 8. Bot & Crawl Budget Log Analyzer ----------
@router.post("/projects/{project_id}/logs/analyze")
async def analyze_uploaded_bot_logs(
    file: UploadFile = File(...),
    project: Project = Depends(get_owned_project),
):
    raw_bytes = await file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Log file exceeds 5 MB limit.")
    try:
        return analyze_bot_logs(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# ---------- 9. Deep Diagnostics ----------
@router.get("/projects/{project_id}/deep-diagnostics")
def get_deep_diagnostics(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return compute_deep_diagnostics(db, project.id)


# ---------- 10. Client Shareable Audit Links & CI/CD Webhook Gate ----------
@router.get("/projects/{project_id}/share-link")
def get_share_link(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(ShareLink).where(ShareLink.project_id == project.id, ShareLink.is_active.is_(True))
    )
    if not existing:
        return {"active": False, "token": None}
    return {"active": True, "token": existing.token, "created_at": existing.created_at}


@router.post("/projects/{project_id}/share-link")
def create_share_link(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    link = create_or_get_share_link(db, project)
    return {"active": True, "token": link.token, "created_at": link.created_at}


@router.delete("/projects/{project_id}/share-link")
def revoke_share_link(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    links = db.scalars(select(ShareLink).where(ShareLink.project_id == project.id, ShareLink.is_active.is_(True))).all()
    for l in links:
        l.is_active = False
    db.commit()
    return {"active": False}


@router.get("/share/{token}")
def get_public_share_report(
    token: str,
    db: Session = Depends(get_db),
):
    payload = get_public_share_payload(db, token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link is invalid or revoked.")
    return payload


@router.post("/projects/{project_id}/ci-token")
def generate_ci_token(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    project.ci_api_token = f"sp360_{secrets.token_urlsafe(24)}"
    db.commit()
    db.refresh(project)
    return {"ci_api_token": project.ci_api_token, "min_score_threshold": project.min_score_threshold}


@router.post("/ci/projects/{project_id}/check")
def run_ci_seo_gate(
    project_id: int,
    x_ci_token: Optional[str] = Header(default=None),
    threshold: Optional[float] = Query(default=None, ge=0, le=100),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or not project.ci_api_token or not x_ci_token or not secrets.compare_digest(project.ci_api_token, x_ci_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-CI-Token.")

    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at), desc(CrawlJob.id))
        .limit(1)
    )
    if not latest:
        return {"passed": False, "reason": "No completed crawl found for this project."}

    min_score = threshold if threshold is not None else float(project.min_score_threshold or 70.0)
    passed = float(latest.overall_score or 0.0) >= min_score
    notify_webhook_if_configured(project, latest)
    return {
        "passed": passed,
        "overall_score": latest.overall_score,
        "aeo_score": latest.aeo_score,
        "geo_score": latest.geo_score,
        "eeat_score": latest.eeat_score,
        "threshold": min_score,
        "crawl_id": latest.id,
        "pages_crawled": latest.pages_crawled,
    }
