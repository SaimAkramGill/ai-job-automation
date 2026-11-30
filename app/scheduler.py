"""Daily source sync worker. Run as a separate container/process."""
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select

from app.database import SessionLocal
from app.models import JobSource
from app.job_sources import _sync_source

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jobpilot.scheduler")


def sync_enabled_sources() -> None:
    with SessionLocal() as db:
        source_ids = list(db.scalars(select(JobSource.id).where(JobSource.enabled.is_(True))))
    for source_id in source_ids:
        with SessionLocal() as db:
            source = db.get(JobSource, source_id)
            if source is None:
                continue
            try:
                _sync_source(db, source)
            except Exception:
                logger.exception("Daily sync failed for source %s", source_id)


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(sync_enabled_sources, "cron", hour=3, minute=0, id="daily-source-sync",
                      max_instances=1, coalesce=True, misfire_grace_time=3600)
    scheduler.start()
