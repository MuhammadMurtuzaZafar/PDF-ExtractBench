"""The model catalogue, combined with what the online workers can really run."""

import json
from datetime import timedelta
from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Run, Worker, utcnow

WORKER_ONLINE_SECONDS = 60


@lru_cache
def load_catalog() -> dict:
    settings = get_settings()
    data = json.loads(settings.models_file.read_text("utf-8"))
    enabled = {m.strip() for m in settings.enabled_models.split(",") if m.strip()}
    if enabled:
        unknown = enabled - {m["id"] for m in data["models"]}
        if unknown:
            raise ValueError(f"ENABLED_MODELS has unknown models: {', '.join(sorted(unknown))}")
        data["models"] = [m for m in data["models"] if m["id"] in enabled]
    return data


def models_by_id() -> dict[str, dict]:
    return {m["id"]: m for m in load_catalog()["models"]}


def model_name(model_id: str) -> str:
    return models_by_id().get(model_id, {}).get("name", model_id)


def online_workers(db: Session) -> list[Worker]:
    since = utcnow() - timedelta(seconds=WORKER_ONLINE_SECONDS)
    return list(db.scalars(select(Worker).where(Worker.last_seen >= since).order_by(Worker.name)))


def list_models(db: Session) -> list[dict]:
    workers = online_workers(db)
    listed = []
    for model in load_catalog()["models"]:
        states = [w.models.get(model["id"]) for w in workers]
        ready = [s for s in states if s and s["ok"]]
        if ready:
            availability = {"available": True, "reason": None, "version": ready[0].get("version")}
        elif not workers:
            availability = {"available": False, "reason": "No worker is online", "version": None}
        else:
            reason = next((s["reason"] for s in states if s), "Not installed on this server")
            availability = {"available": False, "reason": reason, "version": None}
        listed.append({**model, **availability})
    return listed


def pick_worker(db: Session, model_ids: list[str]) -> Worker | None:
    """One worker runs the whole benchmark, so its models are compared on the same hardware."""
    able = [
        w for w in online_workers(db) if all(w.models.get(m, {}).get("ok") for m in model_ids)
    ]
    if not able:
        return None
    waiting = dict(
        db.execute(
            select(Run.worker, func.count())
            .where(Run.status.in_(("queued", "running")))
            .group_by(Run.worker)
        ).all()
    )
    return min(able, key=lambda w: waiting.get(w.name, 0))
