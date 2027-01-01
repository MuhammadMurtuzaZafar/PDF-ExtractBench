import hashlib
import hmac
import json
import secrets
import tempfile
import threading
import unicodedata
from collections.abc import Iterator
from pathlib import Path, PurePath
from typing import Annotated
from urllib.parse import quote

import kombu.exceptions
import redis.exceptions
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import analytics, evaluation
from app.config import get_settings
from app.db import Document, Result, Run, get_db
from app.schemas import DocumentCreated, DocumentOut, EstimateIn, RunCreate, RunOut
from app.services import catalog, cleanup, limits, queue, report
from app.services.pages import PageSelectionError, resolve_pages
from app.services.pdf_tool import PdfProblem, probe
from app.services.runs import ACTIVE, document_out, run_out
from app.storage import artifact_key, document_key, get_storage, reference_key

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
CONTENT_TYPES = {
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "json": "application/json",
    "csv": "text/csv; charset=utf-8",
    "png": "image/png",
    "jpeg": "image/jpeg",
}
_probes = threading.BoundedSemaphore(4)


def fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


def find_document(db: Session, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if not document:
        raise fail(404, "not_found", "This document does not exist.")
    return document


def live_document(db: Session, document_id: str) -> Document:
    document = find_document(db, document_id)
    if document.files_deleted:
        raise fail(410, "expired", "This file has been deleted. Please upload it again.")
    return document


def find_run(db: Session, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if not run:
        raise fail(404, "not_found", "This benchmark does not exist.")
    return run


def clean_filename(name: str | None) -> str:
    base = PurePath((name or "").replace("\\", "/")).name
    base = "".join(c for c in base if unicodedata.category(c)[0] != "C").strip()
    return base[-200:] or "document.pdf"


def attachment(filename: str) -> dict[str, str]:
    return {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}"}


def stream_key(key: str, media_type: str, headers: dict[str, str]) -> StreamingResponse:
    try:
        size, chunks = get_storage().stream(key)
    except FileNotFoundError as error:
        raise fail(410, "expired", "This file has been deleted.") from error
    return StreamingResponse(
        chunks, media_type=media_type, headers={**headers, "Content-Length": str(size)}
    )


# --- Service information ------------------------------------------------------------------------


@router.get("/health")
def health(db: Db) -> JSONResponse:
    checks = {}
    try:
        db.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"
    try:
        get_storage().check()
        checks["storage"] = "ok"
    except Exception:
        checks["storage"] = "unavailable"
    if get_settings().queue_backend == "celery":
        try:
            with redis.Redis.from_url(get_settings().redis_url, socket_timeout=2) as client:
                client.ping()
            checks["queue"] = "ok"
        except redis.exceptions.RedisError:
            checks["queue"] = "unavailable"
    healthy = all(value == "ok" for value in checks.values())
    online = len(catalog.online_workers(db)) if checks["database"] == "ok" else 0
    body = {"status": "ok" if healthy else "degraded", "checks": checks, "workers_online": online}
    return JSONResponse(body, 200 if healthy else 503)


@router.get("/config")
def config() -> dict:
    s, data = get_settings(), catalog.load_catalog()
    return {
        "limits": {
            "max_pages": s.max_pages,
            "max_document_pages": s.max_document_pages,
            "max_file_size_mb": s.max_file_size_mb,
            "max_models_per_run": s.max_models_per_run,
            "max_image_dpi": s.max_image_dpi,
            "model_timeout_seconds": s.model_timeout_seconds,
            "retention_hours": s.retention_hours,
        },
        "modes": data["modes"],
        "document_types": data["document_types"],
    }


@router.get("/models")
def models(db: Db) -> dict:
    workers = catalog.online_workers(db)
    return {
        "models": catalog.list_models(db),
        "workers": [{"name": w.name, "hardware": w.hardware} for w in workers],
    }


# --- Documents ----------------------------------------------------------------------------------


@router.post("/documents", status_code=201)
def upload_document(request: Request, file: UploadFile, db: Db) -> DocumentCreated:
    settings = get_settings()
    limits.check_rate(request, "upload", settings.upload_rate_per_hour)
    with tempfile.TemporaryDirectory(prefix="pdfbench-") as folder:
        path = Path(folder) / "upload.pdf"
        size = 0
        with path.open("wb") as target:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_file_bytes:
                    limit = settings.max_file_size_mb
                    raise fail(
                        413, "file_too_large", f"The file is larger than the {limit} MB limit."
                    )
                target.write(chunk)
        with path.open("rb") as source:
            if b"%PDF-" not in source.read(1024):
                raise fail(415, "not_pdf", "This is not a PDF file.")
        try:
            with _probes:
                info = probe(path)
        except PdfProblem as problem:
            raise fail(422, problem.code, problem.message) from problem
        page_count, category = info.pop("page_count"), info.pop("category")
        if page_count > settings.max_document_pages:
            raise fail(
                422,
                "too_many_pages",
                f"This PDF has {page_count} pages. "
                f"The largest file accepted here has {settings.max_document_pages}.",
            )
        token = secrets.token_urlsafe(24)
        document = Document(
            id=secrets.token_hex(16),
            filename=clean_filename(file.filename),
            size_bytes=size,
            page_count=page_count,
            category=category,
            info=info,
            delete_token_hash=hashlib.sha256(token.encode()).hexdigest(),
        )
        get_storage().put(document_key(document.id), path)
    db.add(document)
    db.commit()
    return DocumentCreated(**document_out(document).model_dump(), delete_token=token)


@router.get("/documents/{document_id}")
def get_document(document_id: str, db: Db) -> DocumentOut:
    return document_out(find_document(db, document_id))


@router.get("/documents/{document_id}/file")
def get_document_file(document_id: str, db: Db) -> StreamingResponse:
    document = live_document(db, document_id)
    headers = attachment(document.filename)
    return stream_key(document_key(document.id), "application/pdf", headers)


@router.post("/documents/{document_id}/reference")
def upload_reference(
    document_id: str, file: UploadFile, db: Db, x_delete_token: Annotated[str, Header()]
) -> DocumentOut:
    document = live_document(db, document_id)
    check_owner(document, x_delete_token)
    suffix = PurePath(file.filename or "").suffix.lower()
    kind = evaluation.TEXT_SUFFIXES.get(suffix)
    if not kind:
        raise fail(415, "bad_reference", "Use a .txt, .md, .csv or .json reference file.")
    data = file.file.read(evaluation.MAX_REFERENCE_BYTES + 1)
    if len(data) > evaluation.MAX_REFERENCE_BYTES:
        raise fail(413, "bad_reference", "The reference file is larger than 5 MB.")
    try:
        content = evaluation.parse_reference(kind, suffix, data)
    except ValueError as error:
        raise fail(422, "bad_reference", str(error)) from error
    get_storage().put_bytes(reference_key(document.id), json.dumps(content).encode())
    document.reference_kind = kind
    db.commit()
    return document_out(document)


def check_owner(document: Document, token: str) -> None:
    given = hashlib.sha256(token.encode()).hexdigest()
    if not hmac.compare_digest(given, document.delete_token_hash):
        raise fail(403, "forbidden", "Only the person who uploaded this file can change it.")


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: str, db: Db, x_delete_token: Annotated[str, Header()]
) -> Response:
    document = live_document(db, document_id)
    check_owner(document, x_delete_token)
    if any(run.status in ACTIVE for run in document.runs):
        raise fail(409, "busy", "Cancel the running benchmark first.")
    cleanup.purge_document(db, get_storage(), document)
    return Response(status_code=204)


# --- Benchmarks ---------------------------------------------------------------------------------


@router.post("/estimates")
def estimates(body: EstimateIn, db: Db) -> dict:
    guesses = analytics.estimate(db, body.models, body.mode, body.page_count)
    known = [g for g in guesses.values() if g is not None]
    return {
        "models": guesses,
        "total_seconds": round(sum(known), 1) if known else None,
        "complete": len(known) == len(guesses),
    }


@router.post("/runs", status_code=201)
def create_run(request: Request, body: RunCreate, db: Db) -> RunOut:
    settings = get_settings()
    document = live_document(db, body.document_id)
    known = catalog.models_by_id()
    chosen = list(dict.fromkeys(body.models))
    if len(chosen) > settings.max_models_per_run:
        limit = settings.max_models_per_run
        raise fail(422, "too_many_models", f"Select at most {limit} models.")
    for model_id in chosen:
        if model_id not in known:
            raise fail(422, "unknown_model", f"There is no model called “{model_id[:64]}”.")
        if body.mode not in known[model_id]["modes"]:
            label = catalog.load_catalog()["modes"][body.mode]["label"]
            raise fail(
                422, "unsupported", f"{known[model_id]['name']} does not support {label}."
            )
    if body.dpi > settings.max_image_dpi:
        limit = settings.max_image_dpi
        raise fail(422, "dpi_too_high", f"The highest image resolution here is {limit} DPI.")
    if body.document_type not in catalog.load_catalog()["document_types"]:
        raise fail(422, "bad_document_type", "Unknown document type.")
    try:
        pages = resolve_pages(
            body.pages.kind, document.page_count, settings.max_pages,
            body.pages.first, body.pages.ranges,
        )
    except PageSelectionError as error:
        raise fail(422, "bad_pages", str(error)) from error

    worker = catalog.pick_worker(db, chosen)
    if not worker:
        if not catalog.online_workers(db):
            raise fail(503, "no_worker", "No extraction worker is online right now.")
        raise fail(409, "unavailable", "These models are not installed together on any worker.")

    client = limits.client_hash(request)
    waiting = select(func.count()).select_from(Run)
    if db.scalar(waiting.where(Run.status.in_(ACTIVE))) >= settings.max_queued_runs:
        raise fail(503, "queue_full", "The queue is full. Please try again in a few minutes.")
    mine = waiting.where(Run.status.in_(ACTIVE), Run.client_hash == client)
    if db.scalar(mine) >= settings.max_active_runs_per_client:
        raise fail(429, "too_many_runs", "Wait for your current benchmark to finish first.")
    limits.check_rate(request, "run", settings.run_rate_per_hour)

    run = Run(
        id=secrets.token_hex(16),
        document_id=document.id,
        status="queued",
        mode=body.mode,
        pages=pages,
        options={"dpi": body.dpi, "image_format": body.image_format},
        document_type=body.document_type,
        worker=worker.name,
        client_hash=client,
        results=[
            Result(id=secrets.token_hex(16), model_id=m, position=i, status="pending")
            for i, m in enumerate(chosen)
        ],
    )
    db.add(run)
    db.commit()
    try:
        queue.enqueue(run.id, worker.name)
    except (kombu.exceptions.OperationalError, redis.exceptions.RedisError) as error:
        cleanup.finish_run(run, "failed", "The job queue is unavailable.")
        db.commit()
        raise fail(503, "queue_down", "The job queue is unavailable. Please try later.") from error
    db.refresh(run)
    return run_out(db, run)


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Db) -> RunOut:
    return run_out(db, find_run(db, run_id))


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, db: Db) -> RunOut:
    run = find_run(db, run_id)
    if run.status in ACTIVE:
        run.cancel_requested = True
        if run.status == "queued":
            cleanup.finish_run(run, "cancelled")
        db.commit()
    return run_out(db, run)


