"""Local vault policy. Only explicitly provisioned team members may sign in."""

from flask import current_app, session

from database import db


class Membership(db.Model):
    __tablename__ = "workspace_members"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)


class Policy(db.Model):
    __tablename__ = "workspace_policy"
    id = db.Column(db.Integer, primary_key=True)
    days = db.Column(db.Integer, nullable=False, default=90)


COMMON = frozenset(
    {
        "root",
        "dashboard.index",
        "history.index",
        "history.queue",
        "auth.login",
        "auth.logout",
        "auth.session_state",
        "auth.continue_session",
        "info.about",
        "info.limitations",
        "settings.index",
        "api.get_stats",
        "api.get_history",
        "api.get_screening",
        "screening.screening_result",
        "screening.serve_upload",
        "screening.serve_processed",
    }
)
PERMISSIONS = {
    "operator": COMMON | {"screening.new_screening", "api.api_screen"},
    "reviewer": COMMON
    | {
        "screening.submit_human_review",
        "history.assignment",
        "api.api_review",
        "report.view_report",
        "report.download_pdf_report",
    },
}


def authorized_user(user):
    if not user:
        return False
    if user.username == current_app.config["DEFAULT_ADMIN_USER"]:
        return user.role == "admin"
    if user.role not in PERMISSIONS:
        return False
    membership = db.session.get(Membership, user.id)
    return bool(membership and membership.enabled)


def can(endpoint):
    role = session.get("role")
    return role == "admin" or endpoint in PERMISSIONS.get(role, ())
