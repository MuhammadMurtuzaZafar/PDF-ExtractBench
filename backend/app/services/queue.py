"""Hands benchmark runs to a worker.

celery  the API and the workers are separate processes joined by Redis. Each worker listens on
        a queue of its own, so a run goes to a worker that has every selected model.
local   one background thread in the API process. For development without Redis.
"""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from celery import Celery

from app.config import get_settings

TASK = "pdfbench.run"
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="benchmark")


def queue_name(worker: str) -> str:
    return f"pdfbench.{worker}"


@lru_cache
def get_celery() -> Celery:
    app = Celery("pdfbench", broker=get_settings().redis_url)
    app.conf.update(
        task_ignore_result=True,
        worker_prefetch_multiplier=1,
        worker_concurrency=1,
        broker_connection_retry_on_startup=True,
        broker_transport_options={"socket_connect_timeout": 5},
    )
    return app


def enqueue(run_id: str, worker: str) -> None:
    if get_settings().queue_backend == "local":
        from pdfbench_worker.benchmark.orchestrator import execute_run

        _executor.submit(execute_run, run_id)
        return
    get_celery().send_task(TASK, args=[run_id], queue=queue_name(worker), retry=False)
