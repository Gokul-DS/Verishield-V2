"""Local team tests with synthetic records. No inference or document uploads."""
import pytest
from removal_helpers import remove_case
from sqlalchemy import text

from database import db
from models.audit_log import AuditLog
from models.screening import Screening
from services.assignments import Assignment
from test_live_screening import live, provision
from test_queue import seed


@pytest.fixture
def desk(live, monkeypatch):
    seed(monkeypatch, [("Pending Review", 1550), ("Requires Manual Verification", 30)])
    return live


def read(client, case=101):
    return client.get(f"/api/screening/{case}").json["data"]


def assign(client, action="claim", case=101, token=None, **kwargs):
    if token is None:
        token = read(client, case)["revision"]
    return client.post(f"/review-queue/{case}/assignment",
                       data={"revision": token, "action": action}, **kwargs)


def test_owner_and_release(desk):
    member, _, _ = provision(desk, "reviewer")
    old = read(desk)["revision"]
    assert assign(member).status_code == 303
    assert read(desk)["assigned_to"] == "member"
    assert "Claimed by you" in member.get("/result/101").text
    assert "Release as admin" in desk.get("/result/101").text
    assert "Save Review Determination" not in desk.get("/result/101").text
    assert desk.post("/api/review/101", json={"status": "Reviewed"}).status_code == 409
    assert "This case changed" in assign(desk, token=old, follow_redirects=True).text
    assert assign(desk, "release").status_code == 303
    assert read(desk)["assigned_to"] is None
    assert old != read(desk)["revision"]
    assert desk.post("/api/review/101", json={"revision": old, "status": "Reviewed"}).status_code == 409
    assert assign(desk).status_code == 303
    assert assign(member, "release").status_code == 403
    assert read(desk)["assigned_to"] != "member"


def test_claim_closes_and_reopens(desk):
    assert assign(desk).status_code == 303
    for status, owned in [("Requires Manual Verification", True),
                          ("Cleared After Review", False), ("Pending Review", False)]:
        state = read(desk)
        response = desk.post("/api/review/101", json={"revision": state["revision"], "status": status})
        assert response.status_code == 200
        assert bool(read(desk)["assigned_to"]) == owned
        if status == "Cleared After Review":
            assert "This case changed" in assign(desk, follow_redirects=True).text
    assert AuditLog.query.filter_by(action="Review released").count() == 1


def test_operator_and_csrf(desk):
    operator, _, _ = provision(desk, "operator")
    assert "Claim case" not in operator.get("/result/101").text
    assert assign(operator).status_code == 403
    assert assign(desk, headers={}).status_code == 403
    assert assign(desk, action="other").status_code == 400
    assert not Assignment.query.count()


@pytest.mark.parametrize("action", ["role", "disable"])
def test_access_change_releases_claims(desk, action):
    member, uid, _ = provision(desk, "reviewer")
    for case in [101, 102]:
        assert assign(member, case=case).status_code == 303
    assert desk.post("/team", data={"action": action, "uid": uid, "role": "operator"}).status_code == 302
    assert member.get("/api/history").status_code == 401
    assert not Assignment.query.filter_by(owner_id=uid).count()
    assert AuditLog.query.filter_by(action="Review released").count() == 2


def test_filters_and_deletion(desk):
    assign(desk)
    for scope, found, missing in [("mine", "101", "102"), ("free", "102", "101"),
                                  ("taken", "101", "102")]:
        page = desk.get("/review-queue?owner=" + scope).text
        assert "#000" + found in page and "#000" + missing not in page
        assert "owner=" + scope in page
    assert "No cases in this view" in desk.get("/review-queue?owner=free&view=aged").text
    assert remove_case(desk, 101).status_code == 302
    assert db.session.get(Assignment, 101) is None
    assert db.session.get(Screening, 102) is not None


