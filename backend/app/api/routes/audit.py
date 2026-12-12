from collections import Counter
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.crawls import _get_owned_crawl
from app.core.database import get_db
from app.models import CrawlJob, SEOIssue
from app.schemas import SEOIssueOut
from app.services.seo.rules import RULE_CATALOG

router = APIRouter(tags=["SEO Audit & Scoring"])


@router.get("/crawls/{job_id}/issues", response_model=list[SEOIssueOut])
def list_crawl_issues(
    job: CrawlJob = Depends(_get_owned_crawl),
    category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(SEOIssue).where(SEOIssue.crawl_job_id == job.id)
    if category:
        stmt = stmt.where(SEOIssue.category == category)
    if severity:
        stmt = stmt.where(SEOIssue.severity == severity)
    issues = db.scalars(stmt.order_by(SEOIssue.severity.asc(), SEOIssue.id.asc())).all()
    return [SEOIssueOut.model_validate(i) for i in issues]


@router.get("/crawls/{job_id}/rules")
def list_rule_results(
    job: CrawlJob = Depends(_get_owned_crawl),
    db: Session = Depends(get_db),
):
    issues = db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == job.id)).all()
    counts = Counter(i.rule_id for i in issues)
    return [
        {
            **rule,
            "failed_count": counts.get(rule["rule_id"], 0),
            "passed": counts.get(rule["rule_id"], 0) == 0,
        }
        for rule in RULE_CATALOG
    ]


@router.get("/crawls/{job_id}/score-breakdown")
def get_score_breakdown(job: CrawlJob = Depends(_get_owned_crawl)):
    return {
        "overall": job.overall_score,
        "pillars": [
            {"key": "technical", "label": "Technical & Security", "score": job.technical_score, "weight": 0.22},
            {"key": "content", "label": "Content & On-Page", "score": job.content_score, "weight": 0.25},
            {"key": "performance", "label": "Performance & Assets", "score": job.performance_score, "weight": 0.20},
            {"key": "links", "label": "Links & Schema", "score": job.links_score, "weight": 0.15},
            {"key": "indexability", "label": "Indexability & Health", "score": job.indexability_score, "weight": 0.18},
        ],
    }
