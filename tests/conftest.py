import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "model-workers")]
DATA = Path(tempfile.mkdtemp(prefix="pdfbench-tests-"))
os.environ |= {
    "DATABASE_URL": f"sqlite:///{DATA}/test.db",
    "QUEUE_BACKEND": "local",
    "STORAGE_DIR": str(DATA / "storage"),
    "MODEL_CACHE_DIR": str(DATA / "models"),
    "MODEL_ENVS_DIR": os.environ.get("MODEL_ENVS_DIR", str(ROOT / ".venvs")),
    "BENCHMARK_DEVICE": "cpu",
    "UPLOAD_RATE_PER_HOUR": "10000",
    "RUN_RATE_PER_HOUR": "10000",
    "MAX_PAGES": "3",
    "MAX_DOCUMENT_PAGES": "10",
    "MAX_FILE_SIZE_MB": "1",
}

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

EXAMPLES = ROOT / "examples"


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def settings(monkeypatch):
    """Change settings for one test: settings(max_pages=1)"""
    from app.config import get_settings

    def change(**values):
        for name, value in values.items():
            monkeypatch.setattr(get_settings(), name, value)

    return change


@pytest.fixture(scope="session")
def make_pdf():
    from reportlab.pdfgen import canvas

    def make(path: Path, pages: int = 1, password: str | None = None) -> Path:
        pdf = canvas.Canvas(str(path), encrypt=password)
        for number in range(1, pages + 1):
            pdf.drawString(72, 700, f"Text on page {number}")
            pdf.showPage()
        pdf.save()
        return path

    return make
