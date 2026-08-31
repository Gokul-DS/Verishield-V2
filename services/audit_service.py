from flask import request, session
from database import db
from models.audit_log import AuditLog


def log_action(action, screening_id=None, details=None, user_id=None, username=None):
    """
    Records an action event in the audit trail database.
    Actions: Login, Logout, Upload, Screening Started, Screening Completed,
             Result Viewed, Report Generated, Reviewer Note Added, Status Changed, Record Deleted, Settings Modified
    """
    try:
        if user_id is None:
            user_id = session.get('user_id')
        if username is None:
            username = session.get('username', 'System')

        ip_addr = request.remote_addr if request else '127.0.0.1'

        log_entry = AuditLog(
            user_id=user_id,
            username=username,
            action=action,
            screening_id=screening_id,
            ip_address=ip_addr,
            details=details
        )
        db.session.add(log_entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
