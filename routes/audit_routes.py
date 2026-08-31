from flask import Blueprint, render_template, request
from models.audit_log import AuditLog
from routes.auth_routes import login_required

audit_bp = Blueprint('audit', __name__)


@audit_bp.route('/audit')
@login_required
def index():
    """Live audit trail event viewer with search and action filters."""
    action_filter = request.args.get('action', '').strip()
    search = request.args.get('search', '').strip()

    query = AuditLog.query

    if action_filter:
        query = query.filter(AuditLog.action == action_filter)

    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            (AuditLog.username.ilike(search_fmt)) |
            (AuditLog.details.ilike(search_fmt)) |
            (AuditLog.action.ilike(search_fmt))
        )

    page = request.args.get('page', 1, type=int)
    logs_pagination = query.order_by(AuditLog.id.desc()).paginate(page=page, per_page=20, error_out=False)

    actions = [
        'Login', 'Logout', 'Upload', 'Screening Started', 'Screening Completed',
        'Result Viewed', 'Report Generated', 'Report Viewed', 'Review Decision Added',
        'Record Deleted', 'Settings Modified'
    ]

    return render_template(
        'audit.html',
        pagination=logs_pagination,
        actions=actions,
        selected_action=action_filter,
        search=search
    )
