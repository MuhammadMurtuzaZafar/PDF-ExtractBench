# Contributing

Issues and pull requests are welcome. For a larger change, open an issue first.

## Run it without Docker

You need Python 3.11 or newer, Node.js 22 and, for OCR, Tesseract. This uses SQLite and runs benchmarks inside the API process, so PostgreSQL and Redis are not needed.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r model-workers/requirements.txt -r backend/requirements-dev.txt
```

```bash
export PYTHONPATH=backend:model-workers QUEUE_BACKEND=local
python -m pdfbench_worker.runtime.setup light rapidocr marker
```

```bash
uvicorn app.main:app --reload --reload-dir backend
```

In a second terminal:

```bash
cd frontend && npm ci && npm run dev
```

## Checks

```bash
python -m pytest
ruff check .
```

```bash
cd frontend && npm test && npm run typecheck && npm run build
```

Tests that need a model are skipped when its environment is missing.

After changing `backend/app/db.py`, create a migration against a PostgreSQL database and read it before committing:

```bash
DATABASE_URL=postgresql://... python -m alembic -c backend/alembic.ini revision --autogenerate -m "what changed"
```

## Rules for measurements

- Never show a number that was not measured. Leave it empty instead.
- Never list an extraction that a model does not support.
- Label demo data as demo data, and keep it out of the leaderboard.

By contributing you agree that your work is licensed under Apache 2.0.
