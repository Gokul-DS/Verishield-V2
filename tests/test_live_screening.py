"""Regression tests for the boundary between reviewer input and machine evidence."""

import secrets
from io import BytesIO

import pytest
from removal_helpers import remove_case
from PIL import Image

from app import create_app
from config import Config
from models.screening import Screening
from models.watchlist_record import WatchlistRecord
from services.face_service import detect_faces
from services.mrz_service import parse_and_validate_mrz
from services.ocr_service import parse_document_fields
from services.validation_service import validate_document_data


@pytest.fixture
def live(tmp_path, monkeypatch):
    for key in ("UPLOAD_FOLDER", "PROCESSED_FOLDER", "REPORTS_FOLDER"):
        monkeypatch.setattr(Config, key, str(tmp_path))

    class Live(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        DEMO_MODE = False
        DEFAULT_ADMIN_PASSWORD = secrets.token_urlsafe(18)
        OCR_ENGINE = "PP-OCRv6 (ONNX CPU)"

    app = create_app(Live)
    from flask.testing import FlaskClient

    class FormClient(FlaskClient):
        def post(self, *args, **kwargs):
            with self.session_transaction() as cookie:
                token = cookie.get("_csrf")
            if token and "headers" not in kwargs:
                kwargs["headers"] = {"X-CSRF-Token": token}
            return super().post(*args, **kwargs)

    app.test_client_class = FormClient
    client = app.test_client()
    client.get("/login")
    with app.app_context():
        assert not WatchlistRecord.query.count()
        assert client.get("/api/history").status_code == 401
        assert b"admin123" not in client.get("/login").data
        client.post(
            "/login",
            data={
                "username": Live.DEFAULT_ADMIN_USER,
                "password": Live.DEFAULT_ADMIN_PASSWORD,
            },
        )
        client.get("/dashboard")
        yield client


def test_live_pages_and_no_scenario_shortcut(live):
    for url in ["/dashboard", "/screening", "/settings", "/about", "/limitations"]:
        result = live.get(url)
        assert result.status_code == 200
        assert b"/demo/run/" not in result.data
    assert live.get("/demo/run/1").status_code == 404
    assert live.get("/api/watchlist").status_code == 404
    result = live.post(
        "/screening", data={"demo_scenario": "demo_scenario_1_normal.png"}
    )
    assert b"Choose a document file" in result.data
    assert not Screening.query.count()


def test_no_fixed_portrait_and_no_text_fallback(live, tmp_path):
    blank = tmp_path / "blank.png"
    Image.new("RGB", (640, 400), "white").save(blank)
    assert detect_faces(blank) == (0, [], None)
    response = live.post(
        "/api/screen",
        data={
            "document_file": (BytesIO(blank.read_bytes()), "blank.png"),
            "document_number": "must not become evidence",
        },
    )
    assert response.status_code == 422
    assert "No readable text" in response.json["message"]
    assert not Screening.query.count()
    assert list(tmp_path.iterdir()) == [blank]


def test_unlabelled_text_and_unrelated_dates():
    assert (
        parse_document_fields("identity verification\nPrinted 01/05/2025", "Visa") == {}
    )
    fields = parse_document_fields(
        "Full Name: Jane Lee\nExpiry: 2020-01-01", "Passport"
    )
    assert fields == {"full_name": "Jane Lee", "expiry_date": "2020-01-01"}


def test_claim_cannot_override_expired_scan():
    result = validate_document_data(
        {"document_type": "Passport", "expiry_date": "2099-01-01"},
        {"extracted_fields": {"expiry_date": "2020-01-01"}},
        {},
    )
    assert any(
        r["check_name"] == "Expiry date comparison" and r["status"] == "WARN"
        for r in result
    )
    assert any(
        r["check_name"] == "Document Expiry Status" and r["status"] == "WARN"
        for r in result
    )


def test_mrz_composite_and_missing_data():
    # ICAO Doc 9303 worked example. No personal document is distributed.
    data = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C36UTO7408122F1204159ZE184226B<<<<<10"
    assert parse_and_validate_mrz(data)["checksum_valid"]
    assert not parse_and_validate_mrz(data[:-1] + "1")["checksum_valid"]
    assert parse_and_validate_mrz(data[:-1])["checksum_valid"] is None
    assert not parse_and_validate_mrz(
        "First line of ordinary text\nSecond line of ordinary text"
    )["has_mrz"]


def test_missing_scan_evidence_overrides_complete_form():
    from services.risk_service import calculate_screening_risk

    claims = {
        "document_type": "Passport",
        "document_number": "A1234567",
        "full_name": "Review input",
        "dob": "1990-01-02",
        "expiry_date": "2040-01-02",
    }
    ocr = {
        "ocr_mode": "PP-OCRv6",
        "confidence": 99,
        "lowest_confidence": 99,
        "line_count": 1,
        "extracted_fields": {},
    }
    checks = validate_document_data(claims, ocr, {})
    assessment = calculate_screening_risk(checks, [], None, None, None)
    assert assessment["risk_level"] == "UNRATED"
    assert assessment["review_status"] == "Requires Manual Verification"


@pytest.mark.parametrize(
    "label",
    [
        "Expiry Date",
        "Expiration Date",
        "Valid Until",
        "Date of Expiry",
        "Expires on",
        "Valid Till",
    ],
)
def test_labelled_expiry(label):
    fields = parse_document_fields(f"{label}:\n2020-01-01", "Passport")
    assert fields == {"expiry_date": "2020-01-01"}


@pytest.mark.parametrize(
    "value", ["31/02/2020", "01/02/2020", "2020-01-01 Expiry: 2035-01-01", "25/12/22"]
)
def test_date_uncertainty(value):
    from services.date_fields import read_dates

    assert read_dates("Expiry Date: " + value) == ({}, ["expiry_date"])


def test_form_alone_cannot_prove_validity():
    checks = validate_document_data(
        {"document_type": "Passport", "expiry_date": "2099-01-01"},
        {
            "ocr_mode": "PP-OCRv6",
            "confidence": 98,
            "lowest_confidence": 98,
            "line_count": 1,
            "extracted_fields": {},
        },
        {},
    )
    assert not any(c["check_name"] == "Document Expiry Status" for c in checks)


def test_actual_ocr_and_pdf(live):
    from PIL import ImageDraw, ImageFont
    from pypdf import PdfReader

    image = Image.new("RGB", (1000, 500), "white")

    def upload():
        buf = BytesIO()
        image.save(buf, "PNG")
        buf.seek(0)
        return live.post(
            "/api/screen",
            data={
                "document_file": (buf, "sample.png"),
                "document_type": "Passport",
                "expiry_date": "2099-01-01",
            },
        )

    assert upload().status_code in (400, 422)
    assert Screening.query.count() == 0
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 40)
    except OSError:
        font = ImageFont.truetype("arial.ttf", 40)
    ImageDraw.Draw(image).multiline_text(
        (40, 40),
        "SYNTHETIC TEST\nFull Name: Jane Lee\nExpiry Date: 2020-01-01",
        fill="black",
        font=font,
        spacing=20,
    )
    response = upload()
    assert response.status_code == 200, response.get_json()
    result = response.get_json()["data"]
    assert result["extracted_fields"]["expiry_date"] == "2020-01-01"
    assert result["risk_score"] is None
    assert any("differs" in w for w in result["ocr_warnings"])
    pdf = live.get(f"/report/{result['screening_id']}/download")
    assert pdf.status_code == 200
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf.data)).pages)
    assert "2099-01-01" not in text
    assert "2020-01-01" in text and "expired" in text.lower()


