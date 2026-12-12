from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.core.database import get_db
from app.models import Project
from app.services.reports import generate_csv_report, generate_pdf_report, generate_xlsx_report

router = APIRouter(tags=["Reports"])


@router.get("/projects/{project_id}/reports/pdf")
def download_pdf_report(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    content, filename = generate_pdf_report(db, project)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/projects/{project_id}/reports/xlsx")
def download_xlsx_report(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    content, filename = generate_xlsx_report(db, project)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/projects/{project_id}/reports/csv")
def download_csv_report(
    dataset: str = Query(default="issues", pattern="^(issues|pages|keywords)$"),
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    content, filename = generate_csv_report(db, project, dataset=dataset)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
