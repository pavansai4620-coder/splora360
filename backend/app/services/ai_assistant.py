from collections import Counter
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import CrawlJob, CrawledPage, Keyword, Project, SEOIssue, SystemSetting


def _get_ai_config(db: Session) -> Dict[str, str]:
    settings = get_settings()

    def _val(key: str, default: str) -> str:
        row = db.get(SystemSetting, key)
        return (row.value if row and row.value else default).strip()

    return {
        "ollama_url": _val("OLLAMA_BASE_URL", settings.OLLAMA_BASE_URL).rstrip("/"),
        "ollama_model": _val("OLLAMA_DEFAULT_MODEL", settings.OLLAMA_DEFAULT_MODEL),
        "llm_url": _val("LLM_API_URL", settings.LLM_API_URL).rstrip("/"),
        "llm_key": _val("LLM_API_KEY", settings.LLM_API_KEY),
        "llm_model": _val("LLM_MODEL", settings.LLM_MODEL),
    }


def check_ollama_status(db: Session) -> Dict[str, Any]:
    """
    Check available AI providers in order:
    1. Configured Cloud OpenAI-compatible LLM (e.g., Groq/Gemini/OpenRouter free tier)
    2. Local Ollama server
    3. Built-in Grounded SEO Intelligence Engine (always available 24/7)
    """
    cfg = _get_ai_config(db)

    if cfg["llm_url"] and cfg["llm_key"]:
        model_name = cfg["llm_model"] or "llama-3.3-70b-versatile"
        return {
            "available": True,
            "provider": "cloud_llm",
            "ollama_available": False,
            "base_url": cfg["llm_url"],
            "default_model": model_name,
            "models": [model_name],
            "message": f"Cloud LLM configured ({model_name}).",
        }

    candidates = [cfg["ollama_url"]]
    if "localhost" in cfg["ollama_url"]:
        candidates.append(cfg["ollama_url"].replace("localhost", "127.0.0.1"))

    for base_url in candidates:
        try:
            with httpx.Client(timeout=3.0, trust_env=False) as client:
                resp = client.get(f"{base_url}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                    return {
                        "available": True,
                        "provider": "ollama",
                        "ollama_available": True,
                        "base_url": base_url,
                        "default_model": cfg["ollama_model"],
                        "models": models,
                        "message": "Local Ollama server connected.",
                    }
        except Exception:
            continue

    return {
        "available": True,
        "provider": "builtin",
        "ollama_available": False,
        "base_url": cfg["ollama_url"],
        "default_model": "splora360-seo-engine",
        "models": ["splora360-seo-engine"],
        "message": (
            "Using Splora360 Built-in SEO Engine (24/7 Cloud Ready, zero external dependencies). "
            "Optionally add a free Cloud LLM key (Groq / Gemini / OpenRouter) in Admin & Settings for generative LLM chat."
        ),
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
        select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id).limit(25)
    ).all()
    pages = db.scalars(
        select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id).limit(15)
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


