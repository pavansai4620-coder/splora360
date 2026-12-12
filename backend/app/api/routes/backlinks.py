from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.core.database import get_db
from app.models import BacklinkRecord, Project
from app.schemas import BacklinkOut
from app.services.backlinks import build_internal_link_graph, import_backlinks_csv

router = APIRouter(tags=["Backlinks"])


@router.get("/projects/{project_id}/backlinks")
def list_backlinks(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(BacklinkRecord)
        .where(BacklinkRecord.project_id == project.id)
        .order_by(desc(BacklinkRecord.created_at))
        .limit(500)
    ).all()
    unique_domains = len({r.source_domain for r in rows})
    nofollow_count = sum(1 for r in rows if r.is_nofollow)
    return {
        "provenance": "partial_import" if rows else "unavailable",
        "notice": (
            "External backlink metrics reflect user-imported datasets (e.g., GSC Links CSV). "
            "Global third-party domain authority & full web backlink index are marked N/A."
        ),
        "total_imported": len(rows),
        "referring_domains": unique_domains if rows else None,
        "nofollow_count": nofollow_count if rows else None,
        "records": [BacklinkOut.model_validate(r) for r in rows],
    }


@router.get("/projects/{project_id}/backlinks/internal-graph")
def get_internal_graph(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    return build_internal_link_graph(db, project.id)


@router.post("/projects/{project_id}/backlinks/import")
async def upload_backlinks_csv(
    file: UploadFile = File(...),
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        count = import_backlinks_csv(db, project.id, content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"imported": count}
