"""One background worker for pipeline work. Progress lives in the database so the UI can poll it."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from sqlmodel import select

from datalab.core.db import session
from datalab.core.models import Job, now

log = logging.getLogger(__name__)
_worker = ThreadPoolExecutor(1, thread_name_prefix="datalab-job")
Progress = Callable[[int, int, str], None]


def _update(job_id: int, **values) -> None:
    with session() as db:
        job = db.get(Job, job_id)
        for key, value in values.items():
            setattr(job, key, value)
        db.add(job)
        db.commit()


def _execute(job_id: int, work: Callable[[Progress], dict]) -> None:
    _update(job_id, status="running")
    try:
        result = work(lambda done, total, msg: _update(job_id, progress=done, total=total, message=msg))
        _update(job_id, status="done", result=result or {}, finished_at=now())
    except Exception as exc:
        log.exception("job %s failed", job_id)
        _update(job_id, status="failed", error=str(exc) or type(exc).__name__, finished_at=now())


def submit(kind: str, dataset_id: int | None, work: Callable[[Progress], dict]) -> Job:
    with session() as db:
        job = Job(kind=kind, dataset_id=dataset_id)
        db.add(job)
        db.commit()
    _worker.submit(_execute, job.id, work)
    return job


def recover() -> None:
    """Called on startup: whatever was running died with the previous process."""
    with session() as db:
        for job in db.exec(select(Job).where(Job.status.in_(["queued", "running"]))):
            job.status, job.error, job.finished_at = "failed", "The backend was restarted", now()
            db.add(job)
        db.commit()
