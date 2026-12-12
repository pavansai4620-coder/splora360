from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.database import get_db
from app.models import Project, User
from app.schemas import AIAnalyzeRequest, AIChatRequest
from app.services.ai_assistant import check_ollama_status, run_ollama_prompt

router = APIRouter(tags=["AI SEO Assistant"])

FOCUS_PROMPTS = {
    "full_audit": "Provide an executive prioritized SEO action plan (Quick Wins, Technical Fixes, Content Improvements) grounded strictly in this project's measured audit findings.",
    "meta_rewrites": "Review the crawled page titles and meta descriptions, identify weak or missing ones, and suggest improved 50-60 char titles and 130-155 char meta descriptions.",
    "content_gaps": "Analyze the crawled pages' word counts, H1s, and extracted keywords, and suggest concrete topical improvements.",
    "technical_fixes": "Summarize the highest-impact technical, security, performance, and indexability issues and provide exact developer remediation steps.",
}


@router.get("/ai/status")
def ai_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return check_ollama_status(db)


@router.post("/projects/{project_id}/ai/analyze")
def ai_analyze_project(
    payload: AIAnalyzeRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    prompt = FOCUS_PROMPTS.get(payload.focus, FOCUS_PROMPTS["full_audit"])
    return run_ollama_prompt(db, project, prompt, model=payload.model)


@router.post("/projects/{project_id}/ai/chat")
def ai_chat(
    payload: AIChatRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return run_ollama_prompt(db, project, payload.prompt, model=payload.model)
