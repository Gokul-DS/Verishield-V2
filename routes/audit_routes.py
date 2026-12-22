from flask import Blueprint, render_template

from database import db
from models.audit_log import AuditLog
from routes.auth_routes import login_required
from services.record_filters import (
    FilterError, inputs, date_range, literal_search, page_of, record_id,
)

audit_bp = Blueprint("audit", __name__)


@audit_bp.route("/audit", methods=["GET", "POST"])
@login_required
def index():
    """Show recorded actions with optional case, text and UTC date filters."""
    data = inputs()
    filters = {key: data.get(key, "").strip() for key in (
        "action", "search", "case_id", "start", "end"
    )}
    actions = [row[0] for row in db.session.query(AuditLog.action)
               .distinct().order_by(AuditLog.action).all()]
    query = AuditLog.query
    results = error = None
    try:
        if filters["action"]:
            query = query.filter(AuditLog.action == filters["action"])
        if filters["case_id"]:
            number = record_id(filters["case_id"])
            if number is None:
                raise FilterError("Enter a positive case number, for example #000123.")
            query = query.filter(AuditLog.screening_id == number)
        if filters["search"]:
            query = query.filter(literal_search(
                (AuditLog.username, AuditLog.details, AuditLog.action), filters["search"]
            ))
        query = date_range(query, AuditLog.timestamp, filters)
        results = page_of(query.order_by(AuditLog.id.desc()), data, 20)
    except FilterError as exc:
        error = str(exc)
    return render_template(
        "audit.html", pagination=results, filters=filters, actions=actions,
        selected_action=filters["action"], search=filters["search"][:200], error=error,
    ), 400 if error else 200
