from flask import Blueprint, flash, redirect, render_template, request, session, url_for, abort

from sqlalchemy.exc import SQLAlchemyError

from database import db
from services.record_filters import (
    FilterError, inputs, date_range, literal_search, page_of, record_id,
)
from models.screening import Screening
from routes.auth_routes import login_required
from services import removal
from services.review_queue import ReviewQueue, options, context
from services.assignments import Assignment, AssignmentError, change

history_bp = Blueprint("history", __name__)


@history_bp.route("/history", methods=["GET", "POST"])
@login_required
def index():
    """Search the local workspace without putting new search terms in URLs."""
    data = inputs()
    filters = {key: data.get(key, "").strip() for key in (
        "search", "doc_type", "risk_level", "status", "start", "end"
    )}
    query = Screening.query
    error = None
    results = None
    try:
        term = filters["search"]
        if term:
            match = literal_search((Screening.full_name, Screening.document_number), term)
            number = record_id(term)
            if number is not None:
                # A leading # requests an exact case instead of a partial number match.
                exact = Screening.id == number
                match = exact if term.startswith("#") else (exact | match)
            query = query.filter(match)
        for key, column in (("doc_type", Screening.document_type),
                            ("risk_level", Screening.risk_level), ("status", Screening.status)):
            if filters[key]:
                query = query.filter(column == filters[key])
        query = date_range(query, Screening.created_at, filters)
        results = page_of(query.order_by(Screening.id.desc()), data, 12)
    except FilterError as exc:
        error = str(exc)
    return render_template(
        "history.html", pagination=results, filters=filters, error=error,
        search=filters["search"][:200], selected_doc_type=filters["doc_type"],
        selected_risk=filters["risk_level"], selected_status=filters["status"],
    ), 400 if error else 200


@history_bp.route("/history/delete/<int:screening_id>", methods=["GET", "POST"])
@login_required
def delete_screening(screening_id):
    """Require a current preview before staging a single removal."""
    if session.get("role") != "admin":
        abort(403)
    screening = db.get_or_404(Screening, screening_id)
    snapshot = removal.preview(screening)
    message = None
    if request.method == "POST":
        if not removal.matches(request.form.get("preview"), snapshot):
            message = "This preview expired or the case changed. Check the current details again."
        elif request.form.get("confirm", "").strip() != f"{screening_id:06d}":
            message = "The number did not match. Check the case ID before confirming."
    if request.method == "GET" or message:
        return render_template(
            "remove_case.html", record=screening, owner=snapshot["owner"],
            others=snapshot["others"], token=removal.issue(snapshot), message=message,
        ), 409 if message else 200

    from services.retention import drain

    try:
        stage_deletion(screening)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return render_template(
            "remove_case.html", record=screening, owner=snapshot["owner"],
            others=snapshot["others"], token=removal.issue(snapshot),
            message="The workspace could not save this deletion. Reload before retrying.",
        ), 503
    try:
        pending = drain()
    except SQLAlchemyError:
        db.session.rollback()
        pending = True
    if pending:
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
    listing = ReviewQueue(options(request.args), session["user_id"])
    return render_template("queue.html", **listing.page_data())


@history_bp.post("/review-queue/<int:screening_id>/assignment")
@login_required
def assignment(screening_id):
    record = db.get_or_404(Screening, screening_id)
    action = request.form.get("action")
    try:
        change(record, action, request.form.get("revision"), request.form.get("reviewer", type=int))
    except AssignmentError as exc:
        if exc.code in (400, 403):
            abort(exc.code)
        flash(str(exc), "warning")
    else:
        messages = {"claim": "Case claimed.", "release": "Case released.", "assign": "Case assigned."}
        flash(messages[action], "success")
    return redirect(url_for("screening.screening_result", screening_id=screening_id,
                            **context(request.args)), code=303)
