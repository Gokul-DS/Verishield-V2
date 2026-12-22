from services.reviews import ReviewError, revision, save_review, timeline
from services.access import can
from services.review_queue import ReviewQueue, context, options
from services.assignments import OPEN, current, available_to_me, eligible_reviewers
from flask import abort
from pathlib import Path
import json
from datetime import datetime
from flask import current_app
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, session, send_from_directory
)
from config import Config
from database import db
from models.document import Document
from models.screening import Screening
from models.extracted_data import ExtractedData
from models.face_result import FaceResult
from routes.auth_routes import login_required
from services.ocr_service import OcrError
from services.screening_service import screen_upload
from services.audit_service import log_action

screening_bp = Blueprint('screening', __name__)


@screening_bp.route('/screening', methods=['GET', 'POST'])
@login_required
def new_screening():
    """Document screening intake form and submission handler."""
    if request.method == 'POST':
        doc_file = request.files.get('document_file')
        demo_scenario = request.form.get('demo_scenario')
        if current_app.config['DEMO_MODE'] and demo_scenario and not doc_file:
            samples = {
                'demo_scenario_1_normal.png': 1,
                'demo_scenario_2_expired.png': 2,
                'demo_scenario_3_mismatch.png': 3,
                'demo_scenario_4_tampered.png': 4,
                'demo_scenario_5_watchlist.png': 5,
            }
            if demo_scenario in samples:
                return redirect(url_for('demo.run_scenario', scenario_id=samples[demo_scenario]))

        try:
            screening, _, _ = screen_upload(doc_file, request.form, request.files.get('presented_face_file'))
        except OcrError as exc:
            flash(str(exc), 'danger')
            return render_template('upload.html')

        if screening.risk_level == 'UNRATED':
            flash("Manual verification required. The scan could not be rated.", 'warning')
        else:
            flash(f"Screening analysis complete (Risk: {screening.risk_level}).", 'success')
        return redirect(url_for('screening.screening_result', screening_id=screening.id))

    return render_template('upload.html')


@screening_bp.route('/result/<int:screening_id>')
@login_required
def screening_result(screening_id):
    """Comprehensive screening analysis result page with interactive image viewer."""
    screening = db.get_or_404(Screening, screening_id)
    document = db.session.get(Document, screening.document_id)
    extracted_data = ExtractedData.query.filter_by(document_id=screening.document_id).all()
    regions = next((json.loads(row.field_value) for row in extracted_data
                    if row.source == 'OCR_REGIONS'), [])
    extracted_data = [row for row in extracted_data if row.source != 'OCR_REGIONS']
    face_result = FaceResult.query.filter_by(screening_id=screening.id).first()

    # Parse details json for forensic results to support viewer overlays
    forensic_items = []
    for f in screening.forensic_results:
        f_dict = f.to_dict()
        if f.details_json:
            try:
                f_dict['details'] = json.loads(f.details_json)
            except Exception:
                f_dict['details'] = {}
        else:
            f_dict['details'] = {}
        forensic_items.append(f_dict)

    log_action('Result Viewed', screening_id=screening.id, details=f"Viewed screening result #{screening.id}")

    slot = current(screening)
    can_assign = (
        session.get("role") == "admin" and screening.status in OPEN
        and (not slot or slot.owner_id is None)
    )
    return render_template(
        'result.html',
        screening=screening,
        queue_args=context(request.args),
        review_revision=revision(screening),
        is_open=screening.status in OPEN,
        assignment=slot,
        reviewers=eligible_reviewers().order_by("username").all() if can_assign else [],
        may_edit=available_to_me(slot),
        decisions=timeline(screening) if can("screening.submit_human_review") else [],
        document=document,
        extracted_data=extracted_data,
        validations=screening.validation_results,
        forensics=forensic_items,
        regions=regions, face=face_result
    )


@screening_bp.route('/result/<int:screening_id>/review', methods=['POST'])
@login_required
def submit_human_review(screening_id):
    """Updates human reviewer decision and notes."""
    screening = db.get_or_404(Screening, screening_id)
    queue_args = context(request.args)
    try:
        save_review(screening, request.form.get("review_status"),
                    request.form.get("reviewer_notes", ""),
                    request.form.get("revision", ""))
    except ReviewError as exc:
        flash(str(exc), "warning")
    else:
        flash(f"Review saved for case #{screening.id:06d}.", "success")
        if queue_args and request.form.get("after") == "next":
            params = options(request.args)
            following = ReviewQueue(params, session["user_id"]).next_case(screening)
            if following:
                next_id, queue_args["page"] = following
                return redirect(url_for("screening.screening_result", screening_id=next_id,
                                        **queue_args), code=303)
            flash("No more available cases follow this one in your current view.", "info")
            return redirect(url_for("history.queue", **params), code=303)

    return redirect(url_for("screening.screening_result", screening_id=screening.id,
                            **queue_args))


@screening_bp.route('/uploads/<filename>')
@login_required
def serve_upload(filename):
    """Safely serves uploaded document files for preview."""
    if not Document.query.filter((Document.stored_filename == filename) |
                                 (Document.presented_face_filename == filename)).first():
        abort(404)
    if (Path(Config.UPLOAD_FOLDER) / filename).is_symlink():
        abort(404)
    import vault
    if vault.active:
        from services.private_files import serve
        return serve(filename)
    return send_from_directory(Config.UPLOAD_FOLDER, filename)


@screening_bp.route('/processed/<filename>')
@login_required
def serve_processed(filename):
    """Serves processed ELA and visual forensic maps."""
    if not filename.startswith('ela_vis_') or not filename.endswith('.png'):
        abort(404)
    if not Document.query.filter(Document.stored_filename.in_(
            [filename[8:-4] + ext for ext in ('.jpg', '.png', '.jpeg')])).first():
        abort(404)
    if (Path(Config.PROCESSED_FOLDER) / filename).is_symlink():
        abort(404)
    import vault
    if vault.active:
        from services.private_files import serve
        return serve(filename)
    return send_from_directory(Config.PROCESSED_FOLDER, filename)
