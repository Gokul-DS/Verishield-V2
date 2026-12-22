"""Safety boundaries for scan intake, date interpretation and reviewer escalation."""

from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter
from werkzeug.datastructures import FileStorage

from services import neural_ocr, upload_service
from services.date_fields import read_dates
from services.ocr_service import OcrError
from services.risk_service import calculate_screening_risk
from services.validation_service import validate_document_data


@pytest.mark.parametrize(
    "label",
    [
        "ValidUntil",
        "ExpirationDate",
        "Expireson",
        "ExpiryDate",
        "DateofExpiry",
        "ValidThrough",
        "Valid\nUntil",
        "VALIDTILL",
    ],
)
def test_compact_labels(label):
    assert read_dates(f"{label}:2022-03-16") == ({"expiry_date": "2022-03-16"}, [])


@pytest.mark.parametrize(
    "label", ["InvalidUntil", "NotExpiryDate", "Receipt", "Appointment"]
)
def test_do_not_infer_expiry(label):
    assert read_dates(f"{label}:2022-03-16") == ({}, [])


def test_disagreement_with_compact_label():
    assert read_dates("Expiry: 2020-01-01 ValidUntil: 2030-01-01") == (
        {},
        ["expiry_date"],
    )


def validate(text, **extra):
    fields, _ = read_dates(text)
    fields.update(document_number="TEST01234", full_name="Sample Person")
    data = dict(
        ocr_mode="PP-OCRv6",
        confidence=99,
        lowest_confidence=99,
        line_count=5,
        raw_text=text,
        extracted_fields=fields,
        **extra,
    )
    return validate_document_data({"document_type": "Permit"}, data, {})


@pytest.mark.parametrize(
    "issued,reason",
    [
        ("1985-04-01", "precedes birth"),
        ("2022-02-15", "follows expiry"),
        ("2099-01-01", "in the future"),
        ("04/05/2020", "ambiguous"),
    ],
)
def test_issue_date_conflict(issued, reason):
    checks = validate(f"DOB: 1991-01-01 IssuedOn: {issued} ExpirationDate: 2021-08-16")
    assert any(reason in item["message"] for item in checks)
    assert (
        calculate_screening_risk(checks, [], None, None, None)["risk_level"]
        == "UNRATED"
    )


def test_valid_date_order():
    checks = validate("DOB: 1991-01-01 Date of Issue: 2020-06-12 Expiry: 2030-06-12")
    assert not any(c["check_name"] == "Issue date chronology" for c in checks)


def test_poor_focus_with_high_confidence():
    checks = validate("Full Name: Sample Person", low_focus=True)
    assert any("Low sharpness" in c["message"] for c in checks)
    assert (
        calculate_screening_risk(checks, [], None, None, None)["risk_level"]
        == "UNRATED"
    )


def test_uniform_scan_skips_inference(tmp_path, monkeypatch):
    image = tmp_path / "empty.png"
    Image.new("RGB", (640, 480), "gray").save(image)
    monkeypatch.setattr(
        neural_ocr, "_engine", lambda: pytest.fail("Unexpected inference")
    )
    with pytest.raises(OcrError, match="No readable text"):
        neural_ocr.read_scan(image, "Passport")


@pytest.mark.parametrize("encrypted", [True, False])
def test_reject_ambiguous_pdf(tmp_path, encrypted):
    doc = PdfWriter()
    doc.add_blank_page(width=100, height=100)
    if encrypted:
        doc.encrypt("synthetic")
    else:
        doc.add_blank_page(width=100, height=100)
    data = BytesIO()
    doc.write(data)
    data.seek(0)
    with pytest.raises(OcrError, match="single unencrypted page"):
        upload_service._save_scan(
            FileStorage(data, filename="test.pdf"), tmp_path / "scan.png"
        )
    assert not (tmp_path / "scan.png").exists()


def test_pixel_budget(tmp_path, monkeypatch):
    data = BytesIO()
    Image.new("RGB", (50, 50), "white").save(data, format="PNG")
    data.seek(0)
    monkeypatch.setattr(upload_service, "MAX_SCAN_PIXELS", 2499)
    with pytest.raises(OcrError) as exc:
        upload_service._save_scan(
            FileStorage(data, filename="test.png"), tmp_path / "scan.png"
        )
    assert exc.value.status_code == 413


def test_label_correction_forces_review_without_correcting_digits():
    text = "D0B: 16.01.1982 Expires 0n: 15/12/2021"
    fields, _ = read_dates(text)
    assert fields == {"dob": "16.01.1982", "expiry_date": "15/12/2021"}
    assert read_dates("DOB: 2O01-01-01")[0] == {}
    checks = validate(text)
    assert any("O/0" in item["message"] for item in checks)
    assert (
        calculate_screening_risk(checks, [], None, None, None)["risk_level"]
        == "UNRATED"
    )


@pytest.mark.parametrize(
    "claim,expected", [("Ian Moss", True), (" LAN   moss ", False), ("", False)]
)
def test_name_is_compared_without_overwriting_ocr(claim, expected):
    fields = {"full_name": "Lan Moss", "document_number": "TEST01234"}
    data = {
        "ocr_mode": "PP-OCRv6",
        "confidence": 99,
        "lowest_confidence": 99,
        "line_count": 2,
        "raw_text": "Name: lan Moss",
        "extracted_fields": fields,
    }
    checks = validate_document_data(
        {"document_type": "Permit", "full_name": claim}, data, {}
    )
    assert any("Entered name differs" in c["message"] for c in checks) is expected
    assert fields["full_name"] == "Lan Moss"


def test_two_images_on_one_page_are_rejected(tmp_path):
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    data = BytesIO()
    page = Canvas(data)
    for offset, color in enumerate(("blue", "green")):
        image = Image.new("RGB", (60, 80), color)
        page.drawImage(ImageReader(image), 20 + offset * 80, 100)
    page.save()
    data.seek(0)
    with pytest.raises(OcrError, match="exactly one scan"):
        upload_service._save_scan(
            FileStorage(data, filename="sample.pdf"), tmp_path / "out.png"
        )
    assert not (tmp_path / "out.png").exists()
