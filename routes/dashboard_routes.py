from flask import current_app, Blueprint, render_template
from routes.auth_routes import login_required
from models.screening import Screening
from models.document import Document
from models.watchlist_record import WatchlistRecord
from database import get_db_diagnostics
from services.ocr_service import is_ocr_available

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Main dashboard displaying live metrics, risk breakdown, and recent screenings."""
    total_screenings = Screening.query.count()
    low_risk = Screening.query.filter_by(risk_level='LOW').count()
    med_risk = Screening.query.filter_by(risk_level='MEDIUM').count()
    high_risk = Screening.query.filter_by(risk_level='HIGH').count()
    requires_review = Screening.query.filter(
        Screening.status.in_(['Pending Review', 'Requires Manual Verification'])
    ).count()

    recent_screenings = Screening.query.order_by(Screening.id.desc()).limit(8).all()
    db_diagnostics = get_db_diagnostics()
    ocr_status = current_app.config['OCR_ENGINE']
    if current_app.config['DEMO_MODE'] and not is_ocr_available():
        ocr_status = 'Demo scenarios only (Tesseract unavailable)'

    return render_template(
        'dashboard.html',
        manual=Screening.query.filter_by(status='Requires Manual Verification').count(),
        total=total_screenings,
        low_risk=low_risk,
        med_risk=med_risk,
        high_risk=high_risk,
        requires_review=requires_review,
        recent=recent_screenings,
        db_diagnostics=db_diagnostics,
        ocr_status=ocr_status
    )
