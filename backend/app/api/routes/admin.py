from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.models import AuditLog, CrawlJob, CrawledPage, Project, SystemSetting, User
from app.schemas import AdminUserUpdate, AuditLogOut, SettingUpdateItem, UserOut

router = APIRouter(prefix="/admin", tags=["Admin & Settings"])


@router.get("/stats")
def get_admin_stats(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    return {
        "total_users": db.scalar(select(func.count(User.id))) or 0,
        "total_projects": db.scalar(select(func.count(Project.id))) or 0,
        "total_crawls": db.scalar(select(func.count(CrawlJob.id))) or 0,
        "total_pages_crawled": db.scalar(select(func.count(CrawledPage.id))) or 0,
        "active_crawls": db.scalar(
            select(func.count(CrawlJob.id)).where(CrawlJob.status.in_(["queued", "running"]))
        ) or 0,
    }


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    users = db.scalars(select(User).order_by(User.id.asc())).all()
    return [UserOut.model_validate(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user_admin(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account.")

    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active

    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit_log(db, admin.id, "admin.update_user", "user", str(user.id))
    return UserOut.model_validate(user)


@router.get("/settings")
def get_settings_list(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    env = get_settings()
    defaults = [
        {"key": "LLM_API_URL", "value": env.LLM_API_URL, "is_secret": False},
        {"key": "LLM_API_KEY", "value": env.LLM_API_KEY, "is_secret": True},
        {"key": "LLM_MODEL", "value": env.LLM_MODEL, "is_secret": False},
        {"key": "OLLAMA_BASE_URL", "value": env.OLLAMA_BASE_URL, "is_secret": False},
        {"key": "OLLAMA_DEFAULT_MODEL", "value": env.OLLAMA_DEFAULT_MODEL, "is_secret": False},
        {"key": "GSC_CLIENT_ID", "value": env.GSC_CLIENT_ID, "is_secret": False},
        {"key": "GSC_CLIENT_SECRET", "value": env.GSC_CLIENT_SECRET, "is_secret": True},
        {"key": "GSC_REDIRECT_URI", "value": env.GSC_REDIRECT_URI, "is_secret": False},
    ]
    stored = {s.key: s for s in db.scalars(select(SystemSetting)).all()}
    result = []
    for item in defaults:
        row = stored.get(item["key"])
        val = row.value if row else item["value"]
        is_secret = row.is_secret if row else item["is_secret"]
        result.append(
            {
                "key": item["key"],
                "value": "••••••••" if (is_secret and val) else val,
                "is_set": bool(val),
                "is_secret": is_secret,
            }
        )
    return result


@router.put("/settings")
def upsert_settings(
    items: list[SettingUpdateItem],
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    for item in items:
        if item.value == "••••••••":
            continue
        existing = db.get(SystemSetting, item.key)
        if existing:
            existing.value = item.value
            existing.is_secret = item.is_secret
        else:
            db.add(SystemSetting(key=item.key, value=item.value, is_secret=item.is_secret))
    db.commit()
    record_audit_log(db, admin.id, "admin.update_settings", "system_settings")
    return {"updated": len(items)}


@router.get("/audit-logs", response_model=list[AuditLogOut])
def get_audit_logs(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    logs = db.scalars(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(100)).all()
    return [AuditLogOut.model_validate(l) for l in logs]
