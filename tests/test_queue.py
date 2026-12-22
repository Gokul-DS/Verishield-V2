from datetime import datetime, timedelta

import clock_utc
from database import db
from models.document import Document
from models.screening import Screening
from services.access import PERMISSIONS

NOW = datetime(2026, 12, 22, 12)


def seed(monkeypatch, rows):
    monkeypatch.setattr(clock_utc, "utc_now", lambda: NOW)
    doc = Document(document_type="Passport", original_filename="private.png",
                   stored_filename="queue.png", file_hash="a" * 64)
    db.session.add(doc)
    db.session.flush()
    for index, (status, minutes) in enumerate(rows, 101):
        db.session.add(Screening(
            id=index, document_id=doc.id, full_name="Private Applicant",
            document_number="SECRET-001", document_type="Passport",
            status=status, recommendation="Inspect", created_at=NOW-timedelta(minutes=minutes)
        ))
    db.session.commit()


def test_queue_login(client):
    assert client.get("/review-queue").status_code == 302
    assert "history.queue" in PERMISSIONS["operator"] & PERMISSIONS["reviewer"]
    assert "screening.submit_human_review" not in PERMISSIONS["operator"]


def test_queue_boundary_and_privacy(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 1440), ("Requires Manual Verification", 1439),
                       ("Reviewed", 3000), ("Cleared After Review", 4000)])
    html = auth_client.get("/review-queue?view=aged").text
    assert "#000101" in html and "24 h 0 min" in html
    for hidden in ("#000102", "#000103", "#000104", "Private Applicant", "SECRET-001", "private.png"):
        assert hidden not in html
    manual = auth_client.get("/review-queue?view=manual").text
    assert "#000102" in manual and "#000101" not in manual
    pending = auth_client.get("/review-queue?view=pending").text
    assert "#000101" in pending and "#000102" not in pending


def test_queue_order_and_pages(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 20)] * 12 + [("Pending Review", 10)])
    first = auth_client.get("/review-queue?view=unknown&page=-1").text
    assert first.index("#000101") < first.index("#000112")
    assert "#000113" not in first and "Page 1 of 2" in first
    last = auth_client.get("/review-queue?page=99999999999999999999").text
    assert "#000113" in last and "#000112" not in last
    reverse = auth_client.get("/review-queue?sort=newest").text
    assert reverse.index("#000113") < reverse.index("#000112")


def test_queue_follows_saved_review(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 10)])
    assert "#000101" in auth_client.get("/review-queue").text
    auth_client.post("/result/101/review", data={"review_status": "Reviewed"})
    assert "No cases in this view" in auth_client.get("/review-queue").text
    auth_client.post("/result/101/review", data={"review_status": "Requires Manual Verification"})
    assert "#000101" in auth_client.get("/review-queue?view=manual").text
