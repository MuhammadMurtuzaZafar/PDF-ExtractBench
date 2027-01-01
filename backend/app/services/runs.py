from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Document, Result, Run
from app.evaluation import UNAVAILABLE, reference_applies
from app.schemas import DocumentOut, ResultOut, RunOut
from app.services.catalog import model_name

ACTIVE = ("queued", "running")


def document_out(document: Document) -> DocumentOut:
    return DocumentOut(
        **{
            name: getattr(document, name)
            for name in DocumentOut.model_fields
            if name != "expires_at"
        },
        expires_at=document.created_at + timedelta(hours=get_settings().retention_hours),
    )


def winners(results: list[Result]) -> dict[str, str]:
    """Best completed model per measure. A comparison needs at least two measured models."""
    best = {}
    for label, field, pick in (
        ("fastest", "processing_seconds", min),
        ("lowest_memory", "peak_ram_mb", min),
        ("most_accurate", "accuracy", max),
    ):
        measured = [
            r for r in results if r.status == "completed" and getattr(r, field) is not None
        ]
        if len(measured) >= 2:
            best[label] = pick(measured, key=lambda r: getattr(r, field)).model_id
    return best


def accuracy_note(run: Run) -> str | None:
    if run.mode == "images":
        return "Accuracy does not apply to page images."
    if not run.document.reference_kind:
        return UNAVAILABLE
    if not reference_applies(run.document.reference_kind, run.mode):
        return "The reference file does not fit this extraction type, so accuracy was not measured."
    return None


def queue_position(db: Session, run: Run) -> int | None:
    if run.status != "queued":
        return None
    ahead = select(func.count()).where(
        Run.worker == run.worker, Run.status.in_(ACTIVE), Run.created_at < run.created_at
    )
    return db.scalar(ahead)


def run_out(db: Session, run: Run) -> RunOut:
    results = [
        ResultOut(
            model_name=model_name(r.model_id),
            **{n: getattr(r, n) for n in ResultOut.model_fields if n != "model_name"},
        )
        for r in run.results
    ]
    return RunOut(
        **{
            name: getattr(run, name)
            for name in (
                "id", "status", "mode", "pages", "options", "document_type", "hardware",
                "error", "created_at", "started_at", "finished_at",
            )
        },
        queue_position=queue_position(db, run),
        document=document_out(run.document),
        results=results,
        winners=winners(run.results),
        accuracy_note=accuracy_note(run),
    )
