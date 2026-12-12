from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.api.routes.crawls import _get_owned_crawl
from app.core.database import get_db
from app.models import CrawlJob, CrawledPage, Project, SEOIssue
from app.services.intelligence import (
    analyze_sitemap_vs_crawl,
    compute_crawl_diff,
    detect_cannibalization_and_duplicates,
    generate_issue_ai_fix,
    generate_jsonld_template,
    get_project_alerts,
    test_robots_txt,
)

router = APIRouter(tags=["Advanced SEO Intelligence"])


class RobotsTestRequest(BaseModel):
    path: str = Field(default="/", min_length=1, max_length=500)
    user_agent: str = Field(default="*", min_length=1, max_length=100)


@router.get("/projects/{project_id}/cannibalization")
def get_cannibalization(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return detect_cannibalization_and_duplicates(db, project.id)


@router.get("/projects/{project_id}/sitemap-health")
def get_sitemap_health(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return analyze_sitemap_vs_crawl(db, project.id)


@router.post("/projects/{project_id}/robots-test")
def run_robots_test(
    payload: RobotsTestRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return test_robots_txt(db, project, payload.path, payload.user_agent)


@router.get("/projects/{project_id}/crawl-diff")
def get_crawl_diff(
    base_crawl_id: Optional[int] = Query(default=None),
    target_crawl_id: Optional[int] = Query(default=None),
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return compute_crawl_diff(db, project.id, base_crawl_id, target_crawl_id)


@router.get("/projects/{project_id}/alerts")
def list_project_alerts(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return {"alerts": get_project_alerts(db, project.id)}


@router.get("/crawls/{job_id}/pages/{page_id}/schema-template")
def get_page_schema_template(
    page_id: int,
    job: CrawlJob = Depends(_get_owned_crawl),
    db: Session = Depends(get_db),
):
    page = db.scalar(
        select(CrawledPage).where(CrawledPage.id == page_id, CrawledPage.crawl_job_id == job.id)
    )
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")
    project = db.get(Project, job.project_id)
    assert project is not None
    return generate_jsonld_template(page, project)


@router.post("/projects/{project_id}/issues/{issue_id}/ai-fix")
def ai_fix_issue(
    issue_id: int,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    issue = db.scalar(
        select(SEOIssue).where(SEOIssue.id == issue_id, SEOIssue.project_id == project.id)
    )
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return generate_issue_ai_fix(db, project, issue)
