from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project, record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.models import CrawlJob, CrawledPage, Project, User
from app.schemas import CrawlJobOut, CrawlStartRequest, CrawledPageOut
from app.services.crawler.runner import launch_crawl_job_async

router = APIRouter(tags=["Crawls"])


def _get_owned_crawl(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CrawlJob:
    job = db.get(CrawlJob, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crawl job not found.")
    project = db.get(Project, job.project_id)
    if not project or (project.owner_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return job


@router.post("/projects/{project_id}/crawls", response_model=CrawlJobOut, status_code=status.HTTP_202_ACCEPTED)
def start_crawl(
    payload: CrawlStartRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    if payload.max_pages is not None:
        project.max_pages = min(payload.max_pages, settings.CRAWLER_MAX_PAGES_LIMIT)
    if payload.max_depth is not None:
        project.max_depth = min(payload.max_depth, settings.CRAWLER_MAX_DEPTH_LIMIT)

    active = db.scalar(
        select(CrawlJob).where(CrawlJob.project_id == project.id, CrawlJob.status.in_(["queued", "running"]))
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A crawl job is already running for this project.",
        )

    job = CrawlJob(
        project_id=project.id,
        status="queued",
        engine=payload.engine,
        pages_discovered=0,
        pages_crawled=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    record_audit_log(db, current_user.id, "crawl.start", "crawl_job", str(job.id), f"engine={job.engine}")
    launch_crawl_job_async(job.id)
    return CrawlJobOut.model_validate(job)


@router.get("/projects/{project_id}/crawls", response_model=list[CrawlJobOut])
def list_project_crawls(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    jobs = db.scalars(
        select(CrawlJob).where(CrawlJob.project_id == project.id).order_by(desc(CrawlJob.created_at)).limit(25)
    ).all()
    return [CrawlJobOut.model_validate(j) for j in jobs]


@router.get("/crawls/{job_id}", response_model=CrawlJobOut)
def get_crawl(job: CrawlJob = Depends(_get_owned_crawl)):
    return CrawlJobOut.model_validate(job)


@router.post("/crawls/{job_id}/cancel", response_model=CrawlJobOut)
def cancel_crawl(
    job: CrawlJob = Depends(_get_owned_crawl),
    db: Session = Depends(get_db),
):
    if job.status in ("queued", "running"):
        job.status = "cancelled"
        db.add(job)
        db.commit()
        db.refresh(job)
    return CrawlJobOut.model_validate(job)


@router.get("/crawls/{job_id}/pages", response_model=list[CrawledPageOut])
def list_crawl_pages(
    job: CrawlJob = Depends(_get_owned_crawl),
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(CrawledPage).where(CrawledPage.crawl_job_id == job.id).order_by(CrawledPage.depth.asc(), CrawledPage.id.asc())
    pages = db.scalars(stmt).all()
    if search:
        s = search.lower()
        pages = [p for p in pages if s in p.final_url.lower() or (p.title and s in p.title.lower())]
    if status_filter == "2xx":
        pages = [p for p in pages if 200 <= p.status_code < 300]
    elif status_filter == "3xx":
        pages = [p for p in pages if 300 <= p.status_code < 400]
    elif status_filter == "4xx_5xx":
        pages = [p for p in pages if p.status_code >= 400]
    return [CrawledPageOut.model_validate(p) for p in pages]


@router.get("/crawls/{job_id}/pages/{page_id}", response_model=CrawledPageOut)
def get_crawl_page(
    page_id: int,
    job: CrawlJob = Depends(_get_owned_crawl),
    db: Session = Depends(get_db),
):
    page = db.scalar(
        select(CrawledPage).where(CrawledPage.id == page_id, CrawledPage.crawl_job_id == job.id)
    )
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")
    return CrawledPageOut.model_validate(page)
