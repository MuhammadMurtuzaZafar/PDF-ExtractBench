import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.db import create_sqlite_schema, new_session
from app.logs import setup_logging
from app.services.catalog import load_catalog
from app.services.cleanup import fail_lost_runs, purge_expired
from app.services.limits import BodyLimitMiddleware
from app.storage import get_storage

setup_logging()
log = logging.getLogger("pdfbench.api")


def _cleanup_loop(stop: threading.Event) -> None:
    minutes = 0
    while not stop.is_set():
        try:
            with new_session() as db:
                lost, purged = fail_lost_runs(db), 0
                if minutes % get_settings().cleanup_interval_minutes == 0:
                    purged = purge_expired(db, get_storage())
            if lost or purged:
                log.info("cleanup", extra={"lost_runs": lost, "purged_documents": purged})
        except Exception:
            log.exception("cleanup failed")
        minutes += 1
        stop.wait(60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_sqlite_schema()
    load_catalog()  # fail at startup, not on the first request
    stop = threading.Event()
    threading.Thread(target=_cleanup_loop, args=(stop,), daemon=True).start()
    if get_settings().queue_backend == "local":
        from pdfbench_worker.runtime.presence import start_presence

        start_presence(stop)
    yield
    stop.set()


app = FastAPI(title="PDF-ExtractBench API", version="0.1.0", lifespan=lifespan)
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_origin_regex=get_settings().cors_origin_regex or None,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-Delete-Token"],
)
app.include_router(router, prefix="/api/v1")


@app.middleware("http")
async def respond_safely(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "private, no-store"
    route = request.scope.get("route")
    log.info(
        "request",
        extra={
            "method": request.method,
            "route": getattr(route, "path", "unmatched"),  # the pattern, so no ids are logged
            "status": response.status_code,
            "ms": round((time.perf_counter() - start) * 1000, 1),
        },
    )
    return response
