from __future__ import annotations

import fcntl
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.collectors.pipeline import CollectionPipeline

_lock = threading.Lock()
_state: dict = {"running": False, "started_at": None, "finished_at": None, "last_result": None}
_lock_filename = "signal-collection-worker-test.lock" if os.environ.get("SIGNAL_ENV") == "test" else "signal-collection-worker.lock"
_lock_path = Path(tempfile.gettempdir()) / _lock_filename


class CollectionWorkerBusy(RuntimeError):
    pass


def run_collection(db: Session, slugs: list[str] | None = None) -> dict:
    if not _lock.acquire(blocking=False):
        raise CollectionWorkerBusy("A collection run is already active")
    handle = _lock_path.open("a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        _lock.release()
        raise CollectionWorkerBusy("A collection run is already active in another process") from exc
    _state.update(running=True, started_at=datetime.now(timezone.utc).isoformat())
    try:
        result = CollectionPipeline(db).run(slugs=slugs)
        _state["last_result"] = result
        return result
    finally:
        _state.update(running=False, finished_at=datetime.now(timezone.utc).isoformat())
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
        _lock.release()


def collection_worker_status() -> dict:
    return {**_state, "running": _lock.locked(), "last_run": _state.get("finished_at")}
