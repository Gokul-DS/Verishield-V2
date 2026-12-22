from database import db
import io
from flask import Blueprint, render_template, send_file, current_app, session
from models.screening import Screening
from models.document import Document
from models.user import User
from routes.auth_routes import login_required
from services.report_service import generate_pdf_report
from services.audit_service import log_action

report_bp = Blueprint('report', __name__)


@report_bp.route('/report/<int:screening_id>')
@login_required
def view_report(screening_id):
    """Interactive web preview of the official screening report."""
    screening = db.get_or_404(Screening, screening_id)
    document = db.session.get(Document, screening.document_id)
    user = db.session.get(User, session.get('user_id')) if 'user_id' in session else None

    log_action('Report Viewed', screening_id=screening.id, details=f"Web report viewed for screening #{screening.id}")

    return render_template(
        'report.html',
        screening=screening,
        document=document,
        user=user
    )


@report_bp.route('/report/<int:screening_id>/download')
@login_required
def download_pdf_report(screening_id):
    """Generates and streams the ReportLab PDF preliminary screening report."""
    screening = db.get_or_404(Screening, screening_id)
    document = db.session.get(Document, screening.document_id)
    user = db.session.get(User, session.get('user_id')) if 'user_id' in session else None

    report_path, pdf_bytes = generate_pdf_report(screening, document, user)
    log_action('Report Generated', screening_id=screening.id, details=f"Downloaded official PDF report for #{screening.id}")

    filename = f"VeriShield_Report_Screening_{screening.id:06d}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=filename
    )
