"""The downloadable benchmark report and the ZIP bundles."""

import json
import re
import tempfile
import zipfile
from typing import IO

from app.db import utcnow
from app.schemas import RunOut
from app.storage import Storage, artifact_key

LIMITATIONS = [
    "Each model ran once, in its own process, one after another on the same machine.",
    "Processing time is page preparation plus extraction. Model loading is reported separately.",
    "Peak RAM covers the model's whole process tree, including Python and its libraries.",
    "CPU use is relative to one core, so 400% means four cores were fully busy.",
    "Results from different machines or different documents are not directly comparable.",
]


def report_json(run: RunOut) -> dict:
    data = run.model_dump(mode="json", exclude={"queue_position"})
    for result in data["results"]:
        result.pop("phase")
        result.pop("pages_done")
    return {
        "report": "PDF-ExtractBench benchmark report",
        "generated_at": utcnow().isoformat(),
        "measurement_notes": LIMITATIONS,
        **data,
    }


def _cell(value) -> str:
    return re.sub(r"\s+", " ", str(value)).replace("|", "\\|")


def _table(header: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    return lines + ["| " + " | ".join(map(_cell, row)) + " |" for row in rows] + [""]


def _num(value, unit: str = "", digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:,.{digits}f}{unit}"


def report_markdown(run: RunOut) -> str:
    doc, hw = run.document, run.hardware or {}
    lines = ["# Benchmark report", "", f"Generated {utcnow():%Y-%m-%d %H:%M} UTC", ""]
    lines += ["## Document", ""]
    lines += _table(
        ["Property", "Value"],
        [
            ["File", doc.filename],
            ["Size", f"{doc.size_bytes / 1024**2:.2f} MB"],
            ["Pages in file", doc.page_count],
            ["Pages tested", ", ".join(map(str, run.pages))],
            ["Kind", doc.category],
            ["Extraction", run.mode],
            ["Status", run.status],
        ],
    )
    lines += ["## Hardware", ""]
    lines += _table(
        ["Part", "Value"],
        [
            ["CPU", f"{hw.get('cpu', 'unknown')} ({hw.get('cores', '?')} cores)"],
            ["RAM", f"{hw.get('ram_gb', '?')} GB"],
            ["GPU", ", ".join(g["name"] for g in hw.get("gpus", [])) or "none"],
            ["System", hw.get("os", "unknown")],
        ],
    )
    lines += ["## Measurements", ""]
    lines += _table(
        ["Model", "Version", "Status", "Load", "Processing", "Per page", "Peak RAM", "CPU",
         "GPU", "Peak VRAM", "Accuracy"],
        [
            [
                r.model_name, r.model_version or "n/a", r.status, _num(r.load_seconds, " s"),
                _num(r.processing_seconds, " s"), _num(r.seconds_per_page, " s", 3),
                _num(r.peak_ram_mb, " MB", 0), _num(r.cpu_percent, "%", 0),
                _num(r.gpu_percent, "%", 0), _num(r.peak_vram_mb, " MB", 0),
                "n/a" if r.accuracy is None
                else f"{r.accuracy:.1%} ({r.accuracy_detail['metric']})",
            ]
            for r in run.results
        ],
    )
    if run.accuracy_note:
        lines += [run.accuracy_note, ""]
    problems = [f"- {r.model_name}: {_cell(r.error)}" for r in run.results if r.error]
    problems += [f"- {r.model_name}: {_cell(w)}" for r in run.results for w in r.warnings or []]
    if problems:
        lines += ["## Errors and warnings", "", *problems, ""]
    lines += ["## How to read this", "", *(f"- {note}" for note in LIMITATIONS), ""]
    return "\n".join(lines)


def build_zip(run: RunOut, storage: Storage, model_id: str | None = None) -> IO[bytes]:
    """One model's outputs, or everything with the report. Spills to disk when large."""
    spool = tempfile.SpooledTemporaryFile(max_size=16 * 1024**2)  # noqa: SIM115
    with zipfile.ZipFile(spool, "w", zipfile.ZIP_DEFLATED) as bundle:
        if model_id is None:
            report = report_json(run)
            bundle.writestr("report.json", json.dumps(report, indent=2, ensure_ascii=False))
            bundle.writestr("report.md", report_markdown(run))
        for result in run.results:
            if model_id not in (None, result.model_id):
                continue
            folder = f"{result.model_id}/" if model_id is None else ""
            for artifact in result.artifacts or []:
                key = artifact_key(run.id, result.model_id, artifact["name"])
                with bundle.open(folder + artifact["name"], "w") as entry:
                    for chunk in storage.stream(key)[1]:
                        entry.write(chunk)
    spool.seek(0)
    return spool