@pytest.mark.parametrize(
    "url",
    [
        "/login",
        "/logout",
        "/settings",
        "/screening",
        "/api/screen",
        "/history/delete/1",
        "/api/review/1",
        "/result/1/review",
    ],
)
def test_live_form_protection(live, url):
    assert live.post(url, headers={}).status_code == 403
    assert live.post(url, headers={"X-CSRF-Token": "invalid"}).status_code == 403


def test_private_headers_and_post_logout(live):
    res = live.get("/dashboard")
    assert "no-store" in res.headers["Cache-Control"]
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "no-referrer"
    assert live.get("/logout").status_code == 405
    key = live.application.config["SESSION_COOKIE_NAME"]
    cookie = live.get_cookie(key)
    assert cookie.http_only and cookie.same_site == "Strict"
    assert live.post("/logout").status_code == 302
    live.set_cookie(key, cookie.value)
    assert live.get("/api/history").status_code == 401


def test_expire_session(live):
    live.application.config["IDLE_SECONDS"] = 0
    assert live.get("/api/history").status_code == 401
    assert live.get("/dashboard").status_code == 302


def test_password_change_revokes_both_sessions(live):
    app = live.application
    second = app.test_client()
    second.get("/login")
    pw = app.config["DEFAULT_ADMIN_PASSWORD"]
    assert (
        second.post(
            "/login",
            data={"username": app.config["DEFAULT_ADMIN_USER"], "password": pw},
        ).status_code
        == 302
    )
    assert second.get("/api/history").status_code == 200
    fresh = secrets.token_urlsafe(20)
    live.post(
        "/settings",
        data={
            "form_type": "password",
            "current_password": pw,
            "new_password": fresh,
            "confirm_password": fresh,
        },
    )
    assert live.get("/api/history").status_code == 401
    assert second.get("/api/history").status_code == 401


