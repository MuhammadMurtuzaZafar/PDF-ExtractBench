"""The whole path from upload to report, with a real model."""

import io
import json
import time
import zipfile
from datetime import timedelta

import pytest
from conftest import EXAMPLES

SAMPLE = EXAMPLES / "sample.pdf"
API = "/api/v1"


def upload(client, path=SAMPLE):
    with path.open("rb") as handle:
        return client.post(f"{API}/documents", files={"file": (path.name, handle)})


@pytest.fixture(scope="session")
def ready(client):
    """Ids of the models that can run here."""
    for _ in range(120):
        models = client.get(f"{API}/models").json()
        if models["workers"]:
            return {m["id"] for m in models["models"] if m["available"]}
        time.sleep(0.5)
    pytest.fail("the local worker did not start")


def finish(client, run_id):
    for _ in range(600):
        run = client.get(f"{API}/runs/{run_id}").json()
        if run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.1)
    pytest.fail("the benchmark did not finish")


def start(client, document, **body):
    body = {"document_id": document["id"], "mode": "text", "models": ["pymupdf"], **body}
    return client.post(f"{API}/runs", json=body)


@pytest.fixture(scope="session")
def light(ready):
    if not {"pymupdf", "pdfplumber", "pypdfium2"} <= ready:
        pytest.skip("the light model environment is not installed")


def test_health_and_config(client):
    assert client.get(f"{API}/health").json()["status"] == "ok"
    limits = client.get(f"{API}/config").json()["limits"]
    assert (limits["max_pages"], limits["max_file_size_mb"]) == (3, 1)


def test_upload_reports_the_document(client):
    document = upload(client).json()
    assert (document["page_count"], document["category"]) == (2, "digital")
    assert document["info"]["metadata"]["Title"] == "River Water Quality Survey"
    file = client.get(f"{API}/documents/{document['id']}/file")
    assert file.content == SAMPLE.read_bytes()
    assert file.headers["cache-control"] == "private, no-store"


def test_upload_rejections(client, tmp_path, make_pdf):
    cases = {}
    (tmp_path / "text.pdf").write_text("hello")
    cases[tmp_path / "text.pdf"] = (415, "not_pdf")
    (tmp_path / "bad.pdf").write_bytes(b"%PDF-1.4 broken")
    cases[tmp_path / "bad.pdf"] = (422, "corrupt")
    (tmp_path / "big.pdf").write_bytes(b"%PDF-1.4" + b"0" * 1024 * 1024)
    cases[tmp_path / "big.pdf"] = (413, "file_too_large")
    (tmp_path / "huge.pdf").write_bytes(b"%PDF-1.4" + b"0" * 3 * 1024 * 1024)
    cases[tmp_path / "huge.pdf"] = (413, "file_too_large")
    cases[make_pdf(tmp_path / "locked.pdf", password="x")] = (422, "password")
    cases[make_pdf(tmp_path / "long.pdf", pages=11)] = (422, "too_many_pages")
    for path, expected in cases.items():
        answer = upload(client, path)
        assert (answer.status_code, answer.json()["detail"]["code"]) == expected, path.name


