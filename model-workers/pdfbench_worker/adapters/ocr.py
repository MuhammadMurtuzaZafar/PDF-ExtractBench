"""OCR engines. Every page is turned into an image first, digital pages included."""

import shutil

from pdfbench_worker.adapters.base import (
    Adapter,
    Extraction,
    NotReady,
    in_reading_order,
    ocr_page,
    polygon_box,
)


class Tesseract(Adapter):
    id, package, module = "tesseract", "pytesseract", "pytesseract"

    def check(self):
        super().check()
        if not shutil.which("tesseract"):
            raise NotReady("The Tesseract program is not installed on this server")

    def version(self):
        import pytesseract

        return str(pytesseract.get_tesseract_version())

    def load(self, ctx):
        import pytesseract

        self.engine = pytesseract

    def extract(self, ctx):
        result = Extraction()
        for number, image, scale in ctx.rendered_pages(dpi=300):
            data = self.engine.image_to_data(image, output_type=self.engine.Output.DICT)
            lines: dict[tuple, list[int]] = {}
            for i, word in enumerate(data["text"]):
                if word.strip():
                    key = tuple(data[k][i] for k in ("block_num", "par_num", "line_num"))
                    lines.setdefault(key, []).append(i)
            found = []
            for words in lines.values():
                left = min(data["left"][i] for i in words)
                top = min(data["top"][i] for i in words)
                right = max(data["left"][i] + data["width"][i] for i in words)
                bottom = max(data["top"][i] + data["height"][i] for i in words)
                text = " ".join(data["text"][i] for i in words)
                found.append((text, [left, top, right, bottom]))
            result.pages.append(ocr_page(number, image, scale, found))
        return result


class RapidOcr(Adapter):
    id, package, module = "rapidocr", "rapidocr", "rapidocr"

    def load(self, ctx):
        import numpy
        from rapidocr import RapidOCR

        self.array = numpy.asarray
        self.engine = RapidOCR(params={"Global.log_level": "error"})

    def extract(self, ctx):
        result = Extraction()
        for number, image, scale in ctx.rendered_pages():
            found = self.engine(self.array(image)[:, :, ::-1])  # RGB to BGR
            boxes = found.boxes if found.boxes is not None else []
            lines = [(t, polygon_box(b)) for t, b in zip(found.txts or (), boxes, strict=True)]
            result.pages.append(ocr_page(number, image, scale, in_reading_order(lines)))
        return result


class PaddleOcr(Adapter):
    id, package, module = "paddleocr", "paddleocr", "paddleocr"
    needs_weights = True

    def load(self, ctx):
        import numpy
        from paddleocr import PaddleOCR

        self.array = numpy.asarray
        self.engine = PaddleOCR(
            device=ctx.device,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def extract(self, ctx):
        result = Extraction()
        for number, image, scale in ctx.rendered_pages():
            found = self.engine.predict(self.array(image)[:, :, ::-1].copy())[0]
            pairs = zip(found["rec_texts"], found["rec_polys"], strict=True)
            lines = [(t, polygon_box(b)) for t, b in pairs if t.strip()]
            result.pages.append(ocr_page(number, image, scale, in_reading_order(lines)))
        return result
