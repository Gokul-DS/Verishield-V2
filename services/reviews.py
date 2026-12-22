"""Review writes shared by the HTML form and JSON endpoint."""
from datetime import timedelta

from flask import request, session
from sqlalchemy.exc import SQLAlchemyError

from clock_utc import utc_now
from database import db
from models.audit_log import AuditLog
from models.screening import Screening
from services.assignments import OPEN, available_to_me, current, release_completed, revision

STATUSES = ("Pending Review", "Reviewed", "Requires Manual Verification", "Cleared After Review")
ACTIONS = ("Review Decision Added", "Review Decision Added (API)")


class ReviewError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def timeline(record):
    return AuditLog.query.filter(
        AuditLog.screening_id == record.id, AuditLog.action.in_(ACTIONS)
    ).order_by(AuditLog.id.desc()).limit(10).all()


def save_review(record, status, notes, expected, *, api=False):
    if status not in STATUSES:
        raise ReviewError("Select a valid review status.", 400)
    if not isinstance(notes, str) or len(notes) > 4000:
        raise ReviewError("Use text up to 4,000 characters for review notes.", 400)
    conflict = ReviewError("This case changed. Check the latest decision before saving again.", 409)
    if expected != revision(record):
        raise conflict

    slot = current(record)
    if not available_to_me(slot):
        raise ReviewError("Another reviewer has claimed this case. Request a release first.", 409)
    notes = notes.strip()
    actor = session.get("username", "Demo")
    when = utc_now()
    if record.reviewed_at and when <= record.reviewed_at:
        when = record.reviewed_at + timedelta(microseconds=1)
    detail = f"{record.status} → {status}"
    if notes != (record.reviewer_notes or ""):
        detail += " · Notes updated" if notes else " · Notes removed"
    try:
        changed = Screening.query.filter_by(
            id=record.id, created_at=record.created_at, reviewed_at=record.reviewed_at
        ).update(dict(status=status, reviewer_notes=notes, reviewed_by=actor,
                      reviewed_at=when), synchronize_session=False)
        if changed != 1:
            db.session.rollback()
            raise conflict
        if status not in OPEN:
            release_completed(slot)
        db.session.add(AuditLog(
            action=ACTIONS[1 if api else 0], screening_id=record.id,
            user_id=session.get("user_id"), username=actor, timestamp=when,
            ip_address=request.remote_addr, details=detail,
        ))
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        raise ReviewError("Review could not be saved. Reload and try again.", 503) from exc
