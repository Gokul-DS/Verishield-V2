from flask import Blueprint, flash, redirect, render_template, request, session, url_for, abort

from database import db
from models.screening import Screening
from routes.auth_routes import login_required
from models.user import User
from services.assignments import Assignment, AssignmentError, change

history_bp = Blueprint("history", __name__)


@history_bp.route("/history")
@login_required
def index():
    """Screening history with search and multi-criteria filtering."""
    search = request.args.get("search", "").strip()
    doc_type = request.args.get("doc_type", "").strip()
    risk_level = request.args.get("risk_level", "").strip()
    status = request.args.get("status", "").strip()

    query = Screening.query

    if search:
        search_fmt = f"%{search}%"
        if search.isdigit():
            query = query.filter(
                (Screening.id == int(search))
                | (Screening.full_name.ilike(search_fmt))
                | (Screening.document_number.ilike(search_fmt))
            )
        else:
            query = query.filter(
                (Screening.full_name.ilike(search_fmt))
                | (Screening.document_number.ilike(search_fmt))
            )

    if doc_type:
        query = query.filter(Screening.document_type == doc_type)

    if risk_level in ["LOW", "MEDIUM", "HIGH", "UNRATED"]:
        query = query.filter(Screening.risk_level == risk_level)

    if status:
        query = query.filter(Screening.status == status)

    page = request.args.get("page", 1, type=int)
    screenings_pagination = query.order_by(Screening.id.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template(
        "history.html",
        pagination=screenings_pagination,
        search=search,
        selected_doc_type=doc_type,
        selected_risk=risk_level,
        selected_status=status,
    )


@history_bp.route("/history/delete/<int:screening_id>", methods=["POST"])
@login_required
def delete_screening(screening_id):
    """Deletes a screening record and associated files."""
    screening = db.get_or_404(Screening, screening_id)
    stage_deletion(screening)
    from services.retention import drain

    db.session.commit()
    if drain():
        flash(
            "Record deleted. File cleanup pending. Close locked files and restart VeriShield.",
            "warning",
        )
    else:
        flash(f"Screening record #{screening_id} deleted successfully.", "info")
    return redirect(url_for("history.index"))


def stage_deletion(screening):
    """Stage related rows and cleanup jobs in the caller's transaction."""
    screening_id = screening.id
    from pathlib import Path


    from models.audit_log import AuditLog
    from services.retention import schedule

    assignment = db.session.get(Assignment, screening_id)
    if assignment:
        db.session.delete(assignment)
        db.session.flush()
    doc = screening.document
    if doc and Screening.query.filter_by(document_id=doc.id).count() == 1:
        schedule("UPLOAD_FOLDER", doc.stored_filename)
        schedule("UPLOAD_FOLDER", doc.presented_face_filename)
        schedule("PROCESSED_FOLDER", f"ela_vis_{Path(doc.stored_filename).stem}.png")
        schedule("PROCESSED_FOLDER", f"ela_temp_{doc.stored_filename}.jpg")
        db.session.delete(doc)
    else:
        db.session.delete(screening)
    schedule("REPORTS_FOLDER", f"report_screening_{screening_id:06d}.pdf")
    db.session.add(
        AuditLog(
            action="Record Deleted",
            user_id=session["user_id"],
            username=session["username"],
            details=f"Screening #{screening_id} removed.",
        )
    )


@history_bp.get("/review-queue")
@login_required
def queue():
    """Show only open work, with a stable tie-breaker for batch imports."""
    from datetime import timedelta

    from sqlalchemy import case, func
    from clock_utc import utc_now

    now = utc_now()
    pending = Screening.status == "Pending Review"
    manual = Screening.status == "Requires Manual Verification"
    aged = Screening.created_at <= now - timedelta(hours=24)
    owner = request.args.get("owner", "all")
    scopes = {
        "all": None,
        "mine": Assignment.owner_id == session["user_id"],
        "free": Assignment.owner_id.is_(None),
        "taken": Assignment.owner_id.isnot(None),
    }
    if owner not in scopes:
        owner = "all"
    opened = Screening.query.outerjoin(
        Assignment, Assignment.screening_id == Screening.id
    ).filter(pending | manual)
    if owner != "all":
        opened = opened.filter(scopes[owner])
    filters = {"all": None, "pending": pending, "manual": manual, "aged": aged}
    view = request.args.get("view", "all")
    if view not in filters:
        view = "all"

    counts = opened.with_entities(
        func.count(Screening.id),
        *(func.count(case((condition, 1))) for condition in (pending, manual, aged))
    ).one()
    totals = dict(zip(filters, counts))
    query = opened if view == "all" else opened.filter(filters[view])
    size = 12
    pages = max(1, (totals[view] + size - 1) // size)
    page = min(pages, max(1, request.args.get("page", 1, type=int)))
    newest = request.args.get("sort") == "newest"
    order = (Screening.created_at, Screening.id)
    if newest:
        order = tuple(column.desc() for column in order)
    rows = query.outerjoin(User, User.id == Assignment.owner_id).with_entities(
        Screening.id, Screening.document_type, Screening.status, Screening.created_at,
        User.username.label("owner_name"), Assignment.owner_id,
    ).order_by(*order).offset((page - 1) * size).limit(size).all()

    return render_template(
        "queue.html", rows=rows, totals=totals, view=view, page=page, pages=pages,
        sort="newest" if newest else "oldest", now=now, owner=owner,
    )


@history_bp.post("/review-queue/<int:screening_id>/assignment")
@login_required
def assignment(screening_id):
    record = db.get_or_404(Screening, screening_id)
    action = request.form.get("action")
    try:
        change(record, action, request.form.get("revision"))
    except AssignmentError as exc:
        if exc.code in (400, 403):
            abort(exc.code)
        flash(str(exc), "warning")
    else:
        flash("Case claimed." if action == "claim" else "Case released.", "success")
    return redirect(url_for("screening.screening_result", screening_id=screening_id), code=303)
