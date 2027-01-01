"""Adapter registry. To add a model, write an adapter, list it here and in shared/models.json."""

from pdfbench_worker.adapters import digital, documents, ocr
from pdfbench_worker.adapters.base import Adapter

ADAPTERS: dict[str, type[Adapter]] = {
    adapter.id: adapter
    for adapter in (
        digital.PyMuPDF,
        digital.PdfPlumber,
        digital.Pdfium,
        ocr.Tesseract,
        ocr.RapidOcr,
        ocr.PaddleOcr,
        documents.Docling,
        documents.DoclingVision,
        documents.Marker,
    )
}
