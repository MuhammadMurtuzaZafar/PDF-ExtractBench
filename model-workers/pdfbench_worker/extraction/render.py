"""Turns one extraction into the files a user can view and download."""

import csv
import io
import json
import re
from pathlib import Path

from pdfbench_worker.extraction.html import table_markdown

BOM = "\ufeff"  # lets Excel open the CSV as UTF-8


def _join_text(pages: list[dict]) -> str:
    return "\n\n".join(p["text"].strip() for p in pages if p["text"].strip()) + "\n"


def _join_markdown(pages: list[dict]) -> str:
    parts = []
    for page in pages:
        body = page["markdown"] if page["markdown"] is not None else page["text"]
        parts.append(f"<!-- page {page['number']} -->\n\n{body.strip()}")
    return "\n\n".join(parts) + "\n"


def _json_document(result: dict, mode: str) -> dict:
    pages = []
    for page in result["pages"]:
        size = {k: page[k] for k in ("width", "height") if page[k] is not None}
        entry = {"page": page["number"], **size, "text": page["text"]}
        if mode in ("json", "structured"):
            entry["blocks"] = [{"order": i, **b} for i, b in enumerate(page["blocks"], 1)]
        pages.append(entry)
    document = {"units": "PDF points, origin at the top left", "pages": pages}
    if mode in ("json", "structured"):
        document["tables"] = result["tables"]
    if mode == "structured":
        document["images"] = result["images"]
    return document


def _csv_safe(cell: str) -> str:
    """Stop spreadsheet programs from running a cell as a formula."""
    number = re.fullmatch(r"[+-]?[\d.,\s]+%?", cell)
    if cell.startswith(("=", "+", "-", "@", "\t", "\r")) and not number:
        return "'" + cell
    return cell


def render(result: dict, mode: str, image_format: str, folder: Path) -> list[dict]:
    """Write the files and return their descriptions."""
    artifacts: list[dict] = []

    def add(name: str, kind: str, format_: str, **extra) -> None:
        size = (folder / name).stat().st_size
        artifacts.append({"name": name, "kind": kind, "format": format_, "size": size, **extra})

    def write(name: str, kind: str, format_: str, content: str) -> None:
        (folder / name).write_text(content, "utf-8", errors="replace")
        add(name, kind, format_)

    pages, tables = result["pages"], result["tables"]
    if mode in ("text", "ocr", "structured"):
        write("text.txt", "text", "txt", _join_text(pages))
    if mode in ("text", "markdown", "ocr", "structured"):
        write("document.md", "markdown", "md", _join_markdown(pages))
    if mode in ("text", "json", "ocr", "structured"):
        data = json.dumps(_json_document(result, mode), ensure_ascii=False, indent=2)
        write("document.json", "json", "json", data)
    if mode in ("tables", "json", "structured"):
        write("tables.json", "tables", "json", json.dumps(tables, ensure_ascii=False, indent=2))
    if mode in ("tables", "structured"):
        titled = [
            f"## Table {i} (page {t['page']})\n\n{table_markdown(t['rows'])}"
            for i, t in enumerate(tables, 1)
        ]
        write("tables.md", "tables", "md", "\n\n".join(titled) + "\n")
        for i, table in enumerate(tables, 1):
            name = f"table-{i:02d}.csv"
            content = io.StringIO()
            csv.writer(content).writerows([_csv_safe(c) for c in r] for r in table["rows"])
            (folder / name).write_bytes((BOM + content.getvalue()).encode("utf-8", "replace"))
            add(name, "tables", "csv", page=table["page"])
    for image in result["images"]:
        format_ = "png" if image["file"].endswith(".png") else image_format
        found = {k: image[k] for k in ("label", "text", "description") if image.get(k)}
        add(image["file"], "images", format_, page=image["page"], **found)
    return artifacts


def comparable_text(result: dict, mode: str) -> str:
    """What the accuracy score reads: Markdown where structure was asked for, text otherwise."""
    if mode == "markdown":
        return _join_markdown(result["pages"])
    return _join_text(result["pages"])
