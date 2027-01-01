"""Rebuilds the sample files in this folder. Needs backend/requirements-dev.txt."""

import csv
import io
import random
from pathlib import Path

import pypdfium2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as Picture
from reportlab.platypus import (
    ListFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

HERE = Path(__file__).parent
TITLE = "River Water Quality Survey"
INTRO = (
    "Volunteers collected water samples at five stations along the river between April and "
    "September. Each sample was tested on the same day for temperature, acidity and dissolved "
    "oxygen."
)
FINDINGS = [
    "Temperature rose steadily from the first station to the last.",
    "Dissolved oxygen stayed above 7 mg/L at four of the five stations.",
    "Station E needs a second visit before the final report.",
]
ROWS = [
    ["Station", "Samples", "Temperature (C)", "pH", "Oxygen (mg/L)"],
    ["A", "12", "14.2", "7.4", "9.1"],
    ["B", "12", "15.0", "7.3", "8.8"],
    ["C", "11", "15.9", "7.5", "8.2"],
    ["D", "12", "16.7", "7.6", "7.5"],
    ["E", "9", "18.1", "7.9", "6.3"],
]
METHOD = (
    "All instruments were calibrated in the morning. Readings were taken twice and averaged. "
    "When two readings differed by more than five percent, a third reading was added."
)
NEXT = "The team will repeat the survey next year and add two stations near the harbour."


def build(target: Path) -> None:
    styles = getSampleStyleSheet()
    body, heading = styles["BodyText"], styles["Heading2"]
    picture = io.BytesIO()
    image = Image.new("RGB", (480, 160), "#dcecf7")
    draw = ImageDraw.Draw(image)
    draw.polygon([(0, 160), (0, 90), (150, 60), (300, 110), (480, 70), (480, 160)], fill="#2f7fb8")
    image.save(picture, "PNG")
    picture.seek(0)
    table = Table(ROWS, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ]))
    story = [
        Paragraph(TITLE, styles["Title"]), Paragraph(INTRO, body), Spacer(1, 8),
        Picture(picture, 360, 120), Spacer(1, 8),
        Paragraph("Main findings", heading),
        ListFlowable([Paragraph(t, body) for t in FINDINGS], bulletType="bullet"),
        PageBreak(),
        Paragraph("Measurements", heading), table, Spacer(1, 12),
        Paragraph("Method", heading), Paragraph(METHOD, body),
        Paragraph("Next steps", heading), Paragraph(NEXT, body),
    ]
    SimpleDocTemplate(
        str(target), pagesize=A4, title=TITLE, author="PDF-ExtractBench", invariant=1
    ).build(story)


STEPS = ["Collect sample", "Test in lab", "Within limits?", "Publish result"]
BARS = {"North": 42, "South": 27, "East": 61}


def flow_chart() -> Image.Image:
    image = Image.new("RGB", (1200, 300), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(30)
    for index, step in enumerate(STEPS):
        left = 20 + index * 300
        draw.rounded_rectangle((left, 100, left + 240, 200), 16, "#e8f1fa", "#1d3f8f", 4)
        draw.text((left + 120, 150), step, "black", font, anchor="mm")
        if index:
            draw.line((left - 60, 150, left - 16, 150), "black", 4)
            draw.polygon([(left - 18, 140), (left - 2, 150), (left - 18, 160)], "black")
    return image


def bar_chart() -> Image.Image:
    image = Image.new("RGB", (900, 560), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(32)
    draw.text((450, 40), "Samples per region", "black", font, anchor="mm")
    draw.line([(90, 80), (90, 480), (860, 480)], "black", 3)
    for index, (name, value) in enumerate(BARS.items()):
        left, top = 170 + index * 240, 480 - value * 6
        draw.rectangle((left, top, left + 130, 480), "#2f7fb8")
        draw.text((left + 65, top - 24), str(value), "black", font, anchor="mm")
        draw.text((left + 65, 515), name, "black", font, anchor="mm")
    return image


def build_diagrams(target: Path) -> None:
    """The words of the two figures exist only as pixels, so finding them takes OCR."""
    styles = getSampleStyleSheet()
    story = [Paragraph("How samples are handled", styles["Title"])]
    figures = [
        ("Each sample goes through four steps.", flow_chart(), 460),
        ("The east region sent the most samples.", bar_chart(), 330),
    ]
    for sentence, image, width in figures:
        data = io.BytesIO()
        image.save(data, "PNG")
        data.seek(0)
        story += [
            Paragraph(sentence, styles["BodyText"]), Spacer(1, 8),
            Picture(data, width, width * image.height / image.width), Spacer(1, 16),
        ]
    SimpleDocTemplate(
        str(target), pagesize=A4, title="How samples are handled", invariant=1
    ).build(story)


def scan(source: Path, target: Path) -> None:
    """Pictures of the pages, slightly rotated and blurred, with no stored text."""
    random.seed(7)
    pages = []
    with pypdfium2.PdfDocument(source) as document:
        for page in document:
            image = page.render(scale=150 / 72).to_pil().convert("L")
            image = image.rotate(random.uniform(-0.4, 0.4), fillcolor=250, resample=Image.BICUBIC)
            pages.append(image.filter(ImageFilter.GaussianBlur(0.5)))
    pages[0].save(target, "PDF", save_all=True, append_images=pages[1:], resolution=150, quality=80)


if __name__ == "__main__":
    build(HERE / "sample.pdf")
    build_diagrams(HERE / "sample-diagrams.pdf")
    scan(HERE / "sample.pdf", HERE / "sample-scanned.pdf")
    lines = [TITLE, INTRO, "Main findings", *FINDINGS, "Measurements"]
    lines += [" ".join(row) for row in ROWS] + ["Method", METHOD, "Next steps", NEXT]
    (HERE / "sample-reference.txt").write_text("\n".join(lines) + "\n", "utf-8")
    with (HERE / "sample-tables.csv").open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(ROWS)
