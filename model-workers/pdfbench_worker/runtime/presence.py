"""Tells the API that this worker is alive, what it runs on, and which models it can run."""

import logging
import threading
import time

from app.config import get_settings
from app.db import Worker, new_session, utcnow
from pdfbench_worker.monitoring import hardware
from pdfbench_worker.runtime.environments import check_models

log = logging.getLogger("pdfbench.worker")
BEAT_SECONDS = 15
RECHECK_SECONDS = 600


def announce(models: dict) -> None:
    with new_session() as db:
        name = get_settings().worker_name
        worker = db.get(Worker, name) or Worker(name=name)
        worker.hardware, worker.models = hardware.describe(), models
        worker.last_seen = utcnow()
        db.add(worker)
        db.commit()


def _loop(stop: threading.Event) -> None:
    models, checked = None, 0.0
    while not stop.is_set():
        try:
            if models is None or time.monotonic() - checked > RECHECK_SECONDS:
                fresh = check_models(hardware.device())
                if fresh != models:
                    ready = [m for m, state in fresh.items() if state["ok"]]
                    log.info("models checked", extra={"ready": ready})
                models, checked = fresh, time.monotonic()
            announce(models)
        except Exception:
            log.exception("could not announce this worker")
        stop.wait(BEAT_SECONDS)


def start_presence(stop: threading.Event) -> None:
    hardware.device()  # fail now if the GPU that was asked for is missing
    threading.Thread(target=_loop, args=(stop,), name="presence", daemon=True).start()
