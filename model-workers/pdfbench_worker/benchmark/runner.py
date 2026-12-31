"""Runs one model in its own process: starts it, measures it, and stops it when it must."""

import json
import logging
import os
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings
from app.services.catalog import models_by_id
from pdfbench_worker.monitoring.sampler import MAX_SAMPLES, Sampler
from pdfbench_worker.runtime.environments import model_env, python_for

log = logging.getLogger("pdfbench.worker")
INTERVAL = 0.1


@dataclass
class Outcome:
    status: str  # completed | failed | timeout | cancelled
    error: str | None = None
    version: str | None = None
    warnings: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


def _stop(process: subprocess.Popen) -> None:
    """Kill the model and everything it started. It leads its own process group."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def folder_size(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def run_model(
    model_id: str,
    pdf: Path,
    pages: list[int],
    mode: str,
    options: dict,
    device: str,
    folder: Path,
    on_progress: Callable[[str | None, int], None],
    cancelled: Callable[[], bool],
    online: bool = False,
) -> Outcome:
    settings = get_settings()
    out_dir, home = folder / "out", folder / "home"
    out_dir.mkdir(parents=True)
    home.mkdir()
    events_path, log_path, job_path = folder / "events", folder / "log", folder / "job.json"
    events_path.touch()
    job = {
        "model": model_id, "mode": mode, "pages": pages, "pdf": str(pdf), "device": device,
        "dpi": options["dpi"], "image_format": options["image_format"],
        "out_dir": str(out_dir), "events": str(events_path),
        "cache_dir": str(settings.model_cache_dir.resolve()),
    }
    job_path.write_text(json.dumps(job), "utf-8")

    command = [python_for(models_by_id()[model_id]["env"]), "-m", "pdfbench_worker.runtime.child"]
    with log_path.open("wb") as output:
        process = subprocess.Popen(
            [*command, str(job_path)],
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            cwd=home, env=model_env(device, home, online), start_new_session=True,
        )
    sampler = Sampler(process.pid)
    phase, pages_done, final = None, 0, None
    stopped: Outcome | None = None
    with events_path.open(encoding="utf-8") as events:
        ticks, buffer, max_bytes = 0, "", settings.model_max_output_mb * 1024**2

        def read_events() -> None:
            nonlocal phase, pages_done, final, buffer
            before = phase, pages_done
            buffer += events.read()
            *lines, buffer = buffer.split("\n")
            for event in map(json.loads, lines):
                if event["event"] == "phase":
                    phase = event["name"]
                elif event["event"] == "page":
                    pages_done = event["done"]
                else:
                    final = event
            if before != (phase, pages_done):
                on_progress(phase, pages_done)

        try:
            while process.poll() is None:
                ram = sampler.sample()
                read_events()
                ticks += 1
                elapsed = time.perf_counter() - sampler.start
                if elapsed > settings.model_timeout_seconds:
                    limit = settings.model_timeout_seconds
                    stopped = Outcome("timeout", f"Stopped after the {limit} second limit.")
                elif settings.model_max_ram_mb and ram > settings.model_max_ram_mb:
                    limit = settings.model_max_ram_mb
                    stopped = Outcome("failed", f"Stopped for using more than {limit} MB of RAM.")
                elif ticks % 10 == 0 and folder_size(out_dir) > max_bytes:
                    limit = settings.model_max_output_mb
                    stopped = Outcome("failed", f"Stopped for writing more than {limit} MB.")
                elif ticks % 5 == 0 and cancelled():
                    stopped = Outcome("cancelled")
                if stopped:
                    break
                time.sleep(INTERVAL)
        finally:
            _stop(process)
        read_events()

    outcome = stopped or _finished(model_id, process.returncode, final, log_path)
    outcome.metrics = _metrics(sampler, final, len(pages))
    return outcome


def _finished(model_id: str, code: int, final: dict | None, log_path: Path) -> Outcome:
    if final and final["event"] == "done" and code == 0:
        return Outcome("completed", version=final["version"], warnings=final["warnings"])
    tail = log_path.read_bytes()[-4000:].decode("utf-8", "replace")
    log.warning("model failed", extra={"model": model_id, "exit_code": code, "output": tail})
    if final and final["event"] == "error":
        return Outcome("failed", f"{final['type']}: {final['message']}".rstrip(": "))
    if code == -signal.SIGKILL:
        return Outcome("failed", "The system stopped the model, most likely for lack of memory.")
    return Outcome("failed", f"The model process ended unexpectedly (exit code {code}).")


def _metrics(sampler: Sampler, final: dict | None, page_count: int) -> dict:
    step = max(1, len(sampler.samples) // MAX_SAMPLES + 1)
    metrics = {
        "peak_ram_mb": round(sampler.peak_ram, 1) or None,
        "samples": sampler.samples[::step],
        **sampler.gpu_summary(),
    }
    measured = (final or {}).get("measured")
    if not measured:
        return metrics
    load, prepare, extract = (
        measured[k] for k in ("load_seconds", "preprocess_seconds", "extract_seconds")
    )
    # Children are counted twice over, by the model process once they end and by the sampler
    # while they live. Neither view is complete, so the larger one is used.
    children = max(measured["children_cpu_seconds"], sampler.other_cpu_seconds())
    cpu = measured["own_cpu_seconds"] + children
    total = load + prepare + extract
    return metrics | {
        "load_seconds": round(load, 4),
        "preprocess_seconds": round(prepare, 4),
        "extract_seconds": round(extract, 4),
        "processing_seconds": round(prepare + extract, 4),
        "total_seconds": round(total, 4),
        "seconds_per_page": round((prepare + extract) / page_count, 5),
        "peak_ram_mb": round(max(sampler.peak_ram, measured["peak_rss_mb"] or 0), 1),
        "cpu_seconds": round(cpu, 3),
        "cpu_percent": round(100 * cpu / total, 1) if total else None,
    }
