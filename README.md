# PDF-ExtractBench

Upload a PDF, choose what to extract, run several extraction models on it, and compare their output, speed and memory use side by side.

No AI knowledge is needed to use it. Every number comes from a real run on your own server: nothing is estimated or made up, and accuracy is shown only when you supply the correct answer to compare with.

![Results page comparing two OCR models](docs/images/results.png)

## What it does

- **Extracts** text, Markdown, JSON, tables, page images, OCR text, or everything at once.
- **Compares** 9 choices that run on an ordinary CPU: PyMuPDF, pdfplumber, PDFium, Marker, Tesseract, RapidOCR, Docling, Docling with Qwen3-VL, and PaddleOCR.
- **Reads** scans, and the words inside images and diagrams. Docling also tells what kind of picture it found, such as a flow chart, and can describe it with a small vision model.
- **Measures** loading and processing time, RAM, CPU, GPU and VRAM, output size, and accuracy against a reference file.
- **Shows** the original PDF beside any model's output, and up to three columns at once.
- **Downloads** every output, plus a benchmark report as Markdown, JSON or ZIP.
- **Collects** a leaderboard and analytics from the benchmarks run on your server.

## Start it

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/MuhammadMurtuzaZafar/PDF-ExtractBench)

The button runs everything in your browser, free within GitHub's monthly limits: [how it works](docs/codespaces.md).

To run it on your own machine, you need Docker with Compose.

```bash
git clone https://github.com/MuhammadMurtuzaZafar/PDF-ExtractBench.git
cd PDF-ExtractBench
cp .env.example .env
docker compose up --build
```

Open <http://localhost:3000>. `examples/` has a digital PDF, a scan and a PDF with diagrams to try, with reference files for measuring accuracy.

Five models work at once. Marker is installed too, and needs its model files (about 125 MB) once:

```bash
docker compose run --rm model-setup marker
```

[docs/models.md](docs/models.md) explains how to add Docling and PaddleOCR.

## Documentation

| Page | What it covers |
| --- | --- |
| [Architecture](docs/architecture.md) | Parts, data flow, user flow, API |
| [Models](docs/models.md) | What each model can do, how to add one, what has been tested |
| [Methodology](docs/methodology.md) | How time, memory and accuracy are measured |
| [Configuration](docs/configuration.md) | Limits, public and private setups |
| [GitHub Codespaces](docs/codespaces.md) | Try it or share a demo without installing anything |
| [Deploy the frontend to Vercel](docs/deploy-vercel.md) | Vercel settings and the backend connection |
| [Deploy the backend and workers](docs/deploy-worker.md) | Servers, GPU workers, S3 storage |
| [Run it for free](docs/deploy-free.md) | Free hosting options and their limits |
| [Security](docs/security.md) | Protections, and what they do not cover |
| [Contributing](CONTRIBUTING.md) | Development without Docker, tests |

## Licence

The code is under [Apache 2.0](LICENSE). The models are separate projects with their own licences. Two need attention before you offer a public service: PyMuPDF is AGPL-3.0, and the Marker weights restrict larger commercial use. `ENABLED_MODELS` lets you leave any model out.
