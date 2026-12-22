from services.reviews import ReviewError, revision, save_review
from services.assignments import current
from datetime import datetime
from flask import current_app
from flask import Blueprint, request, jsonify, session
from database import db
from models.document import Document
from models.screening import Screening
from models.watchlist_record import WatchlistRecord
from services.ocr_service import OcrError
from services.screening_service import screen_upload

api_bp = Blueprint('api', __name__, url_prefix='/api')


@api_bp.before_request
def require_live_session():
    if not current_app.config['DEMO_MODE'] and 'user_id' not in session:
        return jsonify(status='error', message='Sign in to screen or review documents.'), 401


@api_bp.route('/dashboard/stats', methods=['GET'])
def get_stats():
    """Returns system-wide screening metrics in JSON format."""
    total = Screening.query.count()
    low = Screening.query.filter_by(risk_level='LOW').count()
    med = Screening.query.filter_by(risk_level='MEDIUM').count()
    high = Screening.query.filter_by(risk_level='HIGH').count()
    requires_review = Screening.query.filter(
        Screening.status.in_(['Pending Review', 'Requires Manual Verification'])
    ).count()

    return jsonify({
        'status': 'success',
        'data': {
            'total_screenings': total,
            'low_risk_count': low,
            'unrated_count': total - low - med - high,
            'medium_risk_count': med,
            'high_risk_count': high,
            'requires_review_count': requires_review
        }
    })


@api_bp.route('/screening/<int:screening_id>', methods=['GET'])
def get_screening(screening_id):
    """Retrieves full screening details in JSON."""
    screening = db.session.get(Screening, screening_id)
    if not screening:
        return jsonify({'status': 'error', 'message': 'Screening record not found'}), 404

    assignment = current(screening)
    document = db.session.get(Document, screening.document_id)
    validations = [v.to_dict() for v in screening.validation_results]
    forensics = [f.to_dict() for f in screening.forensic_results]
    face = screening.face_results[0].to_dict() if screening.face_results else None

    return jsonify({
        'status': 'success',
        'data': {
            'screening': screening.to_dict(),
            'revision': revision(screening),
            'assigned_to': assignment.owner.username if assignment and assignment.owner else None,
            'document': document.to_dict() if document else None,
            'validations': validations,
            'forensics': forensics,
            'face_comparison': face
        }
    })


@api_bp.route('/history', methods=['GET'])
def get_history():
    """Returns recent screening history."""
    limit = request.args.get('limit', 20, type=int)
    records = Screening.query.order_by(Screening.id.desc()).limit(limit).all()
    return jsonify({
        'status': 'success',
        'data': [s.to_dict() for s in records]
    })


@api_bp.route('/review/<int:screening_id>', methods=['POST'])
def api_review(screening_id):
    """Updates human review status via JSON payload."""
    screening = db.session.get(Screening, screening_id)
    if not screening:
        return jsonify({'status': 'error', 'message': 'Screening not found'}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(status="error", message="Expected a JSON object."), 400
    try:
        save_review(screening, payload.get("status"),
                    payload.get("notes", screening.reviewer_notes or ""),
                    payload.get("revision", revision(screening)), api=True)
    except ReviewError as exc:
        return jsonify(status="error", message=str(exc)), exc.code
    return jsonify(status="success", revision=revision(screening),
                   message=f"Screening #{screening_id} status updated to '{screening.status}'.")


@api_bp.route('/watchlist', methods=['GET'])
def get_watchlist():
    """Returns active demo watchlist records."""
    if not current_app.config['DEMO_MODE']:
        return jsonify(status='error', message='Demo watchlist disabled.'), 404
    records = WatchlistRecord.query.filter_by(status='ACTIVE').all()
    return jsonify({
        'status': 'success',
        'data': [r.to_dict() for r in records]
    })


@api_bp.route('/screen', methods=['POST'])
def api_screen():
    """Programmatically triggers document screening from multipart upload."""
    doc_file = request.files.get('document_file')
    if not doc_file or doc_file.filename == '':
        return jsonify({'status': 'error', 'message': 'No document_file provided.'}), 400

    try:
        screening, ocr_res, validation_results = screen_upload(
            doc_file, request.form, request.files.get('presented_face_file'))
    except OcrError as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), exc.status_code

    return jsonify({
        'status': 'success',
        'data': {
            'screening_id': screening.id,
            'extracted_fields': ocr_res['extracted_fields'],
            'ocr_mode': ocr_res['ocr_mode'],
            'ocr_confidence': ocr_res['confidence'],
            'ocr_warnings': [v['message'] for v in validation_results if v['category'] == 'Evidence source' and v['status'] == 'WARN'],
            'risk_score': screening.reported_score,
            'risk_level': screening.risk_level,
            'recommendation': screening.recommendation,
            'is_duplicate': screening.is_duplicate,
            'review_status': screening.status,
            'is_watchlist_match': screening.is_watchlist_match if current_app.config['DEMO_MODE'] else None
        }
    })
