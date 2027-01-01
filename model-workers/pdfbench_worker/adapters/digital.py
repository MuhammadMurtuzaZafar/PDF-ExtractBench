"""Models that read the text stored in the PDF. None of them can read a scanned page."""

from pdfbench_worker.adapters.base import Adapter, Context, Extraction, Page, safe_scale

NO_TEXT = "No stored text was found. This looks like a scan, so an OCR model is needed."
MAX_EMBEDDED_IMAGES = 200


def warn_if_empty(ctx: Context, result: Extraction) -> Extraction:
    if ctx.mode not in ("images", "tables") and not any(p.text.strip() for p in result.pages):
        result.warnings.append(NO_TEXT)
    return result


class PyMuPDF(Adapter):
    id, package, module = "pymupdf", "pymupdf", "pymupdf"

    def load(self, ctx):
        import pymupdf

        self.pymupdf = pymupdf
        pymupdf.TOOLS.mupdf_display_errors(False)
        if ctx.mode in ("markdown", "structured"):
            import pymupdf4llm

            self.to_markdown = pymupdf4llm.to_markdown

    def extract(self, ctx):
        result = Extraction()
        with self.pymupdf.open(ctx.pdf) as document:
            for index, number in enumerate(ctx.pages):
                page = document[index]
                if ctx.mode == "images":
                    self._render(ctx, result, page, number)
                else:
                    self._read(ctx, result, page, number)
                ctx.on_page(index + 1)
            if ctx.mode in ("markdown", "structured"):
                # Without use_ocr=False this library quietly calls Tesseract on scanned pages.
                chunks = self.to_markdown(
                    document, page_chunks=True, use_ocr=False, show_progress=False
                )
                for page, chunk in zip(result.pages, chunks, strict=True):
                    page.markdown = chunk["text"].strip()
        return warn_if_empty(ctx, result)

    def _render(self, ctx, result, page, number):
        scale = safe_scale((page.rect.width, page.rect.height), ctx.dpi)
        pixmap = page.get_pixmap(matrix=self.pymupdf.Matrix(scale, scale), alpha=False)
        name = f"page-{number:03d}.{ctx.image_format}"
        pixmap.save(ctx.out_dir / name, output=ctx.image_format)
        result.images.append({"page": number, "file": name})

    def _read(self, ctx, result, page, number):
        out = Page(number, width=round(page.rect.width, 1), height=round(page.rect.height, 1))
        result.pages.append(out)
        if ctx.mode != "tables":
            out.text = page.get_text(sort=True).strip()
        if ctx.mode in ("json", "structured"):
            for x0, y0, x1, y1, text, _, kind in page.get_text("blocks", sort=True):
                if kind == 0 and text.strip():
                    box = [round(v, 1) for v in (x0, y0, x1, y1)]
                    out.blocks.append({"type": "text", "text": text.strip(), "bbox": box})
        if ctx.mode in ("json", "structured", "tables"):
            for table in page.find_tables().tables:
                result.add_table(number, table.extract())
        if ctx.mode == "structured":
            self._embedded_images(ctx, result, page, number)

    def _embedded_images(self, ctx, result, page, number):
        for position, item in enumerate(page.get_images(full=True), 1):
            if len(result.images) >= MAX_EMBEDDED_IMAGES:
                return
            if item[2] * item[3] > 50_000_000:
                result.warnings.append(f"Page {number}: a very large image was skipped.")
                continue
            pixmap = self.pymupdf.Pixmap(page.parent, item[0])
            if pixmap.colorspace is None:
                continue  # a stencil mask, not a picture
            if pixmap.colorspace.n > 3 or pixmap.alpha:
                pixmap = self.pymupdf.Pixmap(self.pymupdf.csRGB, pixmap)
            if pixmap.alpha:
                pixmap = self.pymupdf.Pixmap(pixmap, 0)
            (ctx.out_dir / "images").mkdir(exist_ok=True)
            name = f"images/page-{number:03d}-{position}.png"
            pixmap.save(ctx.out_dir / name)
            result.images.append({"page": number, "file": name})


class PdfPlumber(Adapter):
    id, package, module = "pdfplumber", "pdfplumber", "pdfplumber"

    def load(self, ctx):
        import pdfplumber

        self.open = pdfplumber.open

    def extract(self, ctx):
        result = Extraction()
        with self.open(ctx.pdf) as document:
            for index, number in enumerate(ctx.pages):
                page = document.pages[index]
                out = Page(number, width=float(page.width), height=float(page.height))
                result.pages.append(out)
                if ctx.mode != "tables":
                    out.text = page.extract_text() or ""
                if ctx.mode == "json":
                    for line in page.extract_text_lines(return_chars=False):
                        box = [round(line[k], 1) for k in ("x0", "top", "x1", "bottom")]
                        out.blocks.append({"type": "line", "text": line["text"], "bbox": box})
                if ctx.mode in ("json", "tables"):
                    for rows in page.extract_tables():
                        result.add_table(number, rows)
                page.close()
                ctx.on_page(index + 1)
        return warn_if_empty(ctx, result)


class Pdfium(Adapter):
    id, package, module = "pypdfium2", "pypdfium2", "pypdfium2"

    def load(self, ctx):
        import pypdfium2

        self.pdfium = pypdfium2
        if ctx.mode == "images":
            import PIL.Image  # noqa: F401

    def extract(self, ctx):
        result = Extraction()
        with self.pdfium.PdfDocument(ctx.pdf) as document:
            for index, number in enumerate(ctx.pages):
                page = document[index]
                if ctx.mode == "images":
                    scale = safe_scale(page.get_size(), ctx.dpi)
                    name = f"page-{number:03d}.{ctx.image_format}"
                    page.render(scale=scale).to_pil().convert("RGB").save(ctx.out_dir / name)
                    result.images.append({"page": number, "file": name})
                else:
                    width, height = page.get_size()
                    text = page.get_textpage().get_text_bounded().replace("\r\n", "\n").strip()
                    result.pages.append(Page(number, text, None, round(width, 1), round(height, 1)))
                page.close()
                ctx.on_page(index + 1)
        return warn_if_empty(ctx, result)
