"""Administrator-only local team and retention controls."""

import re
from datetime import timedelta
from hashlib import sha256

from flask import Blueprint, abort, flash, redirect, render_template, request, session

from clock_utc import utc_now
from database import db
from models.audit_log import AuditLog
from models.screening import Screening
from models.user import User
from routes.auth_routes import login_required
from routes.history_routes import stage_deletion
from services.access import PERMISSIONS, Membership, Policy
from services.assignments import Assignment, OPEN, release_member
from services.local_privacy import revoke_user
from services.retention import drain

team_bp = Blueprint("team", __name__)
WINDOWS = (30, 60, 90, 180, 365)


def workload(members):
    """One aggregate query. Do not load applicant details into the workload list."""
    from sqlalchemy import case, func

    cutoff = utc_now() - timedelta(hours=24)
    counts = db.session.query(
        Assignment.owner_id,
        func.count(Screening.id).label("total"),
        func.count(case((Screening.status == OPEN[1], 1))).label("manual"),
        func.count(case((Screening.created_at <= cutoff, 1))).label("aged"),
        func.min(Screening.created_at).label("oldest"),
    ).select_from(Screening).outerjoin(
        Assignment, Assignment.screening_id == Screening.id
    ).filter(Screening.status.in_(OPEN)).group_by(Assignment.owner_id).all()
    grouped = {row.owner_id: row for row in counts}
    people = [(None, "Unassigned", "free"), (session["user_id"], "My cases", "mine")]
    people.extend(
        (user.id, user.username, None) for user, member in members
        if member.enabled and user.role == "reviewer"
    )
    return [(name, scope, grouped.get(uid)) for uid, name, scope in people]


def candidates(days):
    cutoff = utc_now() - timedelta(days=days)
    rows = (
        Screening.query.filter(
            Screening.created_at < cutoff,
            Screening.status.in_(("Reviewed", "Cleared After Review")),
        )
        .order_by(Screening.id)
        .all()
    )
    digest = sha256(
        str(
            (days, [(r.id, r.created_at, r.status, r.reviewed_at) for r in rows])
        ).encode()
    )
    return rows, digest.hexdigest()


@team_bp.route("/team", methods=["GET", "POST"])
@login_required
def index():
    if session.get("role") != "admin":
        abort(403)
    policy = db.session.get(Policy, 1)
    days = policy.days if policy else 90
    if request.method == "GET":
        rows, stamp = candidates(days)
        members = (
            db.session.query(User, Membership)
            .join(Membership, Membership.user_id == User.id)
            .order_by(User.username)
            .all()
        )
        return render_template(
            "team.html",
            members=members,
            workloads=workload(members),
            days=days,
            windows=WINDOWS,
            rows=rows,
            stamp=stamp,
        )

    action = request.form.get("action")
    role = request.form.get("role")
    if action == "add":
        name = request.form.get("name", "").strip().lower()
        password = request.form.get("password", "")
        if (
            not re.fullmatch("[a-z][a-z0-9_-]{1,31}", name)
            or role not in PERMISSIONS
            or not 12 <= len(password) <= 128
            or not password.strip()
        ):
            abort(400, "Check the username, role and password length.")
        email = name + "@team.invalid"
        if User.query.filter(
            (db.func.lower(User.username) == name) | (User.email == email)
        ).first():
            flash("That username is already in use.", "warning")
            return redirect("/team")
        user = User(username=name, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        db.session.add(Membership(user_id=user.id, enabled=True))
        detail = f"Created {role} account {name}."
    elif action in ("disable", "enable", "role"):
        uid = request.form.get("uid", type=int)
        member = db.get_or_404(Membership, uid)
        user = db.get_or_404(User, uid)
        if uid == session["user_id"] or user.role not in PERMISSIONS:
            abort(403)
        if action == "role":
            if role not in PERMISSIONS:
                abort(400)
            user.role = role
        else:
            member.enabled = action == "enable"
        if not member.enabled or user.role != "reviewer":
            release_member(uid)
        revoke_user(uid)
        detail = f"{user.username} · {user.role} · {'enabled' if member.enabled else 'disabled'}."
    elif action == "window":
        days = request.form.get("days", type=int)
        if days not in WINDOWS:
            abort(400)
        db.session.merge(Policy(id=1, days=days))
        detail = f"Retention preview set to {days} days."
    elif action == "purge":
        rows, stamp = candidates(days)
        if (
            not rows
            or request.form.get("stamp") != stamp
            or request.form.get("confirm") != "DELETE"
        ):
            abort(
                409, "Selection changed or confirmation missing. Refresh the preview."
            )
        for row in rows:
            stage_deletion(row)
            db.session.flush()
        detail = f"Removed {len(rows)} completed screenings older than {days} days."
    else:
        abort(400)
    db.session.add(
        AuditLog(
            user_id=session["user_id"],
            username=session["username"],
            action="Workspace updated",
            details=detail,
        )
    )
    db.session.commit()
    if action == "purge" and drain():
        flash("File cleanup pending. Close locked files and restart.", "warning")
    flash(detail, "success")
    return redirect("/team")
