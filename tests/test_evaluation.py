"""Replay the shipped OCR text and guard against hidden changes in the test set."""

import json
from pathlib import Path

from evaluate_scans import summarize
from services.ocr_service import parse_document_fields

DATA = Path(__file__).resolve().parents[1] / "evaluation"


def load_rows(name):
    report = json.loads((DATA / name).read_text())
    assert summarize(report["rows"]) == report["summary"]
    return report["rows"]


def test_like_for_like():
    base = load_rows("baseline.json")
    final = load_rows("results.json")
    assert len({r["sha256"] for r in base}) == 120
    for old, new in zip(base, final, strict=True):
        assert (old["case"], old["sha256"], old["expected"]) == (
            new["case"],
            new["sha256"],
            new["expected"],
        )
        for key, value in old["expected"].items():
            if old["observed"].get(key) == value:
                assert new["observed"].get(key) == value


def test_readings_replay():
    rows = load_rows("results.json") + load_rows("fonts.json")
    assert len(rows) == 168
    for row in rows:
        assert parse_document_fields(row["text"], "Passport") == row["observed"], row[
            "case"
        ]
