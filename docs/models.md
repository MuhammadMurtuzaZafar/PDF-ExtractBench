# Models

All of these run on an ordinary CPU. The site shows which are ready on the server, and why the others are not.

| Model | Family | Text | Markdown | JSON | Tables | Images | OCR | Everything | Model files |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | `light` | yes | yes | yes | yes | yes |  | yes | No model weights |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | `light` | yes |  | yes | yes |  |  |  | No model weights |
| [PDFium](https://github.com/pypdfium2-team/pypdfium2) | `light` | yes |  |  |  | yes |  |  | No model weights |
| [Marker](https://github.com/datalab-to/marker) | `marker` | yes | yes | yes | yes |  | yes | yes | About 125 MB, downloaded once at setup |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) | `rapidocr` | yes |  | yes |  |  | yes |  | About 30 MB, bundled |
| [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) | `light` | yes |  | yes |  |  | yes |  | Language data installed with the engine |
| [Docling](https://github.com/docling-project/docling) | `docling` | yes | yes | yes | yes |  | yes | yes | About 550 MB, downloaded once at setup |
| [Docling + Qwen3-VL](https://github.com/docling-project/docling) | `docling` |  |  |  |  |  |  | yes | About 4.8 GB, downloaded once at setup |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | `paddle` | yes |  | yes |  |  | yes |  | About 135 MB, downloaded once at setup |

"Everything" returns text, tables, images and page layout in one run.

## Images and diagrams

PyMuPDF, pdfplumber and PDFium read only text that is stored in the PDF. They miss words that are part of a picture.

Tesseract, RapidOCR, PaddleOCR, Marker and Docling read words inside images and diagrams. Docling with "Everything" also saves each picture as a file, with the words found in it and its kind, such as flow chart or bar chart.

"Docling + Qwen3-VL" also describes each picture in a sentence or two. It needs about 6 GB of RAM, and on the machine below it took 5 to 8 seconds for each picture. A PDF with many pictures can reach `MODEL_TIMEOUT_SECONDS` on a slow server. Pictures smaller than 50 points in both directions are not described.

The descriptions can be wrong. SmolVLM 256M and Qwen3.5 0.8B were tried first and misread the bar chart in `examples/sample-diagrams.pdf`. Qwen3-VL 2B got its three numbers right, but that is one chart, not proof.

## Install more models

Models come in families that share one environment. Choose families in `.env`:

```bash
MODEL_ENVS=light rapidocr marker docling paddle
```

Rebuild the worker, then download the model files once:

```bash
docker compose build worker model-setup
```

```bash
docker compose run --rm model-setup docling paddle
```

```bash
docker compose up -d
```

The download step runs each model on a sample PDF, so a model that reports "ready" really works on your machine. It is the only step with internet access. Benchmarks run offline and never download anything.

The name `docling` downloads Docling only. Add image descriptions by naming that model:

```bash
docker compose run --rm model-setup docling-vision
```

Docling adds about 6 GB to the worker image and PaddleOCR about 1 GB. Marker, Tesseract and RapidOCR are small.

## What to expect

One run on the two-page samples in `examples/`, on a 4-core Xeon at 2.3 GHz without a GPU. These are single measurements, only meant to show the scale.

| Model | Processing, digital | Processing, scan | Text accuracy, digital | Text accuracy, scan | Peak RAM |
| --- | --- | --- | --- | --- | --- |
| Marker | 0.4 s | 0.7 s | 99.3% | 99.0% | 0.7 GB |
| Docling | 4.0 s | 6.8 s | 100% | 99.8% | 2.2 GB |
| PaddleOCR | 15.7 s | 15.3 s | 100% | 100% | 2.3 GB |
| RapidOCR | | 3.7 s | | 99.8% | 0.7 GB |
| Tesseract | | 1.9 s | | 96.2% | 0.3 GB |

On `examples/sample-diagrams.pdf`, all five found every word in the flow chart. Tesseract missed two of the three numbers in the bar chart.

Docling, Marker and PaddleOCR can use an NVIDIA GPU. That path, and the GPU and VRAM measurements, have not been tested on real hardware yet.

## Licences

- **PyMuPDF**: AGPL-3.0 or commercial. Installed as a separate optional environment. Check the AGPL terms before offering it as a service.
- **pdfplumber**: MIT.
- **PDFium**: BSD-3-Clause / Apache-2.0.
- **Marker**: Apache-2.0 code, OpenRAIL-M weights. The weights are free for research, personal use and small companies. Larger commercial use needs a licence.
- **RapidOCR**: Apache-2.0.
- **Tesseract OCR**: Apache-2.0.
- **Docling**: MIT.
- **Docling + Qwen3-VL**: MIT code, Apache-2.0 weights.
- **PaddleOCR**: Apache-2.0.

## Add a model

1. Add an entry to `shared/models.json`. List only extractions the model really supports.
2. Write an adapter in `model-workers/pdfbench_worker/adapters/`. It has a `load` and an `extract` method, and `digital.py` shows small examples. Register it in `adapters/__init__.py`.
3. If it needs its own packages, add `model-workers/requirements/<family>.txt`.
4. Run `python -m pdfbench_worker.runtime.setup <family>`, then the tests.

The frontend picks the model up from the catalogue.
