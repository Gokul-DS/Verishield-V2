import os
from datetime import datetime
from flask import Blueprint, request, jsonify, session
from werkzeug.utils import secure_filename
from config import Config
from database import db
from models.document import Document
from models.screening import Screening
from models.extracted_data import ExtractedData
from models.validation_result import ValidationResult
from models.forensic_result import ForensicResult
from models.face_result import FaceResult
from models.watchlist_record import WatchlistRecord
from services.ocr_service import OcrError
from services.upload_service import prepare_upload
from services.mrz_service import parse_and_validate_mrz
from services.validation_service import validate_document_data
from services.forensics_service import execute_forensics_pipeline
from services.face_service import process_face_screening
from services.duplicate_service import check_duplicate_records, compute_sha256
from services.watchlist_service import check_demo_watchlist
from services.risk_service import calculate_screening_risk
from services.audit_service import log_action

api_bp = Blueprint('api', __name__, url_prefix='/api')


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
            'medium_risk_count': med,
            'high_risk_count': high,
            'requires_review_count': requires_review
        }
    })


@api_bp.route('/screening/<int:screening_id>', methods=['GET'])
def get_screening(screening_id):
    """Retrieves full screening details in JSON."""
    screening = Screening.query.get(screening_id)
    if not screening:
        return jsonify({'status': 'error', 'message': 'Screening record not found'}), 404

    document = Document.query.get(screening.document_id)
    validations = [v.to_dict() for v in screening.validation_results]
    forensics = [f.to_dict() for f in screening.forensic_results]
    face = screening.face_results[0].to_dict() if screening.face_results else None

    return jsonify({
        'status': 'success',
        'data': {
            'screening': screening.to_dict(),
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
    screening = Screening.query.get(screening_id)
    if not screening:
        return jsonify({'status': 'error', 'message': 'Screening not found'}), 404

    payload = request.get_json() or {}
    new_status = payload.get('status', 'Reviewed')
    notes = payload.get('notes', '')

    valid_statuses = ['Pending Review', 'Reviewed', 'Requires Manual Verification', 'Cleared After Review']
    if new_status in valid_statuses:
        screening.status = new_status
        screening.reviewer_notes = notes
        screening.reviewed_at = datetime.utcnow()
        screening.reviewed_by = session.get('username', 'API Officer')
        db.session.commit()
        log_action('Review Decision Added (API)', screening_id=screening.id, details=f"Status set to {new_status}")
        return jsonify({'status': 'success', 'message': f"Screening #{screening_id} status updated to '{new_status}'."})

    return jsonify({'status': 'error', 'message': 'Invalid review status value.'}), 400


@api_bp.route('/watchlist', methods=['GET'])
def get_watchlist():
    """Returns active demo watchlist records."""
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

    full_name = request.form.get('full_name', '')
    doc_type = request.form.get('document_type', 'Passport')
    doc_number = request.form.get('document_number', '')

    candidate_info = {
        'full_name': full_name,
        'document_type': doc_type,
        'document_number': doc_number
    }

    try:
        scan = prepare_upload(doc_file, candidate_info)
    except OcrError as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), exc.status_code

    target_path = str(scan.path)
    ocr_res = scan.ocr
    orig_name = secure_filename(doc_file.filename)
    file_hash = compute_sha256(target_path)
    file_size = os.path.getsize(target_path)

    doc_record = Document(
        document_type=doc_type,
        original_filename=orig_name,
        stored_filename=scan.path.name,
        mime_type='image/png' if scan.path.suffix == '.png' else 'image/jpeg',
        file_hash=file_hash,
        file_size=file_size
    )
    db.session.add(doc_record)
    db.session.flush()

    for field, value in ocr_res['extracted_fields'].items():
        db.session.add(ExtractedData(
            document_id=doc_record.id, field_name=field, field_value=str(value),
            confidence=ocr_res['confidence'], source=ocr_res['ocr_mode']
        ))

    mrz_res = parse_and_validate_mrz(ocr_res.get('raw_text', ''))
    validation_results = validate_document_data(candidate_info, ocr_res, mrz_res)
    face_res = process_face_screening(target_path)
    forensic_results = execute_forensics_pipeline(target_path, doc_type)
    duplicate_res = check_duplicate_records(candidate_info, file_hash, doc_record.id)
    watchlist_res = check_demo_watchlist(doc_number or ocr_res.get('extracted_fields', {}).get('document_number'))

    risk_summary = calculate_screening_risk(
        validation_results,
        forensic_results,
        face_res,
        duplicate_res,
        watchlist_res
    )

    screening = Screening(
        document_id=doc_record.id,
        user_id=session.get('user_id'),
        full_name=full_name or ocr_res.get('extracted_fields', {}).get('full_name', 'Unknown'),
        document_type=doc_type,
        document_number=doc_number or ocr_res.get('extracted_fields', {}).get('document_number', 'UNRECOGNIZED'),
        risk_score=risk_summary['risk_score'],
        risk_level=risk_summary['risk_level'],
        recommendation=risk_summary['recommendation'],
        status='Pending Review',
        is_duplicate=duplicate_res['is_duplicate'],
        is_watchlist_match=watchlist_res['is_match']
    )
    db.session.add(screening)
    db.session.flush()

    for v in validation_results:
        db.session.add(ValidationResult(screening_id=screening.id, check_name=v['check_name'], category=v['category'], status=v['status'], message=v['message'], score_impact=v['score_impact']))
    for f in forensic_results:
        db.session.add(ForensicResult(screening_id=screening.id, check_name=f['check_name'], status=f['status'], message=f['message'], score_impact=f['score_impact']))
    db.session.add(FaceResult(screening_id=screening.id, face_detected=face_res['face_detected'], face_count=face_res['face_count'], similarity_score=face_res['similarity_score'], status=face_res['status'], message=face_res['message']))

    db.session.commit()

    return jsonify({
        'status': 'success',
        'data': {
            'screening_id': screening.id,
            'ocr_mode': ocr_res['ocr_mode'],
            'ocr_confidence': ocr_res['confidence'],
            'ocr_warnings': [v['message'] for v in validation_results if v['category'] == 'Evidence source'],
            'risk_score': screening.risk_score,
            'risk_level': screening.risk_level,
            'recommendation': screening.recommendation,
            'is_duplicate': screening.is_duplicate,
            'is_watchlist_match': screening.is_watchlist_match
        }
    })
