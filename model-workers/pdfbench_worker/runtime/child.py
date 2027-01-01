"""Runs one model once, inside that model's own Python environment.

    python -m pdfbench_worker.runtime.child job.json
    python -m pdfbench_worker.runtime.child --check pymupdf docling

Progress goes to an events file as JSON lines, because models print freely to stdout.
"""

import json
import re
import sys
import time
from pathlib import Path


def usage() -> tuple[float, float]:
    """(CPU seconds of this process, CPU seconds of its finished children)"""
    import resource

    own = resource.getrusage(resource.RUSAGE_SELF)
    kids = resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime + own.ru_stime, kids.ru_utime + kids.ru_stime


def peak_rss_mb() -> float | None:
    """VmHWM, not ru_maxrss: ru_maxrss survives exec and would include the parent's memory."""
    try:
        status = Path("/proc/self/status").read_text()
        return int(re.search(r"VmHWM:\s+(\d+)", status)[1]) / 1024
    except (OSError, TypeError):
        return None


def limit_resources() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024**3, resource.RLIM_INFINITY))


def run(job: dict) -> None:
    from pdfbench_worker.adapters import ADAPTERS
    from pdfbench_worker.adapters.base import Context

    events = open(job["events"], "a", buffering=1, encoding="utf-8")  # noqa: SIM115

    def emit(**event) -> None:
        events.write(json.dumps(event) + "\n")

    out_dir = Path(job["out_dir"])
    ctx = Context(
        pdf=Path(job["pdf"]),
        pages=job["pages"],
        mode=job["mode"],
        dpi=job["dpi"],
        image_format=job["image_format"],
        out_dir=out_dir,
        device=job["device"],
        on_page=lambda done: emit(event="page", done=done),
    )
    try:
        adapter = ADAPTERS[job["model"]](Path(job["cache_dir"]))
        emit(event="phase", name="loading")
        own_before, children_before = usage()  # starting Python is not the model's work
        start = time.perf_counter()
        adapter.load(ctx)
        loaded = time.perf_counter()
        emit(event="phase", name="extracting")
        extraction = adapter.extract(ctx)
        done = time.perf_counter()
        own, children = usage()
        measured = {
            "load_seconds": loaded - start,
            "preprocess_seconds": ctx.preprocess_seconds,
            "extract_seconds": done - loaded - ctx.preprocess_seconds,
            "own_cpu_seconds": own - own_before,
            "children_cpu_seconds": children - children_before,
            "peak_rss_mb": peak_rss_mb(),
        }
        emit(event="phase", name="saving")
        result = {
            "pages": [vars(page) for page in extraction.pages],
            "tables": extraction.tables,
            "images": extraction.images,
        }
        with (out_dir / "result.json").open("w", encoding="utf-8", errors="replace") as handle:
            json.dump(result, handle, ensure_ascii=False)
        emit(
            event="done",
            version=adapter.version(),
            warnings=extraction.warnings,
            measured=measured,
        )
    except BaseException as error:
        import traceback

        traceback.print_exc()
        lines = str(error).strip().splitlines()
        emit(event="error", type=type(error).__name__, message=lines[0][:300] if lines else "")
        sys.exit(1)


def check(model_ids: list[str]) -> None:
    from pdfbench_worker.adapters import ADAPTERS
    from pdfbench_worker.adapters.base import NotReady

    cache_dir, *ids = model_ids
    states = {}
    for model_id in ids:
        adapter = ADAPTERS[model_id](Path(cache_dir))
        try:
            adapter.check()
            states[model_id] = {"ok": True, "reason": None, "version": adapter.version()}
        except NotReady as reason:
            states[model_id] = {"ok": False, "reason": str(reason), "version": None}
        except Exception as error:
            reason = f"Broken installation ({type(error).__name__})"
            states[model_id] = {"ok": False, "reason": reason, "version": None}
    print("\n" + json.dumps(states))


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        check(sys.argv[2:])
    else:
        limit_resources()
        run(json.loads(Path(sys.argv[1]).read_text("utf-8")))
