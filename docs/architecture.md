# Architecture

```mermaid
flowchart LR
  B[Browser] -->|pages| F[Next.js frontend<br>Vercel or Docker]
  B -->|upload, start, results| A[FastAPI]
  A --> P[(PostgreSQL<br>metadata, metrics)]
  A --> S[(Storage<br>disk or S3)]
  A -->|job| R[(Redis)]
  R --> W[Worker]
  W --> P
  W --> S
  W -->|one at a time| M1[Model process<br>own environment]
```

| Part | Folder | Job |
| --- | --- | --- |
| Frontend | `frontend/` | Next.js, Tailwind, Recharts, PDF.js. Holds no state of its own. |
| API | `backend/app/` | Validates uploads, creates runs, serves results, reports and analytics, deletes old files. |
| Worker | `model-workers/pdfbench_worker/` | Runs models and measures them. |
| Catalogue | `shared/models.json` | What each model is and which extractions it supports. Used by every part. |

## Main decisions

**The browser talks to the API directly.** Uploads do not pass through Vercel, whose functions limit the size of a request body. The frontend's only server route is `/api/health`.

**Each model has its own Python environment and its own process.** Their dependencies conflict, a crash stays contained, and memory use can be read per model. The worker itself imports no model.

**Models run one after another, and a worker runs one benchmark at a time.** Parallel models would slow each other down and spoil the measurements. To handle more users, add workers. Each worker has its own queue, and all models of one benchmark run on the same worker, so they are compared on the same hardware.

**Files stay out of the database.** PostgreSQL holds metadata and measurements. PDFs and outputs live in the storage backend.

## User flow

1. **Upload.** The API checks size, type, page count, corruption and passwords, and reports whether the PDF is digital or scanned. The page suggests OCR for scans.
2. **Choose.** Extraction, pages and models. Models that cannot do the chosen extraction are listed separately, with the reason. A time estimate appears when the models have earlier runs.
3. **Wait.** `/results/<id>` shows progress per model and can cancel the benchmark. The address keeps working after the tab is closed.
4. **Compare.** The same page then shows the fastest, lightest and most accurate model, the comparison table, the outputs and the charts.
5. **Download** one file, one model's output, or everything with the report. The uploader can delete the files at once.

`/leaderboard` ranks models within one kind of extraction. `/analytics` shows charts, with filters for model, extraction, PDF kind, document type, hardware and your own runs.

## API

All paths start with `/api/v1`. A running API has interactive documentation at `/docs`.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | State of the database, storage, queue and workers |
| `GET /config`, `GET /models` | Limits, and the catalogue with what is available now |
| `POST /documents` | Upload a PDF. Returns the only copy of its `delete_token`. |
| `GET /documents/{id}`, `GET /documents/{id}/file` | Details, and the PDF |
| `POST /documents/{id}/reference` | Add a reference file. Needs the `X-Delete-Token` header. |
| `DELETE /documents/{id}` | Delete the PDF and all outputs. Needs the `X-Delete-Token` header. |
| `POST /estimates` | Expected time, from earlier runs |
| `POST /runs`, `GET /runs/{id}`, `POST /runs/{id}/cancel` | Start, follow and cancel a benchmark |
| `GET /runs/{id}/models/{model}/files/{name}` | One output file |
| `GET /runs/{id}/report.json`, `report.md`, `bundle.zip` | Reports and downloads |
| `GET /leaderboard`, `GET /analytics`, `GET /analytics/filters` | Collected measurements |

Errors look like `{"detail": {"code": "...", "message": "..."}}`.
