from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project, record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.ssrf import SSRFError, validate_public_url
from app.models import (
    BacklinkRecord,
    CompetitorAnalysis,
    CrawlJob,
    CrawledPage,
    GSCMetric,
    Keyword,
    Project,
    SEOIssue,
    User,
)
from app.schemas import ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Project).order_by(desc(Project.updated_at))
    if current_user.role != "admin":
        stmt = stmt.where(Project.owner_id == current_user.id)
    projects = db.scalars(stmt).all()
    return [ProjectOut.model_validate(p) for p in projects]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    try:
        normalized_url, domain = validate_public_url(payload.base_url, resolve_dns=True)
    except SSRFError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    project = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        domain=domain,
        base_url=normalized_url,
        max_pages=min(payload.max_pages, settings.CRAWLER_MAX_PAGES_LIMIT),
        max_depth=min(payload.max_depth, settings.CRAWLER_MAX_DEPTH_LIMIT),
        crawl_delay_ms=payload.crawl_delay_ms,
        respect_robots=payload.respect_robots,
        use_playwright=payload.use_playwright,
        auto_crawl_frequency=payload.auto_crawl_frequency,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    record_audit_log(db, current_user.id, "project.create", "project", str(project.id), domain)
    return ProjectOut.model_validate(project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project: Project = Depends(get_owned_project)):
    return ProjectOut.model_validate(project)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.max_pages is not None:
        project.max_pages = min(payload.max_pages, settings.CRAWLER_MAX_PAGES_LIMIT)
    if payload.max_depth is not None:
        project.max_depth = min(payload.max_depth, settings.CRAWLER_MAX_DEPTH_LIMIT)
    if payload.crawl_delay_ms is not None:
        project.crawl_delay_ms = payload.crawl_delay_ms
    if payload.respect_robots is not None:
        project.respect_robots = payload.respect_robots
    if payload.use_playwright is not None:
        project.use_playwright = payload.use_playwright
    if payload.auto_crawl_frequency is not None:
        project.auto_crawl_frequency = payload.auto_crawl_frequency
    if payload.brand_name is not None:
        project.brand_name = payload.brand_name.strip() or None
    if payload.brand_color is not None:
        project.brand_color = payload.brand_color.strip() or None
    if payload.webhook_url is not None:
        project.webhook_url = payload.webhook_url.strip() or None
    if payload.min_score_threshold is not None:
        project.min_score_threshold = payload.min_score_threshold

    db.add(project)
    db.commit()
    db.refresh(project)
    record_audit_log(db, current_user.id, "project.update", "project", str(project.id))
    return ProjectOut.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pid = project.id
    db.delete(project)
    db.commit()
    record_audit_log(db, current_user.id, "project.delete", "project", str(pid))


@router.get("/{project_id}/overview")
def get_project_overview(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    latest_crawl = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id)
        .order_by(desc(CrawlJob.created_at))
        .limit(1)
    )
    latest_completed = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )

    crawl_history = db.scalars(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(CrawlJob.completed_at.asc())
        .limit(12)
    ).all()

    issue_counts = {"critical": 0, "warning": 0, "info": 0}
    avg_response_ms = None
    avg_word_count = None
    total_pages = 0
    status_breakdown: dict[str, int] = {}

    if latest_completed:
        rows = db.execute(
            select(SEOIssue.severity, func.count(SEOIssue.id))
            .where(SEOIssue.crawl_job_id == latest_completed.id)
            .group_by(SEOIssue.severity)
        ).all()
        for sev, cnt in rows:
            issue_counts[sev] = cnt

        stats = db.execute(
            select(
                func.count(CrawledPage.id),
                func.avg(CrawledPage.response_time_ms),
                func.avg(CrawledPage.word_count),
            ).where(CrawledPage.crawl_job_id == latest_completed.id)
        ).one()
        total_pages = stats[0] or 0
        avg_response_ms = round(stats[1], 1) if stats[1] is not None else None
        avg_word_count = round(stats[2], 1) if stats[2] is not None else None

        status_rows = db.execute(
            select(CrawledPage.status_code, func.count(CrawledPage.id))
            .where(CrawledPage.crawl_job_id == latest_completed.id)
            .group_by(CrawledPage.status_code)
        ).all()
        for code, cnt in status_rows:
            bucket = f"{code // 100}xx"
            status_breakdown[bucket] = status_breakdown.get(bucket, 0) + cnt

    keywords_count = db.scalar(select(func.count(Keyword.id)).where(Keyword.project_id == project.id)) or 0
    competitors_count = (
        db.scalar(select(func.count(CompetitorAnalysis.id)).where(CompetitorAnalysis.project_id == project.id)) or 0
    )
    backlinks_count = (
        db.scalar(select(func.count(BacklinkRecord.id)).where(BacklinkRecord.project_id == project.id)) or 0
    )
    gsc_rows_count = db.scalar(select(func.count(GSCMetric.id)).where(GSCMetric.project_id == project.id)) or 0

    return {
        "project": ProjectOut.model_validate(project),
        "latest_crawl": latest_crawl,
        "latest_completed_crawl": latest_completed,
        "metrics": {
            "pages_crawled": {"value": total_pages, "provenance": "measured" if latest_completed else "unavailable"},
            "avg_response_ms": {
                "value": avg_response_ms,
                "provenance": "measured" if avg_response_ms is not None else "unavailable",
            },
            "avg_word_count": {
                "value": avg_word_count,
                "provenance": "measured" if avg_word_count is not None else "unavailable",
            },
            "keywords_discovered": {"value": keywords_count, "provenance": "measured" if keywords_count else "unavailable"},
            "competitors_tracked": {"value": competitors_count, "provenance": "measured" if competitors_count else "unavailable"},
            "imported_backlinks": {
                "value": backlinks_count if backlinks_count > 0 else None,
                "provenance": "partial_import" if backlinks_count > 0 else "unavailable",
            },
            "gsc_rows": {"value": gsc_rows_count, "provenance": "measured" if gsc_rows_count else "unavailable"},
            # External domain authority / monthly organic traffic cannot be measured without paid indexes
            "domain_authority": {"value": None, "provenance": "unavailable"},
            "monthly_organic_traffic": {"value": None, "provenance": "unavailable"},
        },
        "issue_counts": issue_counts,
        "status_breakdown": status_breakdown,
        "score_history": [
            {
                "crawl_id": j.id,
                "date": j.completed_at.isoformat() if j.completed_at else j.created_at.isoformat(),
                "overall_score": j.overall_score,
                "technical_score": j.technical_score,
                "content_score": j.content_score,
                "performance_score": j.performance_score,
                "links_score": j.links_score,
                "indexability_score": j.indexability_score,
            }
            for j in crawl_history
        ],
    }