def test_oversized_chunked_upload_is_cut_off(client):
    def body():
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
        for _ in range(40):
            yield b"0" * 100_000

    answer = client.post(
        f"{API}/documents", content=body(),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert answer.status_code == 413


def test_run_rejections(client, light, tmp_path, make_pdf):
    document = upload(client, make_pdf(tmp_path / "five.pdf", pages=5)).json()
    cases = [
        ({}, "bad_pages"),
        ({"pages": {"kind": "range", "ranges": "9"}}, "bad_pages"),
        ({"mode": "ocr", "pages": {"kind": "first", "first": 1}}, "unsupported"),
        ({"models": ["nope"]}, "unknown_model"),
        ({"dpi": 9999}, "dpi_too_high"),
    ]
    for body, code in cases:
        assert start(client, document, **body).json()["detail"]["code"] == code
    assert start(client, {"id": "missing"}).status_code == 404


def test_full_benchmark(client, light):
    document = upload(client).json()
    token = {"X-Delete-Token": document["delete_token"]}
    reference = (EXAMPLES / "sample-reference.txt").read_bytes()
    url = f"{API}/documents/{document['id']}/reference"
    files = {"file": ("truth.txt", reference)}
    assert client.post(url, files=files, headers={"X-Delete-Token": "x"}).status_code == 403
    assert client.post(url, files=files, headers=token).json()["reference_kind"] == "text"

    created = start(client, document, models=["pymupdf", "pypdfium2"]).json()
    run = finish(client, created["id"])
    assert run["status"] == "completed" and run["accuracy_note"] is None
    for result in run["results"]:
        assert result["status"] == "completed"
        assert result["processing_seconds"] > 0 and result["peak_ram_mb"] > 5
        assert result["accuracy"] > 0.95
    assert set(run["winners"]) == {"fastest", "lowest_memory", "most_accurate"}

    base = f"{API}/runs/{run['id']}"
    text = client.get(f"{base}/models/pymupdf/files/text.txt")
    assert "River Water Quality Survey" in text.text
    assert client.get(f"{base}/models/pymupdf/files/../../x").status_code == 404
    assert "sample.pdf" in client.get(f"{base}/report.md").text
    bundle = zipfile.ZipFile(io.BytesIO(client.get(f"{base}/bundle.zip").content))
    assert {"report.json", "report.md", "pymupdf/text.txt"} <= set(bundle.namelist())
    assert "X-Delete-Token" not in json.dumps(json.loads(bundle.read("report.json")))

    board = client.get(f"{API}/leaderboard", params={"mode": "text"}).json()
    assert {"pymupdf", "pypdfium2"} <= {m["model"] for m in board["models"]}
    stats = client.get(f"{API}/analytics", params={"run": run["id"]}).json()
    assert stats["records"] == 2
    assert document["id"] not in json.dumps(stats) and "sample.pdf" not in json.dumps(stats)
    guess = client.post(
        f"{API}/estimates", json={"mode": "text", "models": ["pymupdf", "docling"], "page_count": 2}
    ).json()
    assert guess["models"]["pymupdf"] > 0 and guess["models"]["docling"] is None

    assert client.delete(f"{API}/documents/{document['id']}", headers=token).status_code == 204
    assert client.get(f"{API}/documents/{document['id']}/file").status_code == 410
    assert client.get(f"{base}/models/pymupdf/files/text.txt").status_code == 404
    after = client.get(base).json()
    assert after["document"]["filename"] == "deleted.pdf"
    assert after["results"][0]["processing_seconds"] > 0


def test_no_reference_means_no_accuracy(client, light):
    run = finish(client, start(client, upload(client).json()).json()["id"])
    assert run["results"][0]["accuracy"] is None and run["winners"] == {}
    assert run["accuracy_note"] == (
        "Extraction accuracy cannot be verified because reference data is unavailable."
    )


def test_tables_and_page_numbers(client, light):
    document = upload(client).json()
    csv = (EXAMPLES / "sample-tables.csv").read_bytes()
    client.post(
        f"{API}/documents/{document['id']}/reference", files={"file": ("t.csv", csv)},
        headers={"X-Delete-Token": document["delete_token"]},
    )
    body = {"mode": "tables", "models": ["pdfplumber"], "pages": {"kind": "range", "ranges": "2"}}
    run = finish(client, start(client, document, **body).json()["id"])
    result = run["results"][0]
    assert (result["accuracy"], result["table_count"]) == (1, 1)
    url = f"{API}/runs/{run['id']}/models/pdfplumber/files/tables.json"
    assert client.get(url).json()[0]["page"] == 2


def test_images(client, light):
    body = {"mode": "images", "models": ["pymupdf", "pypdfium2"], "image_format": "jpeg", "dpi": 72}
    run = finish(client, start(client, upload(client).json(), **body).json()["id"])
    for result in run["results"]:
        assert [a["name"] for a in result["artifacts"]] == ["page-001.jpeg", "page-002.jpeg"]
        url = f"{API}/runs/{run['id']}/models/{result['model_id']}/files/page-001.jpeg"
        assert client.get(url).content[:3] == b"\xff\xd8\xff"


def test_scan_warns_that_ocr_is_needed(client, light):
    document = upload(client, EXAMPLES / "sample-scanned.pdf").json()
    assert document["category"] == "scanned"
    run = finish(client, start(client, document).json()["id"])
    assert "OCR" in run["results"][0]["warnings"][0]


def test_cancel_while_queued(client, light, monkeypatch):
    from app.services import queue

    monkeypatch.setattr(queue, "enqueue", lambda *_: None)
    run = start(client, upload(client).json()).json()
    assert (run["status"], run["queue_position"]) == ("queued", 0)
    cancelled = client.post(f"{API}/runs/{run['id']}/cancel").json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["results"][0]["status"] == "cancelled"


def test_limits_per_client(client, light, monkeypatch, settings):
    from app.services import queue

    monkeypatch.setattr(queue, "enqueue", lambda *_: None)
    settings(max_active_runs_per_client=1)
    document = upload(client).json()
    first = start(client, document).json()
    assert start(client, document).json()["detail"]["code"] == "too_many_runs"
    client.post(f"{API}/runs/{first['id']}/cancel")
    settings(upload_rate_per_hour=1)
    answer = upload(client)
    assert answer.status_code == 429 and int(answer.headers["retry-after"]) > 0


def test_retention_and_lost_runs(client, light, monkeypatch):
    from app.db import Document, Run, new_session, utcnow
    from app.services import queue
    from app.services.cleanup import fail_lost_runs, purge_expired
    from app.storage import get_storage

    monkeypatch.setattr(queue, "enqueue", lambda *_: None)
    old = upload(client).json()
    lost = start(client, upload(client).json()).json()
    with new_session() as db:
        db.get(Document, old["id"]).created_at = utcnow() - timedelta(hours=25)
        run = db.get(Run, lost["id"])
        run.status, run.heartbeat_at = "running", utcnow() - timedelta(minutes=10)
        db.commit()
        assert (fail_lost_runs(db), purge_expired(db, get_storage())) == (1, 1)
    assert client.get(f"{API}/documents/{old['id']}/file").status_code == 410
    after = client.get(f"{API}/runs/{lost['id']}").json()
    assert after["status"] == "failed" and "worker stopped" in after["error"]


def test_a_restarted_worker_fails_the_run_it_left_behind(client, light, monkeypatch):
    from app.db import Run, new_session
    from app.services import queue
    from app.services.cleanup import fail_abandoned_runs

    monkeypatch.setattr(queue, "enqueue", lambda *_: None)
    models = ["pymupdf", "pdfplumber"]
    run_id = start(client, upload(client).json(), models=models).json()["id"]
    with new_session() as db:
        run = db.get(Run, run_id)
        run.status = run.results[0].status = "running"
        db.commit()
        assert fail_abandoned_runs(db, "another-worker") == 0
        assert fail_abandoned_runs(db, run.worker) == 1
    after = client.get(f"{API}/runs/{run_id}").json()
    assert after["status"] == "failed"
    assert [result["status"] for result in after["results"]] == ["failed", "cancelled"]
