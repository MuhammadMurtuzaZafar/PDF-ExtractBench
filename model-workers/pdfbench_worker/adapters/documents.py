"""Layout-aware document parsers."""

import re

from pdfbench_worker.adapters.base import Adapter, Extraction, Page
from pdfbench_worker.extraction.html import (
    html_markdown,
    html_tables,
    html_text,
)


def html_tables_to_pipes(markdown: str) -> str:
    """Some models write tables as HTML inside Markdown. Show every model's tables alike."""
    markdown = re.sub(
        r"<table\b.*?</table>", lambda m: f"\n\n{html_markdown(m[0])}\n\n", markdown, flags=re.S
    )
    wrappers = r"<div\b[^>]*>\s*<img\b[^>]*>\s*</div>|</?(div|html|body)\b[^>]*>"
    markdown = re.sub(wrappers, "", markdown)
    return re.sub(r"\n{3,}", "\n\n", markdown).strip()


class Docling(Adapter):
    id, package, module = "docling", "docling", "docling"
    needs_weights = True

    def load(self, ctx):
        from docling.datamodel.accelerator_options import AcceleratorOptions
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

        everything = ctx.mode == "structured"
        options = PdfPipelineOptions()
        options.accelerator_options = AcceleratorOptions(
            device="cuda" if ctx.device == "gpu" else "cpu"
        )
        options.ocr_options.force_full_page_ocr = ctx.mode == "ocr"
        options.do_picture_classification = everything
        options.generate_picture_images = everything
        options.images_scale = 2.0 if everything else 1.0
        self.converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
        )
        self.converter.initialize_pipeline(InputFormat.PDF)

    def extract(self, ctx):
        document = self.converter.convert(ctx.pdf).document
        result = Extraction()
        for index, number in enumerate(ctx.pages, 1):
            result.pages.append(self.page(result, document, index, number))
        if ctx.mode == "structured":
            self.save_pictures(ctx, result, document)
        ctx.on_page(len(ctx.pages))
        return result

    def page(self, result: Extraction, document, index: int, number: int) -> Page:
        from docling_core.types.doc import TableItem

        page = Page(number)
        size = document.pages[index].size if index in document.pages else None
        if size:
            page.width, page.height = round(size.width, 1), round(size.height, 1)
        # traverse_pictures: words inside diagrams and images belong to the page as well
        for item, _ in document.iterate_items(page_no=index, traverse_pictures=True):
            box = None
            if item.prov and size:
                b = item.prov[0].bbox.to_top_left_origin(size.height)
                box = [round(v, 1) for v in (b.l, b.t, b.r, b.b)]
            text = getattr(item, "text", "")
            if isinstance(item, TableItem):
                rows = [[cell.text for cell in row] for row in item.data.grid]
                result.add_table(number, rows)
                text = "\n".join(" ".join(row) for row in rows)
            page.blocks.append({"type": str(item.label.value), "text": text, "bbox": box})
        page.markdown = document.export_to_markdown(
            page_no=index, image_placeholder="", escape_html=False, traverse_pictures=True
        ).strip()
        page.text = "\n\n".join(b["text"] for b in page.blocks if b["text"])
        return page

    def save_pictures(self, ctx, result: Extraction, document) -> None:
        """Every picture as a file, with its kind (such as flow chart) and the words in it."""
        (ctx.out_dir / "images").mkdir(exist_ok=True)
        for position, picture in enumerate(document.pictures, 1):
            image = picture.get_image(document)
            if not image or not picture.prov:
                continue
            number = ctx.pages[picture.prov[0].page_no - 1]
            name = f"images/page-{number:03d}-{position}.png"
            image.save(ctx.out_dir / name)
            inside = document.iterate_items(root=picture, traverse_pictures=True)
            words = [text for item, _ in inside if (text := getattr(item, "text", ""))]
            guesses = getattr(picture.meta, "classification", None)
            label = guesses.predictions[0].class_name if guesses and guesses.predictions else None
            result.images.append({
                "page": number, "file": name,
                "label": label.replace("_", " ") if label else None, "text": "\n".join(words),
                "description": self.describe(picture, image),
            })

    def describe(self, picture, image) -> str | None:
        return None


