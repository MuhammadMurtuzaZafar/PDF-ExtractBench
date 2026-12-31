"""Everything that parses an untrusted PDF outside a model.

PDFium runs in a short-lived child process with memory, CPU and time limits, so a hostile or
broken file can only take that child down. PDFium is built without form filling here, and no
JavaScript or other embedded action is ever run.
"""

import json
import subprocess
import sys
from pathlib import Path

TIMEOUT_SECONDS = 45
MEMORY_BYTES = 2 * 1024**3
CPU_SECONDS = 30
SAMPLE_PAGES = 40


class PdfProblem(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


MESSAGES = {
    "password": "This PDF is password-protected. Remove the password and upload it again.",
    "corrupt": "This file is damaged or is not a valid PDF.",
    "empty": "This PDF has no pages.",
    "too_complex": "This PDF takes too much time or memory to open.",
}


def _run(*args: str) -> dict:
    command = [sys.executable, "-I", str(Path(__file__).resolve()), *args]
    try:
        done = subprocess.run(command, capture_output=True, timeout=TIMEOUT_SECONDS, env={})
    except subprocess.TimeoutExpired as error:
        raise PdfProblem("too_complex", MESSAGES["too_complex"]) from error
    try:
        answer = json.loads(done.stdout.decode("utf-8").strip().splitlines()[-1])
    except (IndexError, ValueError) as error:
        raise PdfProblem("too_complex", MESSAGES["too_complex"]) from error
    if "error" in answer:
        raise PdfProblem(answer["error"], MESSAGES[answer["error"]])
    return answer


def probe(path: Path) -> dict:
    return _run("probe", str(path))


def subset(source: Path, target: Path, pages: list[int]) -> None:
    """Write a new PDF that holds only the given 1-based pages."""
    _run("subset", str(source), str(target), ",".join(map(str, pages)))


# --- The child process -------------------------------------------------------------------------


def _limit() -> None:
    try:
        import resource
    except ImportError:  # Windows
        return
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _page_kind(page, raw) -> tuple[int, bool]:
    """(characters of stored text, whether one image covers most of the page)"""
    textpage = page.get_textpage()
    chars = len("".join(textpage.get_text_bounded().split()))
    width, height = page.get_size()
    covered = False
    for obj in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=3):
        left, bottom, right, top = obj.get_bounds()
        if (right - left) * (top - bottom) >= 0.8 * width * height:
            covered = True
            break
    return chars, covered


def _probe(pdf, raw) -> dict:
    count = len(pdf)
    if not count:
        return {"error": "empty"}
    step = max(1, count // SAMPLE_PAGES)
    sampled = list(range(0, count, step))[:SAMPLE_PAGES]
    scanned = with_text = 0
    sizes = []
    for index in sampled:
        page = pdf[index]
        chars, covered = _page_kind(page, raw)
        with_text += chars > 0
        scanned += covered
        sizes.append([round(v, 1) for v in page.get_size()])
        page.close()
    share = scanned / len(sampled)
    category = "scanned" if share >= 0.8 else "digital" if share <= 0.2 else "mixed"
    metadata = {k: v[:500] for k, v in pdf.get_metadata_dict(skip_empty=True).items()}
    return {
        "page_count": count,
        "category": category,
        "has_text_layer": with_text > 0,
        "has_scripts": raw.FPDFDoc_GetJavaScriptActionCount(pdf) > 0,
        "pdf_version": f"{pdf.get_version() / 10:.1f}" if pdf.get_version() else None,
        "first_page_size_pt": sizes[0],
        "metadata": metadata,
    }


def _main() -> dict:
    _limit()
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw

    action, source, *rest = sys.argv[1:]
    try:
        pdf = pdfium.PdfDocument(source)
    except pdfium.PdfiumError as error:
        locked = error.err_code == raw.FPDF_ERR_PASSWORD
        return {"error": "password" if locked else "corrupt"}
    try:
        if action == "probe":
            return _probe(pdf, raw)
        target, pages = rest
        with pdfium.PdfDocument.new() as new:
            new.import_pages(pdf, [int(p) - 1 for p in pages.split(",")])
            new.save(target)
        return {"ok": True}
    except pdfium.PdfiumError:
        return {"error": "corrupt"}


if __name__ == "__main__":
    try:
        print(json.dumps(_main()))
    except MemoryError:
        print(json.dumps({"error": "too_complex"}))
