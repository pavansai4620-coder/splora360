import csv
import io
from typing import Any, Dict, List
from urllib.parse import urlencode

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import GSCMetric, SystemSetting


def _parse_float(val: str) -> float:
    cleaned = (val or "0").strip().replace("%", "").replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _parse_int(val: str) -> int:
    cleaned = (val or "0").strip().replace(",", "")
    try:
        return int(float(cleaned))
    except ValueError:
        return 0


def import_gsc_csv(db: Session, project_id: int, csv_bytes: bytes) -> int:
    """
    Import authentic Google Search Console Performance CSV exports
    (Queries.csv, Pages.csv, or combined Search Analytics exports).
    """
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing headers.")

    fields = {f.strip().lower(): f for f in reader.fieldnames}
    query_col = fields.get("query") or fields.get("top queries") or fields.get("keyword")
    page_col = fields.get("page") or fields.get("top pages") or fields.get("url")
    date_col = fields.get("date")
    clicks_col = fields.get("clicks")
    impr_col = fields.get("impressions")
    ctr_col = fields.get("ctr")
    pos_col = fields.get("position")

    if not clicks_col or not impr_col:
        raise ValueError("GSC CSV must contain 'Clicks' and 'Impressions' columns.")

    inserted = 0
    for row in reader:
        clicks = _parse_int(row.get(clicks_col, "0"))
        impressions = _parse_int(row.get(impr_col, "0"))
        ctr_raw = row.get(ctr_col, "0") if ctr_col else "0"
        ctr = _parse_float(ctr_raw)
        if "%" not in str(ctr_raw) and ctr <= 1.0 and impressions > 0:
            ctr = round(ctr * 100.0, 2)
        pos = _parse_float(row.get(pos_col, "0")) if pos_col else 0.0

        db.add(
            GSCMetric(
                project_id=project_id,
                date=(row.get(date_col) or "").strip()[:20] if date_col else None,
                query=(row.get(query_col) or "").strip()[:512] if query_col else None,
                page=(row.get(page_col) or "").strip()[:1024] if page_col else None,
                clicks=clicks,
                impressions=impressions,
                ctr=round(ctr, 2),
                position=round(pos, 2),
                source="csv_import",
            )
        )
        inserted += 1
        if inserted >= 5000:
            break

    db.commit()
    return inserted


def get_gsc_summary(db: Session, project_id: int) -> Dict[str, Any]:
    rows = db.scalars(select(GSCMetric).where(GSCMetric.project_id == project_id)).all()
    if not rows:
        return {
            "has_data": False,
            "total_clicks": None,
            "total_impressions": None,
            "avg_ctr": None,
            "avg_position": None,
            "top_queries": [],
            "top_pages": [],
            "daily_series": [],
        }

    total_clicks = sum(r.clicks for r in rows)
    total_impressions = sum(r.impressions for r in rows)
    avg_ctr = round((total_clicks / total_impressions) * 100.0, 2) if total_impressions > 0 else 0.0
    pos_vals = [r.position for r in rows if r.position > 0]
    avg_position = round(sum(pos_vals) / len(pos_vals), 2) if pos_vals else 0.0

    top_queries = sorted([r for r in rows if r.query], key=lambda x: x.clicks, reverse=True)[:25]
    top_pages = sorted([r for r in rows if r.page], key=lambda x: x.clicks, reverse=True)[:25]

    daily_map: dict[str, dict[str, int]] = {}
    for r in rows:
        if r.date:
            bucket = daily_map.setdefault(r.date, {"clicks": 0, "impressions": 0})
            bucket["clicks"] += r.clicks
            bucket["impressions"] += r.impressions

    daily_series = [
        {"date": d, "clicks": vals["clicks"], "impressions": vals["impressions"]}
        for d, vals in sorted(daily_map.items())
    ]

    return {
        "has_data": True,
        "row_count": len(rows),
        "total_clicks": total_clicks,
        "total_impressions": total_impressions,
        "avg_ctr": avg_ctr,
        "avg_position": avg_position,
        "top_queries": top_queries,
        "top_pages": top_pages,
        "daily_series": daily_series,
    }


def get_gsc_oauth_config(db: Session) -> Dict[str, str]:
    settings = get_settings()
    cid = db.get(SystemSetting, "GSC_CLIENT_ID")
    csec = db.get(SystemSetting, "GSC_CLIENT_SECRET")
    redir = db.get(SystemSetting, "GSC_REDIRECT_URI")
    return {
        "client_id": (cid.value if cid and cid.value else settings.GSC_CLIENT_ID),
        "client_secret": (csec.value if csec and csec.value else settings.GSC_CLIENT_SECRET),
        "redirect_uri": (redir.value if redir and redir.value else settings.GSC_REDIRECT_URI),
    }


def build_gsc_auth_url(db: Session, state: str = "splora360") -> Dict[str, Any]:
    cfg = get_gsc_oauth_config(db)
    if not cfg["client_id"]:
        return {
            "configured": False,
            "auth_url": None,
            "message": "Google Search Console OAuth is not configured. Set GSC_CLIENT_ID and GSC_CLIENT_SECRET in Admin Settings or .env, or use GSC CSV Import.",
        }
    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/webmasters.readonly",
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return {
        "configured": True,
        "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}",
    }


def sync_gsc_api_with_token(
    db: Session,
    project_id: int,
    site_url: str,
    access_token: str,
    start_date: str,
    end_date: str,
) -> int:
    """Query the free Google Search Console Search Analytics API with user's OAuth token."""
    endpoint = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{site_url}/searchAnalytics/query"
    payload = {
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": ["query", "page", "date"],
        "rowLimit": 500,
    }
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"GSC API error ({resp.status_code}): {resp.text[:400]}")
        data = resp.json()

    rows = data.get("rows", [])
    db.execute(delete(GSCMetric).where(GSCMetric.project_id == project_id, GSCMetric.source == "gsc_api"))
    inserted = 0
    for row in rows:
        keys = row.get("keys", [])
        db.add(
            GSCMetric(
                project_id=project_id,
                query=keys[0] if len(keys) > 0 else None,
                page=keys[1] if len(keys) > 1 else None,
                date=keys[2] if len(keys) > 2 else None,
                clicks=int(row.get("clicks", 0)),
                impressions=int(row.get("impressions", 0)),
                ctr=round(float(row.get("ctr", 0.0)) * 100.0, 2),
                position=round(float(row.get("position", 0.0)), 2),
                source="gsc_api",
            )
        )
        inserted += 1
    db.commit()
    return inserted
