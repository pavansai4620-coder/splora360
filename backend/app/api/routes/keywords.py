from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.core.database import get_db
from app.models import Keyword, Project
from app.schemas import KeywordDiscoverRequest, KeywordOut
from app.services.keywords import discover_project_keywords

router = APIRouter(tags=["Keywords"])


@router.get("/projects/{project_id}/keywords", response_model=list[KeywordOut])
def list_keywords(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    kws = db.scalars(
        select(Keyword)
        .where(Keyword.project_id == project.id)
        .order_by(Keyword.tf_idf_score.desc().nulls_last(), Keyword.frequency.desc())
    ).all()
    return [KeywordOut.model_validate(k) for k in kws]


@router.post("/projects/{project_id}/keywords/discover", response_model=list[KeywordOut])
def discover_keywords(
    payload: KeywordDiscoverRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    kws = discover_project_keywords(
        db=db,
        project_id=project.id,
        seed_keywords=payload.seed_keywords,
        include_autocomplete=payload.include_autocomplete,
    )
    return [KeywordOut.model_validate(k) for k in kws]


@router.delete("/projects/{project_id}/keywords/{kw_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_keyword(
    kw_id: int,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    kw = db.scalar(select(Keyword).where(Keyword.id == kw_id, Keyword.project_id == project.id))
    if not kw:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Keyword not found.")
    db.delete(kw)
    db.commit()
