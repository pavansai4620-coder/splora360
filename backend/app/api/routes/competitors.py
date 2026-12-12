from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.core.database import get_db
from app.core.ssrf import SSRFError
from app.models import CompetitorAnalysis, Project
from app.schemas import CompetitorCreate, CompetitorOut
from app.services.competitors import analyze_competitor

router = APIRouter(tags=["Competitors"])


@router.get("/projects/{project_id}/competitors", response_model=list[CompetitorOut])
def list_competitors(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(CompetitorAnalysis)
        .where(CompetitorAnalysis.project_id == project.id)
        .order_by(desc(CompetitorAnalysis.created_at))
    ).all()
    return [CompetitorOut.model_validate(r) for r in rows]


@router.post("/projects/{project_id}/competitors", response_model=CompetitorOut, status_code=status.HTTP_201_CREATED)
def add_competitor(
    payload: CompetitorCreate,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    try:
        record = analyze_competitor(
            db=db,
            project_id=project.id,
            competitor_url=payload.competitor_url,
            max_pages=payload.max_pages,
        )
    except SSRFError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return CompetitorOut.model_validate(record)


@router.delete("/projects/{project_id}/competitors/{comp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_competitor(
    comp_id: int,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(CompetitorAnalysis).where(
            CompetitorAnalysis.id == comp_id, CompetitorAnalysis.project_id == project.id
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor analysis not found.")
    db.delete(row)
    db.commit()
