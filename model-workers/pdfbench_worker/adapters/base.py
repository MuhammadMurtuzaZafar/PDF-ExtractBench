"""The contract between the benchmark and a model. Standard library only, because this file is
imported inside every model's own environment."""

import importlib.metadata
import importlib.util
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

MAX_PIXELS = 25_000_000


@dataclass
class Page:
    number: int
    text: str = ""
    markdown: str | None = None
    width: float | None = None
    height: float | None = None
    # {"type": str, "text": str, "bbox": [left, top, right, bottom] | None}, in reading order
    blocks: list[dict] = field(default_factory=list)


@dataclass
class Extraction:
    pages: list[Page] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)  # {"page": int, "rows": [[str]]}
    # {"page": int, "file": str}, and if the model knows them "label" (kind of image), "text"
    # (words in it) and "description"
    images: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_table(self, page: int, rows: list[list]) -> None:
        clean = [["" if c is None else str(c).strip() for c in row] for row in rows]
        if any(cell for row in clean for cell in row):
            self.tables.append({"page": page, "rows": clean})


@dataclass
class Context:
    pdf: Path  # holds only the selected pages
    pages: list[int]  # their numbers in the original file
    mode: str
    dpi: int
    image_format: str
    out_dir: Path
    device: str  # cpu | gpu
    on_page: Callable[[int], None] = lambda done: None
    preprocess_seconds: float = 0.0

    @contextmanager
    def preprocessing(self) -> Iterator[None]:
        """Time spent here counts as page preparation instead of extraction."""
        start = time.perf_counter()
        try:
            yield
        finally:
            self.preprocess_seconds += time.perf_counter() - start

    def rendered_pages(self, dpi: int = 200) -> Iterator[tuple[int, object, float]]:
        """(page number, RGB image, pixels per point), one page at a time to keep memory low."""
        import pypdfium2

        with pypdfium2.PdfDocument(self.pdf) as document:
            for index, number in enumerate(self.pages):
                with self.preprocessing():
                    page = document[index]
                    scale = safe_scale(page.get_size(), dpi)
                    image = page.render(scale=scale).to_pil().convert("RGB")
                    page.close()
                yield number, image, scale
                self.on_page(index + 1)


def safe_scale(size: tuple[float, float], dpi: int) -> float:
    """Pixels per point for this DPI, lowered for huge pages so they cannot exhaust memory."""
    area = max(size[0] * size[1], 1)
    return min(dpi / 72, (MAX_PIXELS / area) ** 0.5)


class NotReady(Exception):
    """The model cannot run here. The message is shown to users."""


class Adapter:
    id: str
    package: str  # the distribution that gives the version number
    module: str  # must be importable for the model to count as installed
    needs_weights = False

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir

    @property
    def ready_marker(self) -> Path:
        return self.cache_dir / "ready" / self.id

    def version(self) -> str:
        return importlib.metadata.version(self.package)

    def check(self) -> None:
        """Raise NotReady when the model cannot run on this machine."""
        if importlib.util.find_spec(self.module) is None:
            raise NotReady("Not installed on this server")
        if self.needs_weights and not self.ready_marker.exists():
            raise NotReady("Model files are not downloaded on this server")

    def load(self, ctx: Context) -> None:
        """Import libraries and load weights. Timed as model loading."""

    def extract(self, ctx: Context) -> Extraction:
        raise NotImplementedError


def ocr_page(number: int, image, scale: float, lines: list[tuple[str, list | None]]) -> Page:
    """A page from OCR lines. Boxes come in pixels and leave in PDF points."""
    return Page(
        number=number,
        text="\n".join(text for text, _ in lines),
        width=round(image.width / scale, 1),
        height=round(image.height / scale, 1),
        blocks=[
            {"type": "text", "text": t, "bbox": [round(v / scale, 1) for v in b] if b else None}
            for t, b in lines
        ],
    )


def in_reading_order(lines: list[tuple[str, list]]) -> list[tuple[str, list]]:
    """Sort OCR boxes top to bottom, then left to right within the same line."""
    ordered: list[list[tuple[str, list]]] = []
    for line in sorted(lines, key=lambda item: (item[1][1] + item[1][3]) / 2):
        middle = (line[1][1] + line[1][3]) / 2
        if ordered and ordered[-1][0][1][1] <= middle <= ordered[-1][0][1][3]:
            ordered[-1].append(line)
        else:
            ordered.append([line])
    return [item for row in ordered for item in sorted(row, key=lambda i: i[1][0])]


def polygon_box(points) -> list[float]:
    xs, ys = [float(p[0]) for p in points], [float(p[1]) for p in points]
    return [min(xs), min(ys), max(xs), max(ys)]
