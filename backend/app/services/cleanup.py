"""Retention and recovery. Files go after RETENTION_HOURS; anonymous measurements stay."""

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Document, Run, utcnow
from app.storage import Storage

log = logging.getLogger("pdfbench.cleanup")
HEARTBEAT_LOST = timedelta(minutes=3)


def purge_document(db: Session, storage: Storage, document: Document) -> None:
    """Delete the PDF, its reference and every output, and wipe what could identify it."""
    storage.delete_prefix(f"documents/{document.id}")
    for run in document.runs:
        storage.delete_prefix(f"runs/{run.id}")
        run.client_hash = None
        for result in run.results:
            result.artifacts = []
    document.filename = "deleted.pdf"
    document.info = {}
    document.files_deleted = True
    db.commit()


def purge_expired(db: Session, storage: Storage) -> int:
    before = utcnow() - timedelta(hours=get_settings().retention_hours)
    expired = db.scalars(
        select(Document).where(Document.files_deleted.is_(False), Document.created_at < before)
    ).all()
    count = 0
    for document in expired:
        if any(run.status in ("queued", "running") for run in document.runs):
            continue
        purge_document(db, storage, document)
        count += 1
    return count


def finish_run(run: Run, status: str, error: str | None = None) -> None:
    run.status = status
    run.error = error
    run.finished_at = utcnow()
    for result in run.results:
        if result.status in ("pending", "running"):
            # Only a model that was at work can have failed. The rest never had a chance.
            at_fault = status == "failed" and result.status == "running"
            result.status = "failed" if at_fault else "cancelled"
            result.phase = None
            result.error = result.error or error


def fail_abandoned_runs(db: Session, worker: str) -> int:
    """Called when a worker starts. It runs one benchmark at a time, so one that is still marked
    as running belongs to a process that died."""
    runs = db.scalars(select(Run).where(Run.worker == worker, Run.status == "running")).all()
    for run in runs:
        finish_run(run, "failed", "The worker stopped before the benchmark finished.")
    db.commit()
    return len(runs)


def fail_lost_runs(db: Session) -> int:
    now = utcnow()
    queued_limit = timedelta(minutes=get_settings().queue_timeout_minutes)
    count = 0
    for run in db.scalars(select(Run).where(Run.status.in_(("queued", "running")))):
        if run.status == "running" and now - (run.heartbeat_at or run.created_at) > HEARTBEAT_LOST:
            finish_run(run, "failed", "The worker stopped before the benchmark finished.")
        elif run.status == "queued" and now - run.created_at > queued_limit:
            finish_run(run, "failed", "The benchmark waited too long for a worker.")
        else:
            continue
        count += 1
    db.commit()
    return count