def test_throttle_and_recovery(live, monkeypatch):
    from services import local_privacy

    fresh = live.application.test_client()
    fresh.get("/login")
    for _ in range(5):
        assert fresh.post("/login", data={}).status_code == 200
    assert fresh.post("/login", data={}).status_code == 429
    later = local_privacy.monotonic() + 61
    monkeypatch.setattr(local_privacy, "monotonic", lambda: later)
    assert fresh.post("/login", data={}).status_code == 200


def test_untracked_files_hidden(live, tmp_path):
    (tmp_path / "unused.png").write_bytes(b"test")
    assert live.get("/uploads/unused.png").status_code == 404
    assert live.get("/processed/unused.png").status_code == 404


def test_delete_and_retry(live, tmp_path, monkeypatch):
    from pathlib import Path

    from database import db
    from models.audit_log import AuditLog
    from models.document import Document
    from services.retention import PendingRemoval, drain

    doc = Document(
        document_type="Passport",
        original_filename="test.png",
        stored_filename="scan.png",
        presented_face_filename="face.png",
        file_hash="a" * 64,
    )
    record = Screening(
        document=doc,
        full_name="Test",
        document_number="SAMPLE",
        document_type="Passport",
        recommendation="Check",
    )
    db.session.add(record)
    db.session.commit()
    sid = record.id
    names = [
        "scan.png",
        "face.png",
        "ela_vis_scan.png",
        f"report_screening_{sid:06d}.pdf",
    ]
    for n in names:
        (tmp_path / n).write_bytes(b"fixture")
    for url in ["/uploads/scan.png", "/processed/ela_vis_scan.png"]:
        with live.get(url) as response:
            assert response.status_code == 200
    original = Path.unlink

    def locked(p, **kwargs):
        if p.name == "face.png":
            raise PermissionError
        return original(p, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", locked)
        assert remove_case(live, sid).status_code == 302
    assert not Screening.query.count() and not Document.query.count()
    assert AuditLog.query.filter_by(action="Record Deleted").count() == 1
    assert PendingRemoval.query.count() == 1
    assert live.get("/uploads/face.png").status_code == 404
    assert (tmp_path / "face.png").exists()
    assert drain() == 0
    assert not any((tmp_path / n).exists() for n in names)


def test_role_change_ends_access(live):
    from database import db
    from models.user import User

    user = User.query.one()
    user.role = "screener"
    db.session.commit()
    assert live.get("/api/history").status_code == 401
    assert live.get("/settings").status_code == 302


def test_last_reference_cleanup(live, tmp_path):
    from database import db
    from models.document import Document

    doc = Document(
        document_type="Passport",
        original_filename="test.png",
        stored_filename="shared.png",
        file_hash="b" * 64,
    )
    records = [
        Screening(
            document=doc,
            full_name="Synthetic",
            document_number="TEST",
            document_type="Passport",
            recommendation="Check",
        )
        for _ in range(2)
    ]
    db.session.add_all(records)
    db.session.commit()
    first, last = [r.id for r in records]
    scan = tmp_path / "shared.png"
    scan.write_bytes(b"synthetic")
    assert remove_case(live, first).status_code == 302
    assert scan.exists() and Document.query.count() == 1
    assert remove_case(live, last).status_code == 302
    assert not scan.exists() and not Document.query.count()


def test_failed_analysis_cleanup(live, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from services import screening_service as service

    path = tmp_path / "failed.png"
    photo = tmp_path / "portrait.png"
    overlay = tmp_path / "ela_vis_failed.png"
    for file in (path, photo, overlay):
        file.write_bytes(b"synthetic")
    monkeypatch.setattr(
        service,
        "prepare_upload",
        lambda *args: SimpleNamespace(path=path, face_path=photo),
    )

    def failed(*args):
        raise RuntimeError("simulated processing failure")

    monkeypatch.setattr(service, "_analyze", failed)
    with pytest.raises(RuntimeError, match="simulated processing failure"):
        service.screen_upload(SimpleNamespace(filename="test.png"), {})
    assert not any(f.exists() for f in (path, photo, overlay))
    assert not Screening.query.count()


def provision(admin, role):
    from models.user import User

    password = secrets.token_urlsafe(18)
    response = admin.post(
        "/team",
        data={"action": "add", "name": "member", "password": password, "role": role},
    )
    assert response.status_code == 302
    member = admin.application.test_client()
    member.get("/login")
    assert (
        member.post(
            "/login", data={"username": "member", "password": password}
        ).status_code
        == 302
    )
    assert member.get("/dashboard").status_code == 200
    return member, User.query.filter_by(username="member").one().id, password


@pytest.mark.parametrize("role", ["operator", "reviewer"])
def test_team_boundaries(live, role):
    member, uid, password = provision(live, role)
    assert member.get("/team").status_code == 403
    assert member.get("/audit").status_code == 403
    assert (
        member.post("/team", data={"action": "window", "days": 30}).status_code == 403
    )
    assert member.post("/history/delete/1").status_code == 403
    assert member.get("/api/history").status_code == 200
    if role == "operator":
        assert member.get("/screening").status_code == 200
        assert member.post("/api/screen", data={}).status_code == 400
        assert member.post("/result/1/review").status_code == 403
        assert member.post("/api/review/1", json={}).status_code == 403
        assert member.get("/report/1").status_code == 403
        assert member.get("/report/1/download").status_code == 403
    else:
        assert member.get("/screening").status_code == 403
        assert member.post("/api/screen", data={}).status_code == 403
        assert member.post("/screening").status_code == 403
    assert live.post("/team", data={"action": "disable", "uid": uid}).status_code == 302
    assert member.get("/api/history").status_code == 401
    member.get("/login")
    assert (
        member.post(
            "/login", data={"username": "member", "password": password}
        ).status_code
        == 200
    )
    assert member.get("/api/history").status_code == 401
    assert live.post("/team", data={"action": "enable", "uid": uid}).status_code == 302
    assert (
        member.post(
            "/login", data={"username": "member", "password": password}
        ).status_code
        == 302
    )


def test_role_update_revokes_access(live):
    member, uid, _ = provision(live, "operator")
    assert (
        live.post(
            "/team", data={"action": "role", "role": "admin", "uid": uid}
        ).status_code
        == 400
    )
    assert (
        live.post(
            "/team", data={"action": "role", "role": "reviewer", "uid": uid}
        ).status_code
        == 302
    )
    assert member.get("/api/history").status_code == 401


def test_retention_rechecks_pending_cases(live, tmp_path):
    from datetime import timedelta

    from clock_utc import utc_now
    from database import db
    from models.document import Document
    from routes.team_routes import candidates
    from services.access import Policy

    doc = Document(
        document_type="Passport",
        original_filename="test.png",
        stored_filename="old.png",
        file_hash="c" * 64,
    )
    (tmp_path / "old.png").write_bytes(b"example")
    for i, status in enumerate(
        ["Reviewed", "Cleared After Review", "Pending Review", "Reviewed"]
    ):
        record = Screening(
            document=doc,
            document_type="Passport",
            full_name="Test",
            document_number="SAMPLE",
            recommendation="Check",
            created_at=utc_now() - timedelta(days=50 if i != 3 else 2),
            status=status,
        )
        db.session.add(record)
    db.session.commit()
    assert live.post("/team", data={"action": "window", "days": 30}).status_code == 302
    assert db.session.get(Policy, 1).days == 30
    rows, stamp = candidates(30)
    assert len(rows) == 2 and stamp.encode() in live.get("/team").data
    assert (
        live.post(
            "/team", data={"action": "purge", "stamp": stamp, "confirm": ""}
        ).status_code
        == 409
    )
    rows[0].status = "Pending Review"
    db.session.commit()
    assert (
        live.post(
            "/team", data={"action": "purge", "stamp": stamp, "confirm": "DELETE"}
        ).status_code
        == 409
    )
    rows[0].status = "Reviewed"
    db.session.commit()
    assert (
        live.post(
            "/team", data={"action": "purge", "stamp": stamp, "confirm": "DELETE"}
        ).status_code
        == 302
    )
    assert Screening.query.count() == 2
    assert (tmp_path / "old.png").exists()


def test_invalid_member_creation(live):
    for name, role in [("admin2", "admin"), ("", "reviewer"), ("bad name", "operator")]:
        assert (
            live.post(
                "/team",
                data={
                    "action": "add",
                    "name": name,
                    "password": secrets.token_urlsafe(20),
                    "role": role,
                },
            ).status_code
            == 400
        )


def test_member_password_change_keeps_admin_signed_in(live):
    member, _, password = provision(live, "reviewer")
    replacement = secrets.token_urlsafe(22)
    member.post(
        "/settings",
        data={
            "form_type": "password",
            "current_password": password,
            "new_password": replacement,
            "confirm_password": replacement,
        },
    )
    assert member.get("/api/history").status_code == 401
    assert live.get("/team").status_code == 200


def test_retention_removes_last_reference(live, tmp_path):
    from datetime import timedelta

    from clock_utc import utc_now
    from database import db
    from models.document import Document
    from routes.team_routes import candidates

    doc = Document(
        document_type="Passport",
        original_filename="test.png",
        stored_filename="archived.png",
        file_hash="d" * 64,
    )
    file = tmp_path / "archived.png"
    file.write_bytes(b"fixture")
    for _ in range(2):
        db.session.add(
            Screening(
                document=doc,
                document_type="Passport",
                full_name="Sample",
                document_number="SAMPLE",
                recommendation="Check",
                created_at=utc_now() - timedelta(days=150),
                status="Reviewed",
            )
        )
    db.session.commit()
    _, stamp = candidates(90)
    assert (
        live.post(
            "/team", data={"action": "purge", "confirm": "DELETE", "stamp": stamp}
        ).status_code
        == 302
    )
    assert (
        not Document.query.count() and not Screening.query.count() and not file.exists()
    )
