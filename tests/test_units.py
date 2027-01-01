import csv
import io
import json

import pytest

from app import evaluation
from app.config import get_settings
from app.services.catalog import load_catalog
from app.services.pages import PageSelectionError, resolve_pages
from app.services.pdf_tool import PdfProblem, probe, subset
from pdfbench_worker.adapters import ADAPTERS
from pdfbench_worker.adapters.base import in_reading_order, safe_scale
from pdfbench_worker.extraction.html import html_markdown, html_tables, markdown_tables
from pdfbench_worker.extraction.render import render


def test_page_selection():
    assert resolve_pages("all", 3, 20, None, "") == [1, 2, 3]
    assert resolve_pages("first", 3, 20, 9, "") == [1, 2, 3]
    assert resolve_pages("range", 9, 20, None, "7, 1-3,2") == [1, 2, 3, 7]


@pytest.mark.parametrize("text", ["", "0", "4-2", "1-99", "a", "1-", "-3", "1-2-3", "²", "9" * 30])
def test_bad_page_ranges(text):
    with pytest.raises(PageSelectionError):
        resolve_pages("range", 9, 20, None, text)


def test_page_limit():
    with pytest.raises(PageSelectionError, match="allows 2"):
        resolve_pages("all", 3, 2, None, "")


def test_probe_and_subset(tmp_path, make_pdf):
    source = make_pdf(tmp_path / "a.pdf", pages=5)
    assert probe(source)["page_count"] == 5
    subset(source, tmp_path / "b.pdf", [2, 4])
    assert probe(tmp_path / "b.pdf")["page_count"] == 2


def test_probe_problems(tmp_path, make_pdf):
    with pytest.raises(PdfProblem) as locked:
        probe(make_pdf(tmp_path / "locked.pdf", password="secret"))
    assert locked.value.code == "password"
    (tmp_path / "bad.pdf").write_bytes(b"%PDF-1.7 not really")
    with pytest.raises(PdfProblem) as broken:
        probe(tmp_path / "bad.pdf")
    assert broken.value.code == "corrupt"


def test_catalog_matches_adapters():
    catalog = load_catalog()
    assert {m["id"] for m in catalog["models"]} == set(ADAPTERS)
    for model in catalog["models"]:
        assert set(model["modes"]) <= set(catalog["modes"])


def test_accuracy_ignores_formatting_only():
    same = evaluation.score_text("# Title\n\nSome **bold** text", "Title\nSome bold  text")
    assert same["accuracy"] == 1
    one_wrong = evaluation.score_text("abcd", "abcx")
    assert one_wrong["character_error_rate"] == 0.25
    assert evaluation.score_text("abc", "")["accuracy"] == 0


def test_table_accuracy():
    truth = [[["a", "b"], ["c", "d"]]]
    assert evaluation.score_tables(truth, truth)["accuracy"] == 1
    half = evaluation.score_tables(truth, [[["a", "b"]]])
    assert (half["cell_precision"], half["cell_recall"]) == (1, 0.5)
    assert evaluation.score_tables(truth, [])["accuracy"] == 0


def test_html_tables_with_spans():
    html = (
        "<table><tr><th rowspan=2>A</th><th colspan=2>B</th></tr>"
        "<tr><td>c</td><td>d &amp; e</td></tr></table>"
    )
    assert html_tables(html) == [[["A", "B", ""], ["", "c", "d & e"]]]
    assert "| A | B |  |" in html_markdown(html)


def test_markdown_tables_round_trip():
    source = "x\n\n| a | b\\|c |\n|---|---|\n| 1 |  |\n"
    assert markdown_tables(source) == [[["a", "b|c"], ["1", ""]]]


def test_reading_order_groups_lines():
    lines = [("right", [50, 2, 90, 12]), ("below", [0, 20, 40, 30]), ("left", [0, 0, 40, 10])]
    assert [t for t, _ in in_reading_order(lines)] == ["left", "right", "below"]


def test_huge_pages_are_scaled_down():
    side = 14400
    assert (safe_scale((side, side), 300) * side) ** 2 <= 25_000_001


def test_csv_cells_cannot_run_as_formulas(tmp_path):
    rows = [["=HYPERLINK(1)", "-3.5", "@x", "ok"]]
    result = {"pages": [], "tables": [{"page": 1, "rows": rows}], "images": []}
    names = [a["name"] for a in render(result, "tables", "png", tmp_path)]
    assert "table-01.csv" in names
    text = (tmp_path / "table-01.csv").read_text("utf-8-sig")
    assert next(csv.reader(io.StringIO(text))) == ["'=HYPERLINK(1)", "-3.5", "'@x", "ok"]
    assert json.loads((tmp_path / "tables.json").read_text())[0]["rows"] == rows


def test_storage_rejects_escaping_keys():
    from app.storage import get_storage

    for key in ("../x", "a/../../x", "/etc/passwd"):
        with pytest.raises(ValueError):
            get_storage().read(key)


def test_s3_storage(tmp_path, monkeypatch):
    moto = pytest.importorskip("moto")
    import boto3

    from app.storage import S3Storage

    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "test")
    with moto.mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="pdfbench")
        store = S3Storage("pdfbench", "app", "", "us-east-1")
        store.put_bytes("runs/1/a", b"hello")
        store.put_bytes("runs/12/a", b"other")
        assert store.read("runs/1/a") == b"hello"
        store.delete_prefix("runs/1")
        with pytest.raises(FileNotFoundError):
            store.stream("runs/1/a")
        assert store.read("runs/12/a") == b"other"


def test_model_processes_get_no_credentials(monkeypatch, tmp_path):
    from pdfbench_worker.runtime.environments import model_env

    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "s")
    env = model_env("cpu", tmp_path)
    assert not {"DATABASE_URL", "REDIS_URL", "AWS_SECRET_ACCESS_KEY"} & set(env)
    assert get_settings().database_url not in env.values()


def test_image_descriptions_reach_the_files(tmp_path):
    from pdfbench_worker.extraction.render import render

    (tmp_path / "images").mkdir()
    (tmp_path / "images/a.png").write_bytes(b"x")
    image = {"page": 1, "file": "images/a.png", "label": None, "text": ""}
    image["description"] = "A chart."
    page = {
        "number": 1, "text": "", "markdown": None, "blocks": [], "width": None, "height": None
    }
    result = {"pages": [page], "tables": [], "images": [image]}
    [found] = [a for a in render(result, "structured", "png", tmp_path) if a["kind"] == "images"]
    assert found["description"] == "A chart." and "label" not in found
    assert "A chart." in (tmp_path / "document.json").read_text()
