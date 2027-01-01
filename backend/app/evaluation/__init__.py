"""Accuracy against a reference the user supplied. Without a reference there is no score."""

import csv
import io
import json
import re
import unicodedata
from collections import Counter

from rapidfuzz.distance import Levenshtein

UNAVAILABLE = (
    "Extraction accuracy cannot be verified because reference data is unavailable."
)
MAX_REFERENCE_BYTES = 5 * 1024 * 1024
TEXT_SUFFIXES = {".txt": "text", ".md": "text", ".csv": "tables", ".json": "tables"}

_RULES = [
    (re.compile(r"<!--.*?-->", re.S), " "),
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), " "),  # images
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),  # links
    (re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$", re.M), " "),  # table rules
    (re.compile(r"<br\s*/?>", re.I), " "),
    (re.compile(r"^\s{0,3}(#{1,6}|>|[-*+])\s+", re.M), ""),  # headings, quotes, bullets
    (re.compile(r"(\*\*|__|`+|~~)"), ""),
    (re.compile(r"\\([\\`*_{}\[\]()#+\-.!|<>&])"), r"\1"),
    (re.compile(r"\|"), " "),
]


def normalize(text: str) -> str:
    """Remove differences of formatting, so only the words and characters are compared."""
    text = unicodedata.normalize("NFKC", text)
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return " ".join(text.split())


def _f1(expected: Counter, found: Counter) -> tuple[float, float, float]:
    hits = sum((expected & found).values())
    precision = hits / found.total() if found else 0.0
    recall = hits / expected.total() if expected else 0.0
    score = 2 * precision * recall / (precision + recall) if hits else 0.0
    return precision, recall, score


def score_text(reference: str, output: str) -> dict:
    expected, found = normalize(reference), normalize(output)
    expected_words, found_words = expected.split(), found.split()
    cer = Levenshtein.distance(expected, found) / len(expected)
    wer = Levenshtein.distance(expected_words, found_words) / len(expected_words)
    _, _, word_f1 = _f1(Counter(expected_words), Counter(found_words))
    return {
        "metric": "character_accuracy",
        "accuracy": round(max(0.0, 1 - cer), 4),
        "character_error_rate": round(cer, 4),
        "word_error_rate": round(wer, 4),
        "word_f1": round(word_f1, 4),
    }


def score_tables(reference: list[list[list[str]]], output: list[list[list[str]]]) -> dict:
    """Cell F1. Counts a cell as right when its text appears in the output's cells."""

    def cells(tables):
        found = (normalize(cell) for table in tables for row in table for cell in row)
        return Counter(cell for cell in found if cell)

    precision, recall, score = _f1(cells(reference), cells(output))
    return {
        "metric": "table_cell_f1",
        "accuracy": round(score, 4),
        "cell_precision": round(precision, 4),
        "cell_recall": round(recall, 4),
    }


def parse_reference(kind: str, suffix: str, data: bytes):
    """Read and check a reference file. Raises ValueError with a message for the user."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("The reference file must be UTF-8 text.") from error
    if kind == "text":
        if not normalize(text):
            raise ValueError("The reference file has no text.")
        return text
    if suffix == ".csv":
        tables = [[row for row in csv.reader(io.StringIO(text)) if row]]
    else:
        try:
            tables = json.loads(text)
        except ValueError as error:
            raise ValueError("The reference file is not valid JSON.") from error
        valid = isinstance(tables, list) and all(
            isinstance(t, list) and all(isinstance(r, list) for r in t) for t in tables
        )
        if not valid:
            raise ValueError("JSON tables must be a list of tables, each a list of rows.")
        tables = [[["" if c is None else str(c) for c in r] for r in t] for t in tables]
    if not any(normalize(c) for t in tables for r in t for c in r):
        raise ValueError("The reference file has no table cells.")
    return tables


def reference_applies(kind: str | None, mode: str) -> bool:
    if kind == "tables":
        return mode == "tables"
    return kind == "text" and mode in ("text", "markdown", "json", "ocr", "structured")
