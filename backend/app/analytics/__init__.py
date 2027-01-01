"""Aggregates over real benchmark records. Nothing here can lead back to a document."""

from collections import defaultdict
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Document, Result, Run
from app.services.catalog import model_name

MAX_RECORDS = 5000
MAX_POINTS = 500
FINISHED = ("completed", "failed", "timeout")


def records(db: Session, **filters: str | None) -> list[dict]:
    query = (
        select(Result, Run, Document)
        .join(Run, Result.run_id == Run.id)
        .join(Document, Run.document_id == Document.id)
        .where(Result.status.in_(FINISHED))
        .order_by(Run.created_at.desc())
        .limit(MAX_RECORDS)
    )
    columns = {
        "model": Result.model_id,
        "category": Document.category,
        "document_type": Run.document_type,
        "mode": Run.mode,
        "hardware": Run.hardware_label,
        "run": Run.id,
    }
    for name, value in filters.items():
        if value:
            query = query.where(columns[name] == value)
    return [
        {
            "model": result.model_id,
            "status": result.status,
            "mode": run.mode,
            "category": document.category,
            "pages": len(run.pages),
            "size_mb": round(document.size_bytes / 1024**2, 3),
            "processing_seconds": result.processing_seconds,
            "seconds_per_page": result.seconds_per_page,
            "load_seconds": result.load_seconds,
            "peak_ram_mb": result.peak_ram_mb,
            "cpu_percent": result.cpu_percent,
            "gpu_percent": result.gpu_percent,
            "peak_vram_mb": result.peak_vram_mb,
            "accuracy": result.accuracy,
        }
        for result, run, document in db.execute(query)
    ]


def _median(rows: list[dict], field: str) -> float | None:
    values = [row[field] for row in rows if row[field] is not None]
    return round(median(values), 4) if values else None


def _summary(model: str, rows: list[dict]) -> dict:
    good = [row for row in rows if row["status"] == "completed"]
    scored = [row["accuracy"] for row in good if row["accuracy"] is not None]
    return {
        "model": model,
        "name": model_name(model),
        "runs": len(rows),
        "completed": len(good),
        "failed": len(rows) - len(good),
        "success_rate": round(len(good) / len(rows), 4),
        "seconds_per_page": _median(good, "seconds_per_page"),
        "load_seconds": _median(good, "load_seconds"),
        "peak_ram_mb": _median(good, "peak_ram_mb"),
        "cpu_percent": _median(good, "cpu_percent"),
        "gpu_percent": _median(good, "gpu_percent"),
        "peak_vram_mb": _median(good, "peak_vram_mb"),
        "accuracy": round(sum(scored) / len(scored), 4) if scored else None,
        "accuracy_runs": len(scored),
    }


def leaderboard(rows: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["model"]].append(row)
    table = [_summary(model, group) for model, group in groups.items()]
    return sorted(table, key=lambda r: (r["seconds_per_page"] is None, r["seconds_per_page"] or 0))


def overview(rows: list[dict]) -> dict:
    by_category: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        if row["status"] == "completed":
            by_category[row["category"], row["model"]].append(row)
    points = [row for row in rows if row["status"] == "completed"][:MAX_POINTS]
    return {
        "records": len(rows),
        "completed": sum(row["status"] == "completed" for row in rows),
        "models": leaderboard(rows),
        "categories": [
            {
                "category": category,
                "model": model,
                "name": model_name(model),
                "runs": len(group),
                "seconds_per_page": _median(group, "seconds_per_page"),
            }
            for (category, model), group in sorted(by_category.items())
        ],
        "points": [
            {k: p[k] for k in ("model", "pages", "size_mb", "processing_seconds")}
            | {"name": model_name(p["model"])}
            for p in points
        ],
    }


def filter_options(db: Session) -> dict:
    def distinct(column):
        query = (
            select(column).select_from(Result).join(Run).join(Document)
            .where(Result.status.in_(FINISHED), column.is_not(None)).distinct().order_by(column)
        )
        return list(db.scalars(query))

    return {
        "models": [{"id": m, "name": model_name(m)} for m in distinct(Result.model_id)],
        "categories": distinct(Document.category),
        "document_types": distinct(Run.document_type),
        "modes": distinct(Run.mode),
        "hardware": distinct(Run.hardware_label),
    }


def estimate(db: Session, models: list[str], mode: str, pages: int) -> dict[str, float | None]:
    """Expected seconds per model, from earlier runs in the same mode. None without history."""
    rows = [row for row in records(db, mode=mode) if row["status"] == "completed"]
    guesses: dict[str, float | None] = {}
    for model in models:
        mine = [row for row in rows if row["model"] == model][:50]
        per_page = _median(mine, "seconds_per_page")
        guesses[model] = (
            None if per_page is None
            else round((_median(mine, "load_seconds") or 0) + per_page * pages, 1)
        )
    return guesses
