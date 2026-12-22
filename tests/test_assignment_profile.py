"""Verify upgrade, storage and reopening against a temporary local profile."""
import os
import secrets
import subprocess
import sys


def test_reopen_assignment_profile(tmp_path):
    env = dict(os.environ, DEMO_MODE="false", DEFAULT_ADMIN_USER="localtest",
               LIVE_ADMIN_PASSWORD=secrets.token_urlsafe(22), VERISHIELD_DATA_DIR=str(tmp_path),
               LIVE_DATABASE_URL="sqlite:///:memory:", PROFILE_KEY=secrets.token_urlsafe(24))
    code = """
import os, sys
from pathlib import Path
import vault

step = sys.argv[1]
root = Path(os.environ["VERISHIELD_DATA_DIR"]) / "profiles"
with vault.profile(root, "localtest", os.environ["PROFILE_KEY"], step == "legacy"):
    from app import app
    from database import db
    from models.document import Document
    from models.screening import Screening
    from models.audit_log import AuditLog
    from services.assignments import Assignment
    with app.app_context():
        if step == "legacy":
            doc = Document(document_type="Passport", original_filename="test.png",
                           stored_filename="test.png", file_hash="c"*64)
            db.session.add(doc)
            db.session.flush()
            db.session.add(Screening(document_id=doc.id, full_name="Practice",
                document_number="EXAMPLE", document_type="Passport",
                recommendation="Inspect", reviewer_notes="Pre-upgrade note"))
            db.session.commit()
            # Simulate the previous schema in this disposable fixture.
            Assignment.__table__.drop(db.engine)
            vault.checkpoint(vault.active)
        else:
            record = Screening.query.one()
            assert record.reviewer_notes == "Pre-upgrade note"
            if step == "claim":
                assert not Assignment.query.count()
                client = app.test_client()
                def post(url, **data):
                    with client.session_transaction() as state:
                        token = state["_csrf"]
                    return client.post(url, data=data, headers={"X-CSRF-Token": token})
                client.get("/login")
                assert post("/login", username="localtest", password=os.environ["LIVE_ADMIN_PASSWORD"]).status_code == 302
                assert client.get("/review-queue").status_code == 200
                value = client.get("/api/screening/1").json["data"]["revision"]
                assert post("/review-queue/1/assignment", action="claim", revision=value).status_code == 303
            assert Assignment.query.one().owner.username == "localtest"
            assert AuditLog.query.filter_by(action="Review claimed").count() == 1
"""
    for phase in ("legacy", "claim", "reopen", "reopen"):
        subprocess.run([sys.executable, "-c", code, phase], env=env, check=True, timeout=60)
