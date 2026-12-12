import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import CrawlJob, Project
from app.services.crawler.runner import launch_crawl_job_async


def _scheduler_loop(stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        db = SessionLocal()
        try:
            now = datetime.now(timezone.utc)
            projects = db.scalars(
                select(Project).where(Project.auto_crawl_frequency.in_(["daily", "weekly"]))
            ).all()
            for proj in projects:
                interval = timedelta(days=1 if proj.auto_crawl_frequency == "daily" else 7)
                latest = db.scalar(
                    select(CrawlJob)
                    .where(CrawlJob.project_id == proj.id)
                    .order_by(CrawlJob.created_at.desc())
                    .limit(1)
                )
                if latest and latest.status in ("queued", "running"):
                    continue
                last_time = latest.created_at if latest else proj.created_at
                if last_time.tzinfo is None:
                    last_time = last_time.replace(tzinfo=timezone.utc)
                if now - last_time >= interval:
                    job = CrawlJob(
                        project_id=proj.id,
                        status="queued",
                        engine="playwright" if proj.use_playwright else "httpx_bs4",
                        pages_discovered=0,
                        pages_crawled=0,
                    )
                    db.add(job)
                    db.commit()
                    db.refresh(job)
                    launch_crawl_job_async(job.id)
        except Exception:
            pass
        finally:
            db.close()

        stop_event.wait(600)


_stop_event = threading.Event()


def start_crawl_scheduler() -> None:
    thread = threading.Thread(target=_scheduler_loop, args=(_stop_event,), daemon=True)
    thread.start()


def stop_crawl_scheduler() -> None:
    _stop_event.set()
