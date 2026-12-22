"""Synthetic report stress checks. No uploads, local profile or OCR required."""
from datetime import datetime
from io import BytesIO
from itertools import product
from types import SimpleNamespace as Row
import sys
from pathlib import Path

from flask import Flask
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.report_data import build_report
from services.report_service import render_pdf


def run():
    app = Flask(__name__)
    case_count = page_count = 0
    fixed = datetime(2026, 12, 22, 11, 30)
    doc = Row(file_hash="c"*64)
    with app.app_context():
        for demo, mode, length, n, lines in product(
            (True, False), ("detail", "summary"), (1, 25, 100, 260),
            (0, 1, 7, 21), (1, 50, 190)
        ):
            app.config["DEMO_MODE"] = demo
            body = "Example & <claim> " * length
            validations = [
                Row(status="FAIL", category="Date checks", check_name=f"Rule {i}",
                    message=f"StartV{i:03d} {body} EndV{i:03d}") for i in range(n)
            ]
            findings = [
                Row(status="WARNING", score_impact=0, check_name=f"Check {i}",
                    message=f"StartF{i:03d} {body} EndF{i:03d}") for i in range(n)
            ]
            case = Row(
                id=case_count+1, status="Reviewed", risk_level="UNRATED", reported_score=None,
                validation_results=validations, forensic_results=findings,
                face_results=[], is_watchlist_match=False, is_duplicate=False,
                recommendation="Check source", full_name="Private Applicant",
                document_number="CONFIDENTIAL", nationality=None, dob=None, expiry_date=None,
                document_type="Passport", created_at=fixed, reviewed_at=fixed,
                reviewed_by="tester", reviewer_notes="Practice note.\n"*lines + "ENDNOTES",
            )
            report = build_report(case, doc, mode)
            stream = render_pdf(report)
            pages = PdfReader(BytesIO(stream)).pages
            texts = [page.extract_text() for page in pages]
            page_count += len(texts)
            for index, text in enumerate(texts, 1):
                assert report.case in text and f"Page {index}" in text, (case.id, index)
            text = " ".join(texts)
            assert "CONFIDENTIAL" not in text and "0 / 100" not in text
            if mode == "detail":
                assert text.count("Practice note.") == lines, (case.id, lines)
                assert "ENDNOTES" in text
                for prefix in ("StartV", "EndV", "StartF", "EndF"):
                    for i in range(n):
                        assert text.count(f"{prefix}{i:03d}") == 1, (case.id, prefix, i)
            else:
                assert len(texts) == 1
                assert all(v not in text for v in ("Applicant", "Practice note.", "StartV", "tester"))
            case_count += 1
            if case_count % 12 == 0:
                print(case_count, "reports,", page_count, "pages checked", flush=True)
    print("PASS", case_count, "reports,", page_count, "pages")


if __name__ == "__main__":
    run()
