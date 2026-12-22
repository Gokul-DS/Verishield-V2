"""Validate rendered text and response types for both report formats."""
from datetime import datetime
from io import BytesIO

import pytest
from pypdf import PdfReader

from database import db
from models.audit_log import AuditLog
from models.forensic_result import ForensicResult
from models.screening import Screening
from models.validation_result import ValidationResult
from services.report_data import mask_doc_number
from test_live_screening import live, provision
from test_queue import seed


def pages(response):
    assert response.mimetype == "application/pdf"
    assert "attachment" in response.headers["Content-Disposition"]
    return [page.extract_text() for page in PdfReader(BytesIO(response.data)).pages]


@pytest.fixture
def record(live, monkeypatch):
    seed(monkeypatch, [("Pending Review", 0)])
    case = db.session.get(Screening, 101)
    case.document_number = "TXABC123XY"
    case.nationality = "PrivatePlace"
    case.risk_level = "UNRATED"
    case.recommendation = "Check <printed> dates & case evidence."
    case.dob = "1999-09-29"
    case.expiry_date = "2020-01-01"
    db.session.add(ValidationResult(
        screening_id=101, check_name="Expiry <check>", category="Dates & claims",
        status="FAIL", message="Date expired. PrivateClaim", score_impact=0,
    ))
    db.session.add(ForensicResult(
        screening_id=101, check_name="Print", status="INFO",
        message="PrivateFinding", score_impact=0,
    ))
    db.session.commit()
    return live


def test_exporter_is_not_reviewer(record):
    html = record.get("/report/101").text
    pdf = " ".join(pages(record.get("/report/101/download")))
    assert "Check &lt;printed&gt; dates &amp; case evidence." in html
    assert "Check <printed> dates & case evidence." in pdf
    for text in (html, pdf):
        assert "UNRATED" in text and "0 / 100" not in text
        assert "Reviewed by" in text and "Not recorded" in text
        assert "admin" not in text.lower()
        assert "TX******XY" in text and "TXABC123XY" not in text
        assert "No external database queried" in text
        assert "expired" in text and "2020-01-01" in text
        assert "PrivateFinding" in text


def test_summary_excludes_personal_and_free_text(record):
    case = db.session.get(Screening, 101)
    case.reviewed_by = "private_officer"
    case.reviewer_notes = "SecretComment"
    case.reviewed_at = datetime(2026, 12, 22, 13, 45)
    db.session.commit()
    html = record.get("/report/101?mode=summary").text
    pdf = record.get("/report/101/download?mode=summary")
    assert "Summary" in pdf.headers["Content-Disposition"]
    for text in (html, " ".join(pages(pdf))):
        assert "Case summary" in text and "#000101" in text
        assert "Pending Review" in text and "Validation" in text
        for secret in ("Private Applicant", "PrivatePlace", "TXABC", "TX******XY", "PrivateClaim",
                       "PrivateFinding", "1999-09-29", "2020-01-01", "private_officer", "SecretComment",
                       "printed", "aaaaaaa", "Passport", "queue.png"):
            assert secret not in text
    assert "SecretComment" not in str([a.details for a in AuditLog.query.all()])
    assert record.get("/report/101?mode=summary&mode=detail").status_code == 400
    assert record.get("/report/101/download?mode=wrong").status_code == 400


def test_reviewer_and_long_notes(record):
    case = db.session.get(Screening, 101)
    case.status = "Reviewed"
    case.reviewed_by = "review_member"
    case.reviewed_at = datetime(2026, 12, 21, 23, 59, 59)
    case.reviewer_notes = "START <note> &\n" + "A long observation.\n" * 195 + "END OF NOTES"
    db.session.commit()
    pdf_pages = pages(record.get("/report/101/download"))
    assert len(pdf_pages) >= 3
    for index, page in enumerate(pdf_pages, 1):
        assert "#000101" in page and f"Page {index}" in page
    text = " ".join(pdf_pages)
    assert "review_member" in text and "2026-12-21 23:59:59 UTC" in text
    assert "START <note> &" in text and "END OF NOTES" in text
    assert text.count("A long observation.") == 195


def test_stale_preview_does_not_download(record):
    token = record.get("/api/screening/101").json["data"]["revision"]
    assert record.post("/api/review/101", json={"status": "Reviewed", "revision": token}).status_code == 200
    stale = record.get("/report/101/download", query_string={"revision": token, "mode": "summary"})
    assert stale.status_code == 409 and stale.mimetype == "text/html"
    assert "case changed" in stale.text and "Private Applicant" not in stale.text
    assert not AuditLog.query.filter_by(action="Report Generated").count()


def test_unicode_print_preserves_original(record):
    case = db.session.get(Screening, 101)
    case.reviewer_notes = "தேதி சரிபார்க்கவும்"
    db.session.commit()
    response = record.get("/report/101/download")
    assert response.mimetype == "text/html" and "Print or save" in response.text
    assert case.reviewer_notes in response.text
    assert not AuditLog.query.filter_by(action="Report Generated").count()
    assert record.get("/report/101/download?mode=summary").mimetype == "application/pdf"


def test_both_formats_respect_role(record):
    operator, _, _ = provision(record, "operator")
    for mode in ("detail", "summary"):
        for url in ("/report/101", "/report/101/download"):
            assert operator.get(url, query_string={"mode": mode}).status_code == 403


@pytest.mark.parametrize("raw", ["A", "12", "XYZ", " 1 "])
def test_short_numbers_are_not_revealed(raw):
    assert mask_doc_number(raw) == "****"