@router.get("/runs/{run_id}/models/{model_id}/files/{name:path}")
def get_artifact(run_id: str, model_id: str, name: str, db: Db) -> StreamingResponse:
    run = find_run(db, run_id)
    result = next((r for r in run.results if r.model_id == model_id), None)
    artifacts = (result.artifacts or []) if result else []
    artifact = next((a for a in artifacts if a["name"] == name), None)
    if not artifact:
        raise fail(404, "not_found", "This output does not exist.")
    stem = PurePath(run.document.filename).stem
    headers = attachment(f"{stem}-{model_id}-{PurePath(name).name}")
    media_type = CONTENT_TYPES[artifact["format"]]
    return stream_key(artifact_key(run_id, model_id, name), media_type, headers)


@router.get("/runs/{run_id}/report.{kind}")
def get_report(run_id: str, kind: str, db: Db) -> Response:
    run = run_out(db, find_run(db, run_id))
    headers = attachment(f"benchmark-{run_id[:8]}.{kind}")
    if kind == "json":
        return JSONResponse(report.report_json(run), headers=headers)
    if kind == "md":
        content = report.report_markdown(run)
        return Response(content, media_type=CONTENT_TYPES["md"], headers=headers)
    raise fail(404, "not_found", "Reports are available as json and md.")


