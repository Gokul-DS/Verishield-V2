"""Persistent ownership of open reviews for the local, single-process desk."""

from secrets import token_hex

from flask import session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from clock_utc import utc_now
from database import db
from models.audit_log import AuditLog
from models.user import User
from services.access import Membership, can

OPEN = ("Pending Review", "Requires Manual Verification")


class Assignment(db.Model):
    """One row per touched case. Keep a new version after every release."""

    __tablename__ = "review_assignments"
    screening_id = db.Column(
        db.Integer, db.ForeignKey("screenings.id", ondelete="CASCADE"), primary_key=True
    )
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    owner = db.relationship(User)
    claimed_at = db.Column(db.DateTime)
    version = db.Column(db.String(32), nullable=False)
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}


class AssignmentError(Exception):
    def __init__(self, message, code=409):
        super().__init__(message)
        self.code = code


def current(record):
    return db.session.get(Assignment, record.id)


def available_to_me(slot):
    return slot is None or slot.owner_id in (None, session.get("user_id"))


def revision(record):
    stamp = record.reviewed_at.isoformat() if record.reviewed_at else "new"
    slot = current(record)
    generation = slot.version if slot else "initial"
    return f"{record.id}/{record.created_at.isoformat()}/{stamp}/{generation}"


def eligible_reviewers():
    return User.query.join(Membership, Membership.user_id == User.id).filter(
        Membership.enabled.is_(True), User.role == "reviewer"
    )


def _stage(slot, owner, reason):
    """Change the version and record the event inside the caller's transaction."""
    former = slot.owner.username if slot.owner else None
    now = utc_now()
    slot.owner = owner
    slot.claimed_at = now if owner else None
    slot.version = token_hex(16)
    if not owner:
        action, detail = "Review released", f"Released from {former}. {reason}"
    elif owner.id == session["user_id"]:
        action, detail = "Review claimed", f"Claimed by {owner.username}."
    else:
        action, detail = "Review assigned", f"Assigned to {owner.username}."
    db.session.add(AuditLog(
        action=action,
        screening_id=slot.screening_id,
        user_id=session["user_id"], username=session["username"], timestamp=now,
        details=detail,
    ))


def change(record, action, expected, target=None):
    if not can("history.assignment") or "user_id" not in session:
        raise AssignmentError("Only reviewers and administrators can claim cases.", 403)
    if action == "assign" and session.get("role") != "admin":
        raise AssignmentError("Only administrators can assign work to another reviewer.", 403)
    if action not in ("claim", "release", "assign"):
        raise AssignmentError("Choose claim, release or assign.", 400)
    if record.status not in OPEN or expected != revision(record):
        raise AssignmentError("This case changed. Check its current status and owner.")
    slot = current(record)
    uid = session["user_id"]
    try:
        if action in ("claim", "assign"):
            if slot and slot.owner_id is not None:
                raise AssignmentError("This case is already claimed.")
            if action == "assign":
                if target is None or not 0 < target < 2**63:
                    raise AssignmentError("Choose an active reviewer.", 400)
                owner = eligible_reviewers().filter(User.id == target).one_or_none()
                if not owner:
                    raise AssignmentError("This reviewer is no longer available. Refresh the list.")
            else:
                owner = db.session.get(User, uid)
            if not slot:
                slot = Assignment(screening_id=record.id)
            _stage(slot, owner, "")
            db.session.add(slot)
        else:
            if not slot or slot.owner_id is None:
                raise AssignmentError("This case is already unassigned.")
            if slot.owner_id != uid and session.get("role") != "admin":
                raise AssignmentError("Only the owner or administrator can release this case.", 403)
            _stage(slot, None, "Manual release.")
        db.session.commit()
    except (IntegrityError, StaleDataError) as exc:
        db.session.rollback()
        raise AssignmentError("The assignment changed. Refresh the case.") from exc
    except SQLAlchemyError as exc:
        db.session.rollback()
        raise AssignmentError("Assignment could not be saved. Try again.", 503) from exc


def release_completed(slot):
    if slot and slot.owner_id is not None:
        _stage(slot, None, "Case completed.")


def release_member(uid):
    for slot in Assignment.query.filter_by(owner_id=uid).all():
        _stage(slot, None, "Account no longer has review access.")