def _run_builtin_seo_engine(db: Session, project: Project, user_prompt: str) -> str:
    """
    Deterministic SEO intelligence generator grounded strictly in the project's
    measured crawl pages, 47 audit rules, and TF-IDF keywords. Works 24/7 in cloud.
    """
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )
    if not latest:
        return (
            f"No completed crawl exists yet for **{project.name}** (`{project.base_url}`).\n\n"
            "Go to **Projects** or **Dashboard** and click **Run Site Crawl** first—once complete, "
            "I can generate a prioritized SEO roadmap, title/meta rewrites, and technical fixes from your real crawl data."
        )

    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
    issues = db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id)).all()
    keywords = db.scalars(
        select(Keyword).where(Keyword.project_id == project.id).order_by(Keyword.tf_idf_score.desc()).limit(25)
    ).all()

    q = user_prompt.lower()
    pillars = {
        "Technical": latest.technical_score or 0.0,
        "Content": latest.content_score or 0.0,
        "Performance": latest.performance_score or 0.0,
        "Links": latest.links_score or 0.0,
        "Indexability": latest.indexability_score or 0.0,
    }
    weakest = min(pillars.items(), key=lambda x: x[1])
    crit_count = sum(1 for i in issues if i.severity == "critical")
    warn_count = sum(1 for i in issues if i.severity == "warning")

    if any(k in q for k in ("title", "meta", "description", "rewrite", "ctr")):
        weak_meta = [
            p for p in pages
            if p.status_code < 400 and (
                not p.title or p.title_length < 30 or p.title_length > 60
                or not p.meta_description or p.meta_description_length < 70 or p.meta_description_length > 160
            )
        ][:8]
        lines = [
            f"### Title & Meta Description Audit — {project.domain}",
            f"Found **{len(weak_meta)}** priority pages (showing up to 8) needing title or meta optimization:\n",
        ]
        top_kws = [k.keyword for k in keywords[:3]]
        brand = project.name.strip() or project.domain
        for p in weak_meta:
            topic = p.h1_text or p.path.strip("/").replace("-", " ").title() or brand
            suggested_title = f"{topic[:42]} | {brand}"[:60]
            kw_phrase = ", ".join(top_kws[:2]) if top_kws else project.domain
            suggested_desc = f"Explore {topic.lower()} at {brand}. Measured insights and services focused on {kw_phrase}."[:155]
            lines.append(
                f"- **`{p.path}`** (Score: {p.page_score})\n"
                f"  - Current title ({p.title_length}ch): `{p.title or 'MISSING'}`\n"
                f"  - Current meta ({p.meta_description_length}ch): `{(p.meta_description or 'MISSING')[:90]}`\n"
                f"  - Suggested title ({len(suggested_title)}ch): **{suggested_title}**\n"
                f"  - Suggested meta ({len(suggested_desc)}ch): **{suggested_desc}**"
            )
        if not weak_meta:
            lines.append("All crawled 2xx/3xx pages already have titles (30–60 chars) and meta descriptions (70–160 chars).")
        return "\n".join(lines)

    if any(k in q for k in ("content", "keyword", "thin", "word", "h1", "gap")):
        thin_pages = [p for p in pages if p.status_code < 400 and p.word_count < 300][:6]
        no_h1 = [p for p in pages if p.status_code < 400 and p.h1_count == 0][:6]
        kw_missing_title = [k for k in keywords if not k.in_title][:8]
        lines = [
            f"### Content & Keyword Gap Analysis — {project.domain}",
            f"- **Content Pillar Score:** `{latest.content_score}/100` across `{len(pages)}` crawled pages",
            f"- **Thin pages (< 300 words):** `{len(thin_pages)}` | **Missing H1:** `{len(no_h1)}`\n",
        ]
        if no_h1:
            lines.append("**Pages Missing `<h1>`:**")
            for p in no_h1:
                lines.append(f"- `{p.path}` (title: `{p.title or 'None'}`)")
            lines.append("")
        if thin_pages:
            lines.append("**Thin Content Pages to Expand:**")
            for p in thin_pages:
                lines.append(f"- `{p.path}` — `{p.word_count}` words (target >= 300 words)")
            lines.append("")
        if kw_missing_title:
            lines.append("**High-TF-IDF Keywords Missing From `<title>` Tags:**")
            lines.append(", ".join(f"`{k.keyword}` ({k.tf_idf_score})" for k in kw_missing_title))
        return "\n".join(lines)

    if any(k in q for k in ("technical", "speed", "ttfb", "slow", "performance", "security", "broken", "404", "header")):
        broken = [p for p in pages if p.status_code >= 400][:8]
        slow = sorted([p for p in pages if (p.response_time_ms or 0) > 2000], key=lambda x: x.response_time_ms or 0, reverse=True)[:6]
        no_comp = [p for p in pages if not p.has_compression][:5]
        sec_counts = Counter(i.rule_id for i in issues if i.category == "technical")
        lines = [
            f"### Technical & Performance Remediation — {project.domain}",
            f"- **Technical Score:** `{latest.technical_score}/100` | **Performance Score:** `{latest.performance_score}/100`",
            f"- **4xx/5xx Error URLs:** `{len(broken)}` | **Slow Pages (> 2000 ms):** `{len(slow)}` | **Uncompressed Responses:** `{len(no_comp)}`\n",
        ]
        if broken:
            lines.append("**Broken Pages to Fix / Redirect (301):**")
            for p in broken:
                lines.append(f"- HTTP `{p.status_code}` -> `{p.final_url}`")
            lines.append("")
        if slow:
            lines.append("**Slowest Pages (TTFB / Total Response):**")
            for p in slow:
                lines.append(f"- `{p.path}` — Total `{p.response_time_ms} ms` (TTFB `{p.ttfb_ms} ms`)")
            lines.append("")
        if sec_counts:
            lines.append("**Top Technical Rule Triggers:**")
            for rid, cnt in sec_counts.most_common(5):
                lines.append(f"- `{rid}` triggered on `{cnt}` page(s)")
        return "\n".join(lines)

    # Default: Executive Full Audit Action Plan
    rule_counts = Counter((i.severity, i.rule_id, i.title, i.recommendation) for i in issues)
    lowest_pages = sorted([p for p in pages if p.page_score is not None], key=lambda x: x.page_score or 100)[:5]
    lines = [
        f"### Executive SEO Action Plan — {project.name} (`{project.domain}`)",
        f"- **Overall Splora Score:** `{latest.overall_score}/100` across `{len(pages)}` crawled pages",
        f"- **Weakest Pillar:** **{weakest[0]} (`{weakest[1]}/100`)**",
        f"- **Total Findings:** `{crit_count}` Critical · `{warn_count}` Warnings · `{len(issues) - crit_count - warn_count}` Info\n",
        "**Top High-Impact Rules to Fix First:**",
    ]
    for (sev, rid, title, rec), cnt in rule_counts.most_common(6):
        lines.append(f"1. **[{sev.upper()}] `{rid}` — {title}** (`{cnt}` occurrences)\n   - *Action:* {rec}")

    if lowest_pages:
        lines.append("\n**Lowest-Scoring Pages to Inspect:**")
        for p in lowest_pages:
            lines.append(f"- `{p.path}` — Score `{p.page_score}/100` (HTTP `{p.status_code}`, `{p.images_missing_alt}` missing alt, `{p.response_time_ms} ms`)")

    lines.append("\n*Ask about **titles/metas**, **slow pages**, **broken links**, or **keywords** for a deeper drill-down.*")
    return "\n".join(lines)


