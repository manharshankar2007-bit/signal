from __future__ import annotations

import fcntl
import logging
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.database.session import SessionLocal
from app.models import Source
from app.collectors.worker import CollectionWorkerBusy, run_collection
from app.services.daily_edition import daily_reset

logger = logging.getLogger("signal.scheduler")
_scheduler: BackgroundScheduler | None = None
_scheduler_lock_file = None


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def due_source_slugs(db: Session, now: datetime | None = None) -> list[str]:
    now_utc = _utc(now or datetime.now(timezone.utc))
    due: list[str] = []
    for source in db.query(Source).filter(Source.enabled.is_(True)).order_by(Source.slug).all():
        last = _utc(source.last_collected_at)
        interval = max(15, int(source.collection_interval_minutes or settings.collect_interval_minutes))
        if last is None or now_utc - last >= timedelta(minutes=interval):
            due.append(source.slug)
    return due


def next_source_collection(source: Source, now: datetime | None = None) -> datetime:
    now_utc = _utc(now or datetime.now(timezone.utc))
    last = _utc(source.last_collected_at)
    if last is None:
        return now_utc
    interval = max(15, int(source.collection_interval_minutes or settings.collect_interval_minutes))
    return last + timedelta(minutes=interval)


def collection_dispatch_job() -> dict:
    db = SessionLocal()
    try:
        slugs = due_source_slugs(db)
        if not slugs:
            return {"due": 0, "saved": 0}
        result = run_collection(db, slugs=slugs)
        logger.info("Scheduled collection completed for %d due sources", len(slugs))
        return result
    except CollectionWorkerBusy:
        logger.info("Scheduled collection deferred because another collection run is active")
        return {"busy": True}
    except Exception:
        logger.exception("Scheduled collection failed")
        return {"error": True}
    finally:
        db.close()


def daily_refresh_job() -> dict:
    db = SessionLocal()
    try:
        result = daily_reset(db)
        logger.info("Daily no-AI refresh completed: %s", result)
        return result
    except Exception:
        logger.exception("Daily no-AI refresh failed")
        return {"error": True, "ai_used": False}
    finally:
        db.close()


def scheduler_status() -> dict:
    if not _scheduler or not _scheduler.running:
        return {"running": False, "timezone": settings.scheduler_timezone, "jobs": []}
    jobs = []
    for job in _scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger),
            "max_instances": job.max_instances,
            "coalesce": job.coalesce,
        })
    return {"running": True, "timezone": settings.scheduler_timezone, "jobs": jobs}


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler, _scheduler_lock_file
    if _scheduler and _scheduler.running:
        return _scheduler
    lock_path = Path(tempfile.gettempdir()) / "signal-scheduler.lock"
    _scheduler_lock_file = lock_path.open("a+")
    try:
        fcntl.flock(_scheduler_lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.warning("Scheduler lock is held by another SIGNAL process; this process will not start duplicate jobs")
        _scheduler_lock_file.close()
        _scheduler_lock_file = None
        return None

    zone = ZoneInfo(settings.scheduler_timezone)
    jobstores = {"default": SQLAlchemyJobStore(url=settings.database_url, tablename="apscheduler_jobs")}
    _scheduler = BackgroundScheduler(jobstores=jobstores, timezone=zone)
    tick = max(1, int(settings.scheduler_source_tick_minutes))
    _scheduler.add_job(
        collection_dispatch_job,
        "interval",
        minutes=tick,
        id="collection-dispatch",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
        next_run_time=datetime.now(zone) + timedelta(seconds=10),
    )
    for old_job_id in ("ai-processing", "daily-briefing", "daily-briefing-retry"):
        if _scheduler.get_job(old_job_id):
            _scheduler.remove_job(old_job_id)
    _scheduler.add_job(
        daily_refresh_job,
        "cron",
        hour=0,
        minute=5,
        timezone=zone,
        id="daily-refresh",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=86400,
    )
    _scheduler.add_job(
        collection_dispatch_job,
        "date",
        run_date=datetime.now(zone) + timedelta(seconds=2),
        id=f"collection-catchup-{uuid.uuid4().hex}",
        misfire_grace_time=3600,
    )
    _scheduler.start()
    logger.info(
        "Persistent SIGNAL scheduler started: source tick=%s min, deterministic daily refresh=00:05 %s",
        tick, settings.scheduler_timezone,
    )
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler, _scheduler_lock_file
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None
    if _scheduler_lock_file:
        try:
            fcntl.flock(_scheduler_lock_file.fileno(), fcntl.LOCK_UN)
        finally:
            _scheduler_lock_file.close()
            _scheduler_lock_file = None
