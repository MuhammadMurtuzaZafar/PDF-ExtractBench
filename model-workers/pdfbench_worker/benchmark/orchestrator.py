"""Runs a whole benchmark: one model after another, never in parallel."""

import json
import logging
import shutil
import tempfile
import time
from pathlib import Path

from app.config import get_settings
from app.db import Result, Run, new_session, utcnow
from app.evaluation import reference_applies, score_tables, score_text
from app.services.cleanup import finish_run
from app.services.pdf_tool import PdfProblem, subset
from app.storage import artifact_key, document_key, get_storage, reference_key
from pdfbench_worker.benchmark.runner import Outcome, run_model
from pdfbench_worker.extraction.render import comparable_text, render
from pdfbench_worker.monitoring import hardware

log = logging.getLogger("pdfbench.worker")


def execute_run(run_id: str) -> None:
    with new_session() as db:
        run = db.get(Run, run_id, with_for_update=True)
        if not run or run.status != "queued":
            return  # cancelled while waiting, or already handled
        machine = hardware.describe()
        run.status, run.started_at, run.heartbeat_at = "running", utcnow(), utcnow()
        run.hardware, run.hardware_label = machine, hardware.label(machine)
        db.commit()
        log.info("run started", extra={"run": run_id, "mode": run.mode, "pages": len(run.pages)})
        try:
            with tempfile.TemporaryDirectory(prefix="pdfbench-", ignore_cleanup_errors=True) as tmp:
                _execute(db, run, Path(tmp))
        except Exception as error:
            log.exception("run failed", extra={"run": run_id})
            db.rollback()
            known = isinstance(error, PdfProblem)
            finish_run(run, "failed", error.message if known else "An internal error occurred.")
            db.commit()
        log.info("run finished", extra={"run": run_id, "status": run.status})


def _execute(db, run: Run, tmp: Path) -> None:
    storage = get_storage()
    source, pdf = tmp / "source.pdf", tmp / "pages.pdf"
    storage.fetch(document_key(run.document_id), source)
    subset(source, pdf, run.pages)
    source.unlink()
    reference = None
    if reference_applies(run.document.reference_kind, run.mode):
        reference = json.loads(storage.read(reference_key(run.document_id)))

    checked = time.monotonic()

    def cancelled() -> bool:
        nonlocal checked
        if time.monotonic() - checked < 1:
            return run.cancel_requested
        checked = time.monotonic()
        run.heartbeat_at = utcnow()
        db.commit()
        db.refresh(run, ["cancel_requested"])
        db.commit()
        return run.cancel_requested

    for result in run.results:
        db.refresh(run, ["cancel_requested"])
        if run.cancel_requested:
            break
        _execute_model(db, run, result, pdf, tmp / "model", reference, cancelled)
        shutil.rmtree(tmp / "model", ignore_errors=True)

    if run.cancel_requested:
        finish_run(run, "cancelled")
    else:
        failed = all(result.status != "completed" for result in run.results)
        finish_run(run, "failed" if failed else "completed", None)
    db.commit()


def _execute_model(db, run: Run, result: Result, pdf, folder, reference, cancelled) -> None:
    device = run.hardware["device"]
    result.status, result.phase, result.started_at = "running", "starting", utcnow()
    result.device = device
    db.commit()

    def progress(phase: str | None, pages_done: int) -> None:
        result.phase, result.pages_done = phase, pages_done
        run.heartbeat_at = utcnow()
        db.commit()

    outcome = run_model(
        result.model_id, pdf, run.pages, run.mode, run.options, device, folder, progress, cancelled
    )
    for name, value in outcome.metrics.items():
        setattr(result, name, value)
    result.model_version, result.warnings = outcome.version, outcome.warnings
    result.phase = "scoring"
    db.commit()
    if outcome.status == "completed":
        try:
            _store(run, result, folder / "out", reference)
        except Exception:
            log.exception("storing output failed", extra={"run": run.id, "model": result.model_id})
            outcome = Outcome("failed", "The output could not be saved.")
    result.status, result.error, result.phase = outcome.status, outcome.error, None
    result.finished_at = utcnow()
    db.commit()
    log.info(
        "model finished",
        extra={
            "run": run.id, "model": result.model_id, "status": result.status,
            "processing_seconds": result.processing_seconds, "peak_ram_mb": result.peak_ram_mb,
        },
    )


def _store(run: Run, result: Result, out_dir: Path, reference) -> None:
    raw = out_dir / "result.json"
    data = json.loads(raw.read_text("utf-8"))
    raw.unlink()
    artifacts = render(data, run.mode, run.options["image_format"], out_dir)
    if sum(a["size"] for a in artifacts) > get_settings().model_max_output_mb * 1024**2:
        raise ValueError("Output too large")
    for artifact in artifacts:
        key = artifact_key(run.id, result.model_id, artifact["name"])
        get_storage().put(key, out_dir / artifact["name"])
    result.artifacts = artifacts
    result.output_bytes = sum(a["size"] for a in artifacts)
    if run.mode in ("tables", "json", "structured"):
        result.table_count = len(data["tables"])
    if run.mode not in ("images", "tables"):
        result.output_chars = sum(len(p["text"] or p["markdown"] or "") for p in data["pages"])
    if reference is not None:
        if run.mode == "tables":
            detail = score_tables(reference, [t["rows"] for t in data["tables"]])
        else:
            detail = score_text(reference, comparable_text(data, run.mode))
        result.accuracy, result.accuracy_detail = detail["accuracy"], detail