class DoclingVision(Docling):
    """Docling, and a small vision model that describes each picture Docling finds."""

    id = "docling-vision"
    repo = "Qwen/Qwen3-VL-2B-Instruct"
    revision = "89644892e4d85e24eaac8bacfd4f463576704203"
    prompt = "Describe this image in one or two sentences. Say only what is visible."
    icon_size = 50  # PDF points, width and height. Icons are not worth the seconds each one takes.

    def load(self, ctx):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        super().load(ctx)
        source = {"pretrained_model_name_or_path": self.repo, "revision": self.revision}
        self.processor = AutoProcessor.from_pretrained(**source)
        model = AutoModelForImageTextToText.from_pretrained(**source, dtype=torch.bfloat16)
        self.vision = model.to("cuda" if ctx.device == "gpu" else "cpu").eval()

    def describe(self, picture, image):
        import torch

        box = picture.prov[0].bbox
        if max(box.width, box.height) < self.icon_size:
            return None
        image = image.convert("RGB")
        image.thumbnail((768, 768))
        content = [{"type": "image", "image": image}, {"type": "text", "text": self.prompt}]
        inputs = self.processor.apply_chat_template(
            [{"role": "user", "content": content}],
            add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt",
        ).to(self.vision.device)
        with torch.inference_mode():
            output = self.vision.generate(**inputs, max_new_tokens=120, do_sample=False)
        answer = output[0, inputs["input_ids"].shape[1]:]
        return self.processor.decode(answer, skip_special_tokens=True).strip() or None


class Marker(Adapter):
    """Marker 2 in its in-process modes, which need no separate inference server."""

    id, package, module = "marker", "marker-pdf", "marker"
    needs_weights = True

    def load(self, ctx):
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.renderers.json import JSONRenderer
        from marker.renderers.markdown import MarkdownRenderer

        self.renderers = MarkdownRenderer, JSONRenderer
        models = create_model_dict(no_server=True)
        _ = models["layout_model"].engine  # loaded lazily otherwise, inside the extraction time
        config = {
            "mode": "fast",
            "force_ocr": ctx.mode == "ocr",
            "extract_images": ctx.mode == "structured",
            "paginate_output": True,
            "disable_tqdm": True,
        }
        self.converter = PdfConverter(artifact_dict=models, config=config)

    def extract(self, ctx):
        document = self.converter.build_document(str(ctx.pdf))
        markdown_renderer, json_renderer = self.renderers
        rendered = self.converter.resolve_dependencies(markdown_renderer)(document)
        tree = self.converter.resolve_dependencies(json_renderer)(document)
        pieces = re.split(r"\n*\{(\d+)\}-{20,}\n*", rendered.markdown)
        texts = {int(n): t.strip() for n, t in zip(pieces[1::2], pieces[2::2], strict=True)}

        result = Extraction()
        for index, (number, node) in enumerate(zip(ctx.pages, tree.children, strict=True)):
            box = node.bbox
            page = Page(number, markdown=html_tables_to_pipes(texts.get(index, "")))
            page.width, page.height = round(box[2] - box[0], 1), round(box[3] - box[1], 1)
            self._blocks(result, page, node.children or [])
            page.text = "\n\n".join(b["text"] for b in page.blocks if b["text"])
            result.pages.append(page)
        if ctx.mode == "structured":
            (ctx.out_dir / "images").mkdir(exist_ok=True)
            for name, image in rendered.images.items():
                index = int(re.search(r"_page_(\d+)_", name)[1])
                file = f"images/page-{ctx.pages[index]:03d}-{len(result.images) + 1}.png"
                image.convert("RGB").save(ctx.out_dir / file)
                result.images.append({"page": ctx.pages[index], "file": file})
        ctx.on_page(len(ctx.pages))
        return result

    def _blocks(self, result, page, nodes):
        for node in nodes:
            if node.children and "content-ref" in node.html:
                self._blocks(result, page, node.children)
                continue
            if node.block_type == "Table":
                for rows in html_tables(node.html):
                    result.add_table(page.number, rows)
            box = [round(v, 1) for v in node.bbox]
            text = html_text(node.html)
            page.blocks.append({"type": node.block_type, "text": text, "bbox": box})
