from pydantic import BaseModel
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.core.database import get_db
from app.models import Project
from app.services.gsc import (
    build_gsc_auth_url,
    get_gsc_summary,
    import_gsc_csv,
    sync_gsc_api_with_token,
)

router = APIRouter(tags=["Google Search Console"])


class GSCSyncRequest(BaseModel):
    site_url: str
    access_token: str
    start_date: str
    end_date: str


@router.get("/projects/{project_id}/gsc/summary")
def gsc_summary(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return get_gsc_summary(db, project.id)


@router.post("/projects/{project_id}/gsc/import-csv")
async def gsc_import_csv(
    file: UploadFile = File(...),
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        count = import_gsc_csv(db, project.id, content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"imported": count}


@router.get("/projects/{project_id}/gsc/auth-url")
def gsc_auth_url(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return build_gsc_auth_url(db, state=str(project.id))


@router.post("/projects/{project_id}/gsc/sync")
def gsc_sync(
    payload: GSCSyncRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    try:
        count = sync_gsc_api_with_token(
            db=db,
            project_id=project.id,
            site_url=payload.site_url,
            access_token=payload.access_token,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"synced": count}
