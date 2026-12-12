from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import CrawlJob, CrawledPage, Keyword, Project, SEOIssue, SystemSetting


def _get_ollama_config(db: Session) -> Dict[str, str]:
    settings = get_settings()
    url_row = db.get(SystemSetting, "OLLAMA_BASE_URL")
    model_row = db.get(SystemSetting, "OLLAMA_DEFAULT_MODEL")
    return {
        "base_url": (url_row.value if url_row and url_row.value else settings.OLLAMA_BASE_URL).rstrip("/"),
        "default_model": (model_row.value if model_row and model_row.value else settings.OLLAMA_DEFAULT_MODEL),
    }


def check_ollama_status(db: Session) -> Dict[str, Any]:
    cfg = _get_ollama_config(db)
    candidates = [cfg["base_url"]]
    if "localhost" in cfg["base_url"]:
        candidates.append(cfg["base_url"].replace("localhost", "127.0.0.1"))

    for base_url in candidates:
        try:
            with httpx.Client(timeout=5.0, trust_env=False) as client:
                resp = client.get(f"{base_url}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                    return {
                        "available": True,
                        "base_url": base_url,
                        "default_model": cfg["default_model"],
                        "models": models,
                    }
        except Exception:
            continue
    return {
        "available": False,
        "base_url": cfg["base_url"],
        "default_model": cfg["default_model"],
        "models": [],
        "message": "Local Ollama server is unreachable. Start Ollama locally (e.g. 'ollama serve') to enable AI analysis. All other Splora360 features work without AI.",
    }


def _build_project_context(db: Session, project: Project) -> str:
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )
    if not latest:
        return f"Project: {project.name} ({project.base_url}). No completed crawls yet."

    issues = db.scalars(
        select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id).limit(20)
    ).all()
    pages = db.scalars(
        select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id).limit(10)
    ).all()
    keywords = db.scalars(
        select(Keyword).where(Keyword.project_id == project.id).order_by(Keyword.tf_idf_score.desc()).limit(15)
    ).all()

    issue_lines = [f"- [{i.severity.upper()}] {i.rule_id} {i.title} ({i.affected_url or 'site-wide'})" for i in issues]
    page_lines = [
        f"- {p.path} | status={p.status_code} | title='{p.title}' ({p.title_length}ch) | words={p.word_count} | score={p.page_score}"
        for p in pages
    ]
    kw_lines = [f"{k.keyword} (tf-idf={k.tf_idf_score})" for k in keywords]

    return (
        f"Project: {project.name} ({project.base_url})\n"
        f"Scores: Overall={latest.overall_score}/100, Technical={latest.technical_score}, "
        f"Content={latest.content_score}, Performance={latest.performance_score}, "
        f"Links={latest.links_score}, Indexability={latest.indexability_score}\n"
        f"Pages crawled: {latest.pages_crawled} | Robots.txt: {latest.robots_txt_found} | Sitemap: {latest.sitemap_found}\n"
        f"Sample Pages:\n" + "\n".join(page_lines) + "\n"
        f"Top Issues:\n" + "\n".join(issue_lines) + "\n"
        f"Measured On-Page Keywords: {', '.join(kw_lines) if kw_lines else 'None'}"
    )


def run_ollama_prompt(
    db: Session,
    project: Project,
    user_prompt: str,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    status = check_ollama_status(db)
    if not status["available"]:
        return {
            "available": False,
            "model": model or status["default_model"],
            "response": None,
            "error": status["message"],
        }

    chosen_model = model or (status["models"][0] if status["models"] else status["default_model"])
    context = _build_project_context(db, project)
    system_prompt = (
        "You are Splora360's senior technical SEO engineer. "
        "Base your recommendations strictly on the measured crawl context below. "
        "Do NOT fabricate search volume, domain authority, or metrics not present in the context.\n\n"
        f"MEASURED PROJECT DATA:\n{context}"
    )

    try:
        with httpx.Client(timeout=90.0, trust_env=False) as client:
            resp = client.post(
                f"{status['base_url']}/api/chat",
                json={
                    "model": chosen_model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            if resp.status_code != 200:
                return {
                    "available": True,
                    "model": chosen_model,
                    "response": None,
                    "error": f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}",
                }
            data = resp.json()
            text = data.get("message", {}).get("content") or data.get("response") or ""
            return {
                "available": True,
                "model": chosen_model,
                "response": text,
                "error": None,
            }
    except Exception as exc:
        return {
            "available": False,
            "model": chosen_model,
            "response": None,
            "error": f"Ollama request failed: {exc}",
        }
