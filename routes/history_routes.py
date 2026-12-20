import os
from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import db
from models.screening import Screening
from models.document import Document
from routes.auth_routes import login_required
from services.audit_service import log_action

history_bp = Blueprint('history', __name__)


@history_bp.route('/history')
@login_required
def index():
    """Screening history with search and multi-criteria filtering."""
    search = request.args.get('search', '').strip()
    doc_type = request.args.get('doc_type', '').strip()
    risk_level = request.args.get('risk_level', '').strip()
    status = request.args.get('status', '').strip()

    query = Screening.query

    if search:
        search_fmt = f"%{search}%"
        if search.isdigit():
            query = query.filter(
                (Screening.id == int(search)) |
                (Screening.full_name.ilike(search_fmt)) |
                (Screening.document_number.ilike(search_fmt))
            )
        else:
            query = query.filter(
                (Screening.full_name.ilike(search_fmt)) |
                (Screening.document_number.ilike(search_fmt))
            )

    if doc_type:
        query = query.filter(Screening.document_type == doc_type)

    if risk_level in ['LOW', 'MEDIUM', 'HIGH', 'UNRATED']:
        query = query.filter(Screening.risk_level == risk_level)

    if status:
        query = query.filter(Screening.status == status)

    page = request.args.get('page', 1, type=int)
    screenings_pagination = query.order_by(Screening.id.desc()).paginate(page=page, per_page=12, error_out=False)

    return render_template(
        'history.html',
        pagination=screenings_pagination,
        search=search,
        selected_doc_type=doc_type,
        selected_risk=risk_level,
        selected_status=status
    )


@history_bp.route('/history/delete/<int:screening_id>', methods=['POST'])
@login_required
def delete_screening(screening_id):
    """Deletes a screening record and associated files."""
    screening = Screening.query.get_or_404(screening_id)
    doc_id = screening.document_id

    log_action('Record Deleted', screening_id=screening.id, details=f"Screening #{screening.id} deleted by officer.")
    db.session.delete(screening)

    # If document has no other screenings, remove file
    if doc_id:
        doc = Document.query.get(doc_id)
        if doc and not doc.screenings:
            from config import Config
            try:
                p = os.path.join(Config.UPLOAD_FOLDER, doc.stored_filename)
                if os.path.exists(p): os.remove(p)
            except Exception:
                pass
            db.session.delete(doc)

    db.session.commit()
    flash(f"Screening record #{screening_id} deleted successfully.", 'info')
    return redirect(url_for('history.index'))
