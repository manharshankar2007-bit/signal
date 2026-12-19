from __future__ import annotations

import fcntl
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.engine import IntelligenceEngine
from app.models import Article, UserPreference

_lock = threading.Lock()
_state: dict = {"running": False, "started_at": None, "finished_at": None, "last_result": None}
_lock_filename = "signal-ai-worker-test.lock" if os.environ.get("SIGNAL_ENV") == "test" else "signal-ai-worker.lock"
_lock_path = Path(tempfile.gettempdir()) / _lock_filename


class AIWorkerBusy(RuntimeError):
    pass


def _acquire_worker_lock():
    if not _lock.acquire(blocking=False):
        raise AIWorkerBusy("The sequential AI worker is already running")
    handle = _lock_path.open("a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        _lock.release()
        raise AIWorkerBusy("The sequential AI worker is already running in another process") from exc
    return handle


def _release_worker_lock(handle) -> None:
    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    handle.close()
    _lock.release()


def _worker_is_running() -> bool:
    if _lock.locked():
        return True
    handle = _lock_path.open("a+")
    try:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return False
    finally:
        handle.close()


def is_ai_paused(db: Session) -> bool:
    preference = db.query(UserPreference).filter(UserPreference.key == "ai_processing_paused").first()
    return bool(preference.value) if preference else False


def set_ai_paused(db: Session, paused: bool) -> None:
    preference = db.query(UserPreference).filter(UserPreference.key == "ai_processing_paused").first()
    if preference is None:
        preference = UserPreference(key="ai_processing_paused", value=paused)
        db.add(preference)
    else:
        preference.value = paused
    db.commit()


def run_ai_batch(
    db: Session,
    limit: int,
    retry_heuristic: bool = True,
    *,
    scheduled: bool = False,
    failed_only: bool = False,
    force_failed_retry: bool = False,
) -> dict:
    if scheduled and is_ai_paused(db):
        return {"paused": True, "busy": False, "processed": 0, "failed": 0}
    handle = _acquire_worker_lock()
    _state.update(running=True, started_at=datetime.now(timezone.utc).isoformat())
    try:
        if failed_only and force_failed_retry:
            db.query(Article).filter(Article.processing_status == "ai_failed").update(
                {Article.ai_retry_at: None}, synchronize_session=False
            )
            db.commit()
        result = IntelligenceEngine(db).process_pending(
            limit=limit,
            retry_heuristic=retry_heuristic,
            failed_only=failed_only,
        )
        _state["last_result"] = result
        return result
    finally:
        _state.update(running=False, finished_at=datetime.now(timezone.utc).isoformat())
        _release_worker_lock(handle)


def run_briefing(db: Session):
    """Generate a briefing only when the single local inference worker is idle."""
    try:
        handle = _acquire_worker_lock()
    except AIWorkerBusy:
        return None
    _state.update(running=True, started_at=datetime.now(timezone.utc).isoformat())
    try:
        result = IntelligenceEngine(db).generate_briefing()
        _state["last_result"] = {"briefing_generated": True}
        return result
    finally:
        _state.update(running=False, finished_at=datetime.now(timezone.utc).isoformat())
        _release_worker_lock(handle)


def ai_worker_status(db: Session) -> dict:
    counts = dict(
        db.query(Article.processing_status, func.count(Article.id))
        .group_by(Article.processing_status)
        .all()
    )
    return {
        "running": _worker_is_running(),
        "paused": is_ai_paused(db),
        "started_at": _state["started_at"],
        "finished_at": _state["finished_at"],
        "last_result": _state["last_result"],
        "total": sum(counts.values()),
        "analysed": counts.get("analysed", 0),
        "pending": counts.get("collected", 0),
        "failed": counts.get("ai_failed", 0),
        "heuristic": counts.get("heuristic", 0),
    }