def test_assignment_rollback(desk):
    db.session.execute(text("""
        CREATE TRIGGER block_claim BEFORE INSERT ON audit_logs
        WHEN NEW.action = 'Review claimed'
        BEGIN SELECT RAISE(ABORT, 'test failure'); END
    """))
    db.session.commit()
    assign(desk)
    assert not Assignment.query.count()
    assert not AuditLog.query.filter_by(action="Review claimed").count()


def dispatch(admin, uid, token=None):
    return admin.post("/review-queue/101/assignment", data={
        "reviewer": uid, "action": "assign", "revision": token or read(admin)["revision"],
    })


def test_dispatch_open_work_and_summary(desk):
    import re
    member, uid, _ = provision(desk, "reviewer")
    assert 'id="assigned-reviewer"' in desk.get("/result/101").text
    assert 'id="assigned-reviewer"' not in member.get("/result/101").text
    assert dispatch(member, uid).status_code == 403
    assert dispatch(desk, uid).status_code == 303
    assert read(desk)["assigned_to"] == "member"
    audit = AuditLog.query.filter_by(action="Review assigned").one()
    assert audit.username != "member" and audit.details == "Assigned to member."
    assert "#000101" in member.get("/review-queue?owner=mine").text
    assert "Save Review Determination" not in desk.get("/result/101").text
    summary = desk.get("/team").text.split('class="table workload"')[1].split("</table>")[0]
    cells = " ".join(re.sub("<[^>]*>", " ", summary).split())
    assert "Unassigned 1 1 0" in cells and "member 1 0 1" in cells
    assert "Private Applicant" not in summary and "SECRET-001" not in summary
    assert member.post("/api/review/101", json={"status": "Reviewed"}).status_code == 200
    assert read(desk)["assigned_to"] is None


@pytest.mark.parametrize("role", ["operator", "disabled"])
def test_ineligible_assignment_target(desk, role):
    _, uid, _ = provision(desk, "operator" if role == "operator" else "reviewer")
    old = read(desk)["revision"]
    if role == "disabled":
        desk.post("/team", data={"action": "disable", "uid": uid})
    assert dispatch(desk, uid, old).status_code == 303
    assert read(desk)["assigned_to"] is None
    assert not AuditLog.query.filter_by(action="Review assigned").count()
    assert dispatch(desk, 10**90).status_code == 400


def test_no_silent_reassignment(desk):
    member, uid, _ = provision(desk, "reviewer")
    old = read(desk)["revision"]
    assign(desk)
    owner = read(member)["assigned_to"]
    assert owner and owner != "member"
    dispatch(desk, uid, old)
    dispatch(desk, uid)
    assert read(desk)["assigned_to"] == owner


def test_completion_and_automatic_release_rollback_together(desk):
    assign(desk)
    before = read(desk)
    db.session.execute(text("""
        CREATE TRIGGER fail_completion BEFORE INSERT ON audit_logs
        WHEN NEW.action = 'Review Decision Added (API)'
        BEGIN SELECT RAISE(ABORT, 'test failure'); END
    """))
    db.session.commit()
    response = desk.post("/api/review/101", json={
        "revision": before["revision"], "status": "Reviewed", "notes": "Unsaved",
    })
    assert response.status_code == 503
    after = read(desk)
    assert after["revision"] == before["revision"]
    assert after["assigned_to"] == before["assigned_to"]
    assert after["screening"]["status"] == "Pending Review"
    assert after["screening"]["reviewer_notes"] is None
    assert not AuditLog.query.filter_by(action="Review released").count()


def test_claim_and_delete_final_document(desk):
    from models.document import Document
    for case in (101, 102):
        assert assign(desk, case=case).status_code == 303
        assert remove_case(desk, case).status_code == 302
        assert db.session.get(Assignment, case) is None
    assert not Assignment.query.count()
    assert not Document.query.count()
    assert not Screening.query.count()
    assert AuditLog.query.filter_by(action="Review claimed").count() == 2
    assert not AuditLog.query.filter(AuditLog.screening_id.isnot(None)).count()