def run_ollama_prompt(
    db: Session,
    project: Project,
    user_prompt: str,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    status = check_ollama_status(db)
    provider = status["provider"]
    context = _build_project_context(db, project)
    system_prompt = (
        "You are Splora360's senior technical SEO engineer. "
        "Base your recommendations strictly on the measured crawl context below. "
        "Do NOT fabricate search volume, domain authority, or metrics not present in the context.\n\n"
        f"MEASURED PROJECT DATA:\n{context}"
    )

    if provider == "cloud_llm":
        cfg = _get_ai_config(db)
        chosen_model = model or cfg["llm_model"] or status["default_model"]
        base_llm = cfg["llm_url"].rstrip("/")
        if base_llm.endswith("/chat/completions"):
            endpoint = base_llm
        elif base_llm == "https://generativelanguage.googleapis.com/v1beta":
            endpoint = f"{base_llm}/openai/chat/completions"
        elif base_llm == "https://generativelanguage.googleapis.com":
            endpoint = f"{base_llm}/v1beta/openai/chat/completions"
        else:
            endpoint = f"{base_llm}/chat/completions"
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {cfg['llm_key']}"},
                    json={
                        "model": chosen_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = data["choices"][0]["message"]["content"]
                    return {"available": True, "provider": "cloud_llm", "model": chosen_model, "response": text, "error": None}
                return {
                    "available": True,
                    "provider": "cloud_llm",
                    "model": chosen_model,
                    "response": None,
                    "error": f"Cloud LLM ({endpoint}, model={chosen_model}) returned HTTP {resp.status_code}: {resp.text[:300]}",
                }
        except Exception as exc:
            return {"available": True, "provider": "cloud_llm", "model": chosen_model, "response": None, "error": str(exc)}

    if provider == "ollama":
        chosen_model = model or (status["models"][0] if status["models"] else status["default_model"])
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
                if resp.status_code == 200:
                    data = resp.json()
                    text = data.get("message", {}).get("content") or data.get("response") or ""
                    return {"available": True, "provider": "ollama", "model": chosen_model, "response": text, "error": None}
        except Exception:
            pass

    # Fallback / Default 24/7 Cloud Built-in SEO Engine
    text = _run_builtin_seo_engine(db, project, user_prompt)
    return {
        "available": True,
        "provider": "builtin",
        "model": "splora360-seo-engine",
        "response": text,
        "error": None,
    }
