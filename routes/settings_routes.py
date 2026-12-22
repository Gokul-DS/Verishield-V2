from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from config import Config
from database import db, get_db_diagnostics
from models.user import User
from models.watchlist_record import WatchlistRecord
from routes.auth_routes import login_required
from services.audit_service import log_action
from services.ocr_service import is_ocr_available
from services.watchlist_service import add_watchlist_record, delete_watchlist_record

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/settings", methods=["GET", "POST"])
@login_required
def index():
    """System settings, profile update, risk weights config, and demo watchlist manager."""
    user = db.session.get(User, session["user_id"])

    if request.method == "POST":
        form_type = request.form.get("form_type")

        # 1. Update Password
        if form_type == "password":
            curr_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not user.check_password(curr_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 12:
                flash("New password must be at least 12 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                from services.local_privacy import revoke

                user.set_password(new_pw)
                db.session.commit()
                log_action(
                    "Settings Modified",
                    details=f"User '{user.username}' changed password.",
                )
                from services.local_privacy import revoke_user

                revoke_user(user.id)
                revoke()
                flash("Password updated successfully!", "success")

        # 2. Add Watchlist Record
        elif form_type == "add_watchlist":
            if not current_app.config["DEMO_MODE"]:
                abort(404)
            doc_num = request.form.get("document_number", "").strip()
            entity_name = request.form.get("entity_name", "").strip()
            reason = request.form.get("reason", "").strip()
            nationality = request.form.get("nationality", "UTOPIA").strip()
            risk_cat = request.form.get("risk_category", "HIGH")

            if doc_num and entity_name and reason:
                add_watchlist_record(
                    doc_num, entity_name, reason, nationality, risk_cat
                )
                log_action(
                    "Settings Modified",
                    details=f"Added Demo Watchlist entry for '{doc_num}' ({entity_name}).",
                )
                flash(
                    f"Watchlist record for '{doc_num}' added successfully.", "success"
                )
            else:
                flash(
                    "Document Number, Entity Name, and Reason are required for watchlist entries.",
                    "danger",
                )

    db_diagnostics = get_db_diagnostics()
    ocr_status = current_app.config["OCR_ENGINE"]
    if current_app.config["DEMO_MODE"] and not is_ocr_available():
        ocr_status = "Demo scenarios only (Tesseract unavailable)"
    watchlist_records = WatchlistRecord.query.order_by(WatchlistRecord.id.desc()).all()

    return render_template(
        "settings.html",
        user=user,
        db_diagnostics=db_diagnostics,
        ocr_status=ocr_status,
        watchlist_records=watchlist_records,
        config=Config,
    )


@settings_bp.route("/settings/watchlist/delete/<int:record_id>", methods=["POST"])
@login_required
def delete_watchlist(record_id):
    """Deletes an entry from the demo watchlist."""
    if not current_app.config["DEMO_MODE"]:
        abort(404)
    rec = db.session.get(WatchlistRecord, record_id)
    doc_num = rec.document_number if rec else "Unknown"
    if delete_watchlist_record(record_id):
        log_action(
            "Settings Modified", details=f"Deleted Watchlist record for '{doc_num}'."
        )
        flash(f"Watchlist record for '{doc_num}' removed.", "info")
    return redirect(url_for("settings.index"))