@router.get("/runs/{run_id}/bundle.zip")
def get_bundle(run_id: str, db: Db, model: str | None = None) -> StreamingResponse:
    run = run_out(db, find_run(db, run_id))
    if run.status in ACTIVE:
        raise fail(409, "busy", "The benchmark is still running.")
    if model and model not in [r.model_id for r in run.results]:
        raise fail(404, "not_found", "This model was not part of the benchmark.")
    try:
        spool = report.build_zip(run, get_storage(), model)
    except FileNotFoundError as error:
        raise fail(410, "expired", "These files have been deleted.") from error

    def chunks() -> Iterator[bytes]:
        with spool:
            while chunk := spool.read(256 * 1024):
                yield chunk

    name = f"benchmark-{run_id[:8]}{'-' + model if model else ''}.zip"
    return StreamingResponse(chunks(), media_type="application/zip", headers=attachment(name))


# --- Analytics ----------------------------------------------------------------------------------


@router.get("/analytics")
def get_analytics(
    db: Db,
    model: str | None = None,
    category: str | None = None,
    document_type: str | None = None,
    mode: str | None = None,
    hardware: str | None = None,
    run: str | None = None,
) -> dict:
    rows = analytics.records(
        db, model=model, category=category, document_type=document_type,
        mode=mode, hardware=hardware, run=run,
    )
    return analytics.overview(rows)


@router.get("/analytics/filters")
def get_filters(db: Db) -> dict:
    return analytics.filter_options(db)


@router.get("/leaderboard")
def get_leaderboard(
    db: Db, mode: str | None = None, category: str | None = None, hardware: str | None = None
) -> dict:
    rows = analytics.records(db, mode=mode, category=category, hardware=hardware)
    return {"records": len(rows), "models": analytics.leaderboard(rows)}
