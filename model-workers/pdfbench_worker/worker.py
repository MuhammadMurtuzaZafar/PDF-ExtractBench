"""The worker service: python -m pdfbench_worker.worker"""

import ctypes
import sys
import threading

from app.config import get_settings
from app.db import create_sqlite_schema, new_session
from app.logs import setup_logging
from app.services.cleanup import fail_abandoned_runs
from app.services.queue import TASK, get_celery, queue_name
from pdfbench_worker.benchmark.orchestrator import execute_run
from pdfbench_worker.runtime.presence import start_presence

app = get_celery()
app.task(name=TASK)(execute_run)


def hide_from_children() -> None:
    """Model processes share this user. Stop them from reading our environment via /proc."""
    if sys.platform == "linux":
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0


def main() -> None:
    setup_logging()
    hide_from_children()
    create_sqlite_schema()
    with new_session() as db:
        fail_abandoned_runs(db, get_settings().worker_name)
    start_presence(threading.Event())
    # The solo pool runs one benchmark at a time in this process. Parallel runs on one machine
    # would compete for CPU and memory and spoil every measurement.
    queue = queue_name(get_settings().worker_name)
    app.worker_main(["worker", "--pool=solo", f"--queues={queue}", "--loglevel=WARNING"])


if __name__ == "__main__":
    main()
