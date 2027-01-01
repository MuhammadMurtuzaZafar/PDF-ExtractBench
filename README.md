<div align="center">

# PDF-ExtractBench

**Compare PDF extraction and OCR tools on your own PDF files.**

An open-source benchmark for PDF to text, PDF to Markdown, table extraction and OCR.<br>
Run Docling, Marker, PyMuPDF, pdfplumber, Tesseract, PaddleOCR and more side by side, on an ordinary CPU.

[![CI](https://github.com/MuhammadMurtuzaZafar/PDF-ExtractBench/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MuhammadMurtuzaZafar/PDF-ExtractBench/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1e3f94)](LICENSE)
![Runs on CPU](https://img.shields.io/badge/runs_on-CPU-1e3f94)
![Python, FastAPI and Next.js](https://img.shields.io/badge/stack-FastAPI_%2B_Next.js-1e3f94)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/MuhammadMurtuzaZafar/PDF-ExtractBench)

[Quick start](#quick-start) · [Models](#supported-models) · [Example result](#example-result) · [Documentation](#documentation) · [Questions](#questions)

</div>

![Comparison of five OCR tools on a scanned PDF, with processing time, memory use and accuracy](docs/images/results.png)

Which PDF parser works best depends on your documents. PDF-ExtractBench lets you upload a PDF, choose what to extract, and see what each tool returns, how long it takes and how much memory it uses. You need no AI knowledge and write no code.

Every number comes from a real run on your own server. Nothing is estimated or made up, and accuracy is shown only when you supply the correct answer to compare with.

## Features

- **Seven kinds of extraction:** text, Markdown, JSON, tables, page images, OCR, or everything at once.
- **Side-by-side view:** the original PDF beside the output of any model, up to three columns.
- **Real measurements:** loading and processing time, RAM, CPU, GPU and VRAM, output size, and accuracy against a reference file.
- **Scans and diagrams:** OCR for scanned PDFs, and for words inside pictures and charts.
- **Image descriptions:** an optional small vision model describes each chart or diagram in a sentence or two.
- **Reports:** download every output, and the benchmark as Markdown, JSON or ZIP.
- **Leaderboard and analytics:** built from the benchmarks run on your own server.
- **Self-hosted:** your PDFs stay on your server and are deleted after a set time.

![A flow chart and a bar chart found in a PDF, with the text and description extracted from them](docs/images/diagrams.png)

## Supported models

| Tool | Good for | Reads scans | Setup |
| --- | --- | :---: | --- |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Very fast text, Markdown and tables from digital PDFs | | Included |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | Tables and exact word positions | | Included |
| [PDFium](https://github.com/pypdfium2-team/pypdfium2) | Fast plain text and page images | | Included |
| [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) | OCR with little memory | ✓ | Included |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) | OCR for scans and diagrams | ✓ | Included |
| [Marker](https://github.com/datalab-to/marker) | PDF to clean Markdown with tables | ✓ | 125 MB download |
| [Docling](https://github.com/docling-project/docling) | Page layout, tables and reading order | ✓ | 550 MB download |
| [Docling + Qwen3-VL](https://github.com/docling-project/docling) | Describing images, charts and diagrams | ✓ | 4.8 GB download |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | OCR for printed text in many languages | ✓ | 135 MB download |

[docs/models.md](docs/models.md) shows what each one can extract and how to add another.

## Quick start

### In your browser

Click [Open in GitHub Codespaces](https://codespaces.new/MuhammadMurtuzaZafar/PDF-ExtractBench). It is free within GitHub's monthly limits and installs nothing on your computer. [How it works](docs/codespaces.md).

### On your own machine

You need Docker with Compose.

```bash
git clone https://github.com/MuhammadMurtuzaZafar/PDF-ExtractBench.git
cd PDF-ExtractBench
cp .env.example .env
docker compose up --build
```

Open <http://localhost:3000>. Five tools work at once. Marker is installed too, and needs its model files once:

```bash
docker compose run --rm model-setup marker
```

`examples/` has a digital PDF, a scan and a PDF with diagrams to try, with reference files for measuring accuracy. To add Docling and PaddleOCR, see [Install more models](docs/models.md#install-more-models).

## Example result

OCR of `examples/sample-scanned.pdf` (2 pages) on a 4-core CPU without a GPU:

| Tool | Time per page | Peak RAM | Accuracy |
| --- | ---: | ---: | ---: |
| Marker 2.2.1 | 0.43 s | 687 MB | 99.0% |
| Tesseract 5.3.4 | 1.18 s | 280 MB | 96.2% |
| RapidOCR 3.10.1 | 2.11 s | 729 MB | 99.8% |
| Docling 2.159.2 | 3.62 s | 2.1 GB | 99.8% |
| PaddleOCR 3.8.0 | 8.73 s | 2.2 GB | 100.0% |

This is one run on one clean sample, without model loading time. It is not a general ranking: your documents can give a different order, which is why this project exists. [How the measurements work](docs/methodology.md).

## How it works

```mermaid
flowchart LR
  B[Browser] --> F[Next.js frontend]
  B --> A[FastAPI]
  A --> P[(PostgreSQL)]
  A --> S[(File storage)]
  A --> R[(Redis queue)]
  R --> W[Worker]
  W --> M[One isolated process<br>per model]
```

Models run one after another, each in its own process, so they do not slow each other down and memory can be measured for each. [Architecture](docs/architecture.md).

## Documentation

| Page | What it covers |
| --- | --- |
| [Models](docs/models.md) | What each model can do, how to add one, what has been tested |
| [Methodology](docs/methodology.md) | How time, memory and accuracy are measured |
| [Architecture](docs/architecture.md) | Parts, data flow, user flow, API |
| [Configuration](docs/configuration.md) | Limits, public and private setups |
| [GitHub Codespaces](docs/codespaces.md) | Try it or share a demo without installing anything |
| [Run it for free](docs/deploy-free.md) | Free hosting options and their limits |
| [Deploy the frontend to Vercel](docs/deploy-vercel.md) | Vercel settings and the backend connection |
| [Deploy the backend and workers](docs/deploy-worker.md) | Servers, GPU workers, S3 storage |
| [Security](docs/security.md) | Protections, and what they do not cover |

## Questions

**Which PDF extraction tool should I use?**
Start with PyMuPDF if the text in your PDF can be selected. For scans, try an OCR tool such as Tesseract, RapidOCR or PaddleOCR. For Markdown with headings and tables, compare Marker and Docling. Then run them on your own files, because results vary by document.

**Do I need a GPU?**
No. Every supported model runs on a CPU. Docling with Qwen3-VL needs about 6 GB of RAM.

**Can it convert PDF to Markdown for an LLM or RAG?**
Yes. PyMuPDF, Marker and Docling produce Markdown, and you can compare and download their output.

**Are my PDFs sent to another company?**
Not by this project. Extraction runs on the machine where you host it, without calling an outside API. In Codespaces that machine belongs to GitHub.

**Can I add my own model?**
Yes. [docs/models.md](docs/models.md) explains the steps.

## Contributing

Bug reports, new models and fixes are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains development without Docker, and the tests. If the project helps you, a star makes it easier for others to find.

## Licence

The code is under [Apache 2.0](LICENSE). The models are separate projects with their own licences. Two need attention before you offer a public service: PyMuPDF is AGPL-3.0, and the Marker weights restrict larger commercial use. `ENABLED_MODELS` lets you leave any model out.
