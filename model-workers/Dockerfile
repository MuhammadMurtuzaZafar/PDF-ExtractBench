# Build from the repository root: docker build -f model-workers/Dockerfile .
# MODEL_ENVS chooses which model families are installed. See docs/models.md.
FROM python:3.12-slim-bookworm
ARG MODEL_ENVS="light rapidocr marker"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/srv/backend:/srv/model-workers \
    MODEL_ENVS_DIR=/opt/model-envs MODEL_CACHE_DIR=/models UV_LINK_MODE=copy
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr libgl1 libglib2.0-0 libgomp1 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
COPY model-workers/requirements.txt model-workers/requirements.txt
RUN pip install --no-cache-dir -r model-workers/requirements.txt
COPY backend backend
COPY shared shared
COPY examples examples
COPY model-workers model-workers
RUN DATABASE_URL=sqlite:// python -m pdfbench_worker.runtime.setup --install-only $MODEL_ENVS \
 && rm -rf /root/.cache
RUN useradd --uid 10001 --create-home app && mkdir -p /data/storage /models && chown -R app /data /models
USER app
CMD ["python", "-m", "pdfbench_worker.worker"]
