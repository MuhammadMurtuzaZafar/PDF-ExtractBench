"""The process runner, exercised with small fake models so every ending can be forced."""

import textwrap

import pytest

from pdfbench_worker.benchmark import runner

FAKE = """
import json, os, subprocess, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[-1]).read_text())
events = open(job["events"], "a", buffering=1)
emit = lambda **e: events.write(json.dumps(e) + "\\n")
"""


@pytest.fixture
def fake(tmp_path, monkeypatch, make_pdf):
    def run(body: str, cancelled=lambda: False):
        script = tmp_path / "python"
        code = tmp_path / "fake.py"
        code.write_text(FAKE + textwrap.dedent(body))
        script.write_text(f'#!/bin/sh\nexec python3 "{code}" "$@"\n')
        script.chmod(0o755)
        monkeypatch.setattr(runner, "python_for", lambda env: str(script))
        seen = []
        outcome = runner.run_model(
            "pymupdf", make_pdf(tmp_path / "a.pdf"), [1], "text",
            {"dpi": 72, "image_format": "png"}, "cpu", tmp_path / "run",
            lambda phase, done: seen.append((phase, done)), cancelled,
        )
        return outcome, seen

    return run


def test_timeout_kills_the_whole_tree(fake, settings, tmp_path):
    settings(model_timeout_seconds=1)
    mark = tmp_path / "survivor"
    outcome, _ = fake(f"""
        subprocess.Popen([sys.executable, "-c",
            "import time; time.sleep(2.5); open({str(mark)!r}, 'w')"])
        time.sleep(30)
    """)
    assert outcome.status == "timeout"
    import time

    time.sleep(2.5)
    assert not mark.exists()


def test_cancel(fake):
    outcome, _ = fake("time.sleep(30)", cancelled=lambda: True)
    assert outcome.status == "cancelled"


def test_memory_limit(fake, settings):
    settings(model_max_ram_mb=150)
    outcome, _ = fake("x = bytearray(400 * 1024 * 1024); time.sleep(30)")
    assert outcome.status == "failed" and "150 MB" in outcome.error
    assert outcome.metrics["peak_ram_mb"] > 150


def test_crash_is_reported(fake):
    outcome, _ = fake("os.abort()")
    assert outcome.status == "failed" and "unexpectedly" in outcome.error


def test_measurements(fake):
    outcome, seen = fake("""
        emit(event="phase", name="extracting")
        x = b"1" * (200 * 1024 * 1024)
        end = time.time() + 1
        while time.time() < end: pass
        emit(event="page", done=1)
        cpu = time.process_time()
        emit(event="done", version="1", warnings=[], measured={
            "load_seconds": 0.5, "preprocess_seconds": 0.25, "extract_seconds": 0.75,
            "own_cpu_seconds": 1.5, "children_cpu_seconds": 0.0, "peak_rss_mb": None})
    """)
    m = outcome.metrics
    assert outcome.status == "completed" and seen[-1] == ("extracting", 1)
    assert (m["processing_seconds"], m["total_seconds"], m["cpu_percent"]) == (1.0, 1.5, 100.0)
    assert 200 < m["peak_ram_mb"] < 400
    assert max(s["cpu_percent"] for s in m["samples"]) > 60
    assert m["peak_vram_mb"] is None or m["vram_source"]
