from collections import defaultdict
from typing import Dict, List

from app.models import CrawlJob, CrawledPage, SEOIssue

PILLARS = ("technical", "content", "performance", "links", "indexability")
PILLAR_WEIGHTS = {
    "technical": 0.22,
    "content": 0.25,
    "performance": 0.20,
    "links": 0.15,
    "indexability": 0.18,
}
SEVERITY_PENALTIES = {
    "critical": 18.0,
    "warning": 7.0,
    "info": 2.0,
}


def compute_scores(
    job: CrawlJob,
    pages: List[CrawledPage],
    issues: List[SEOIssue],
) -> Dict[str, float]:
    """
    Compute deterministic 0-100 scores for each of the 5 Splora Orbit pillars
    and each crawled page based on normalized issue density.
    """
    page_count = max(1, len(pages))

    # Per-page scores
    issues_by_page: Dict[int, List[SEOIssue]] = defaultdict(list)
    site_issues: List[SEOIssue] = []
    for iss in issues:
        if iss.page_id is not None:
            issues_by_page[iss.page_id].append(iss)
        else:
            site_issues.append(iss)

    for page in pages:
        penalty = sum(SEVERITY_PENALTIES.get(i.severity, 2.0) for i in issues_by_page.get(page.id, []))
        page.page_score = round(max(0.0, min(100.0, 100.0 - penalty)), 1)

    # Pillar scores averaged per page + site-wide penalties
    pillar_scores: Dict[str, float] = {}
    for pillar in PILLARS:
        pillar_issues = [i for i in issues if i.category == pillar]
        total_penalty = 0.0
        for iss in pillar_issues:
            base_pen = SEVERITY_PENALTIES.get(iss.severity, 2.0)
            if iss.page_id is None:
                # Site-level issues impact the pillar directly (scaled conservatively)
                total_penalty += base_pen * 0.8
            else:
                # Page-level issues normalized across crawled pages
                total_penalty += base_pen / page_count
        pillar_scores[pillar] = round(max(0.0, min(100.0, 100.0 - total_penalty)), 1)

    overall = sum(pillar_scores[p] * PILLAR_WEIGHTS[p] for p in PILLARS)
    overall_rounded = round(max(0.0, min(100.0, overall)), 1)

    job.technical_score = pillar_scores["technical"]
    job.content_score = pillar_scores["content"]
    job.performance_score = pillar_scores["performance"]
    job.links_score = pillar_scores["links"]
    job.indexability_score = pillar_scores["indexability"]
    job.overall_score = overall_rounded

    return {
        "overall": overall_rounded,
        **pillar_scores,
    }
