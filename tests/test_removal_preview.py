from datetime import datetime
from itsdangerous import TimestampSigner
import pytest
from sqlalchemy import text

from database import db
from models.audit_log import AuditLog
from models.document import Document
from models.screening import Screening
from removal_helpers import preview_data, remove_case
from services.assignments import Assignment
from services.retention import PendingRemoval
from test_live_screening import live, provision
from test_assignments import assign, desk


def test_shared_preview_and_last_reference(desk):
    page = desk.get("/history/delete/101")
    assert "Shared with 1 other case" in page.text and "Private Applicant" not in page.text
    data = preview_data(desk, 101)
    assert remove_case(desk, 102).status_code == 302
    stale = desk.post("/history/delete/101", data=data)
    assert stale.status_code == 409 and "Last linked case" in stale.text
    assert Screening.query.count() == Document.query.count() == 1
    assert remove_case(desk, 101).status_code == 302
    assert not Screening.query.count() and not Document.query.count()


@pytest.mark.parametrize("reason", ["missing", "wrong_id", "wrong_case", "expired", "invalid", "review", "claim"])
def test_reject_stale_confirmation(desk, monkeypatch, reason):
    url = "/history/delete/101"
    data = preview_data(desk, 101)
    if reason == "missing":
        data.pop("preview")
    elif reason == "wrong_id":
        data["confirm"] = "000102"
    elif reason == "wrong_case":
        data["preview"] = preview_data(desk, 102)["preview"]
    elif reason == "expired":
        clock = TimestampSigner.get_timestamp
        monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda self: clock(self) + 601)
    elif reason == "invalid":
        data["preview"] += "!"
    elif reason == "review":
        assert desk.post("/api/review/101", json={"status": "Reviewed"}).status_code == 200
    else:
        assert assign(desk).status_code == 303
    response = desk.post(url, data=data)
    assert response.status_code == 409
    assert "Nothing was deleted" in response.text
    assert Screening.query.count() == 2 and not PendingRemoval.query.count()
    assert not AuditLog.query.filter_by(action="Record Deleted").count()


def test_old_id_cannot_delete_replacement(desk):
    before = preview_data(desk, 102)
    original = db.session.get(Screening, 102)
    doc = original.document
    assert remove_case(desk, 102).status_code == 302
    replacement = Screening(id=102, document=doc, full_name="Replacement",
                            document_type="Passport", document_number="TEST",
                            recommendation="Inspect", created_at=datetime(2026, 12, 23))
    db.session.add(replacement)
    db.session.commit()
    assert desk.post("/history/delete/102", data=before).status_code == 409
    assert db.session.get(Screening, 102).full_name == "Replacement"


def test_removal_requires_admin_and_current_session(desk):
    data = preview_data(desk, 101)
    reviewer, _, _ = provision(desk, "reviewer")
    assert reviewer.get("/history/delete/101").status_code == 403
    assert reviewer.post("/history/delete/101", data=data).status_code == 403
    assert desk.post("/history/delete/101", data=data, headers={}).status_code == 403
    other = desk.application.test_client()
    other.get("/login")
    other.post("/login", data={"username": desk.application.config["DEFAULT_ADMIN_USER"],
                               "password": desk.application.config["DEFAULT_ADMIN_PASSWORD"]})
    other.get("/history")
    assert other.post("/history/delete/101", data=data).status_code == 409
    assert Screening.query.count() == 2


def test_failed_removal_preserves_claim(desk):
    assign(desk)
    data = preview_data(desk, 101)
    assert "Unassigned" not in desk.get("/history/delete/101").text
    db.session.execute(text("""
        CREATE TRIGGER abort_delete BEFORE INSERT ON audit_logs
        WHEN NEW.action = 'Record Deleted'
        BEGIN SELECT RAISE(ABORT, 'test failure'); END
    """))
    db.session.commit()
    response = desk.post("/history/delete/101", data=data)
    assert response.status_code == 503
    assert db.session.get(Screening, 101) is not None
    assert db.session.get(Assignment, 101).owner_id
    assert not PendingRemoval.query.count()
