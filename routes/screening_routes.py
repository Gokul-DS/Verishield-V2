import os
import shutil
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, session, send_from_directory, jsonify
)
from werkzeug.utils import secure_filename
from config import Config
from database import db
from models.document import Document
from models.screening import Screening
from models.extracted_data import ExtractedData
from models.validation_result import ValidationResult
from models.forensic_result import ForensicResult
from models.face_result import FaceResult
from routes.auth_routes import login_required
from services.ocr_service import extract_text_and_fields
from services.mrz_service import parse_and_validate_mrz
from services.validation_service import validate_document_data
from services.forensics_service import execute_forensics_pipeline
from services.face_service import process_face_screening
from services.duplicate_service import check_duplicate_records, compute_sha256
from services.watchlist_service import check_demo_watchlist
from services.risk_service import calculate_screening_risk
from services.audit_service import log_action

screening_bp = Blueprint('screening', __name__)


def allowed_file(filename):
    """Checks extension against allowed whitelist."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


@screening_bp.route('/screening', methods=['GET', 'POST'])
@login_required
def new_screening():
    """Document screening intake form and submission handler."""
    if request.method == 'POST':
        full_name = (request.form.get('full_name') or '').strip()
        document_type = (request.form.get('document_type') or 'Passport').strip()
        document_number = (request.form.get('document_number') or '').strip()
        dob = request.form.get('dob', '').strip()
        expiry_date = request.form.get('expiry_date', '').strip()
        nationality = request.form.get('nationality', '').strip()
        gender = request.form.get('gender', '').strip()

        # Handle Files
        doc_file = request.files.get('document_file')
        face_file = request.files.get('presented_face_file')
        demo_scenario = request.form.get('demo_scenario')

        timestamp = int(datetime.utcnow().timestamp())
        stored_doc_name = ""
        target_doc_path = ""
        stored_face_name = None
        target_face_path = None

        # 1. Handle Demo Scenario Shortcut
        if demo_scenario:
            demo_path = os.path.join(Config.DEMO_DATA_FOLDER, demo_scenario)
            if os.path.exists(demo_path):
                stored_doc_name = f"demo_{timestamp}_{demo_scenario}"
                target_doc_path = os.path.join(Config.UPLOAD_FOLDER, stored_doc_name)
                shutil.copyfile(demo_path, target_doc_path)
            else:
                flash(f"Demo file '{demo_scenario}' not found. Please upload a document.", 'danger')
                return render_template('upload.html')
        elif doc_file and doc_file.filename != '':
            if not allowed_file(doc_file.filename):
                flash('Invalid document file format. Allowed: JPG, PNG, PDF.', 'danger')
                return render_template('upload.html')
            orig_name = secure_filename(doc_file.filename)
            stored_doc_name = f"{timestamp}_{orig_name}"
            target_doc_path = os.path.join(Config.UPLOAD_FOLDER, stored_doc_name)
            doc_file.save(target_doc_path)
        else:
            # Fallback to default demo sample if nothing attached
            from services.demo_generator import generate_all_demo_scenarios
            generate_all_demo_scenarios()
            demo_path = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
            stored_doc_name = f"default_{timestamp}.png"
            target_doc_path = os.path.join(Config.UPLOAD_FOLDER, stored_doc_name)
            shutil.copyfile(demo_path, target_doc_path)

        # 2. Handle Presented Face Photo (Optional)
        if face_file and face_file.filename != '' and allowed_file(face_file.filename):
            orig_face_name = secure_filename(face_file.filename)
            stored_face_name = f"face_{timestamp}_{orig_face_name}"
            target_face_path = os.path.join(Config.UPLOAD_FOLDER, stored_face_name)
            face_file.save(target_face_path)

        # 3. PDF Conversion if needed
        ext = os.path.splitext(target_doc_path)[1].lower()
        if ext == '.pdf':
            # Convert first page of PDF to image for computer vision & OCR
            try:
                from pypdf import PdfReader
                from PIL import Image
                reader = PdfReader(target_doc_path)
                pdf_image_found = False
                for page in reader.pages:
                    for img_obj in page.images:
                        img_bytes = img_obj.data
                        converted_png = f"pdf_conv_{timestamp}.png"
                        target_doc_path = os.path.join(Config.UPLOAD_FOLDER, converted_png)
                        with open(target_doc_path, 'wb') as f:
                            f.write(img_bytes)
                        stored_doc_name = converted_png
                        pdf_image_found = True
                        break
                    if pdf_image_found:
                        break
            except Exception:
                pass

        # Compute SHA-256 Hash
        file_hash = compute_sha256(target_doc_path)
        file_size = os.path.getsize(target_doc_path)

        # Create Document DB Record
        doc_record = Document(
            document_type=document_type,
            original_filename=doc_file.filename if (doc_file and doc_file.filename) else stored_doc_name,
            stored_filename=stored_doc_name,
            file_hash=file_hash,
            file_size=file_size,
            presented_face_filename=stored_face_name
        )
        db.session.add(doc_record)
        db.session.flush()

        # Build candidate info dict
        candidate_info = {
            'full_name': full_name,
            'document_type': document_type,
            'document_number': document_number,
            'dob': dob,
            'expiry_date': expiry_date,
            'nationality': nationality,
            'gender': gender
        }

        # -------------------------------------------------------------
        # PIPELINE EXECUTION
        # -------------------------------------------------------------
        log_action('Screening Started', details=f"Initiated screening for document {document_number or stored_doc_name}")

        # 1. OCR Extraction
        ocr_res = extract_text_and_fields(target_doc_path, document_type, candidate_info)
        extracted_fields = ocr_res.get('extracted_fields', {})

        # Populate missing form fields from OCR if not entered manually
        if not full_name and extracted_fields.get('full_name'):
            full_name = extracted_fields['full_name']
            candidate_info['full_name'] = full_name
        if not document_number and extracted_fields.get('document_number'):
            document_number = extracted_fields['document_number']
            candidate_info['document_number'] = document_number
        if not dob and extracted_fields.get('dob'):
            dob = extracted_fields['dob']
            candidate_info['dob'] = dob
        if not expiry_date and extracted_fields.get('expiry_date'):
            expiry_date = extracted_fields['expiry_date']
            candidate_info['expiry_date'] = expiry_date
        if not nationality and extracted_fields.get('nationality'):
            nationality = extracted_fields['nationality']
            candidate_info['nationality'] = nationality

        # Persist Extracted Data
        for fname, fval in extracted_fields.items():
            ed = ExtractedData(
                document_id=doc_record.id,
                field_name=fname,
                field_value=str(fval),
                confidence=ocr_res.get('confidence', 80.0),
                source=ocr_res.get('ocr_mode', 'OCR')
            )
            db.session.add(ed)

        # 2. MRZ Parsing
        mrz_res = parse_and_validate_mrz(ocr_res.get('raw_text', ''))
        if mrz_res.get('has_mrz'):
            for m_key, m_val in mrz_res.get('fields', {}).items():
                ed = ExtractedData(
                    document_id=doc_record.id,
                    field_name=m_key,
                    field_value=str(m_val),
                    confidence=95.0,
                    source='MRZ'
                )
                db.session.add(ed)

        # 3. Document Validation
        validation_results = validate_document_data(candidate_info, ocr_res, mrz_res)

        # 4. Face Detection & Comparison
        face_res = process_face_screening(target_doc_path, target_face_path)

        # 5. Image Forensics
        face_coords = None
        if face_res.get('document_face_coords'):
            try:
                face_coords = [int(x) for x in face_res['document_face_coords'].split(',')]
            except Exception:
                pass
        forensic_results = execute_forensics_pipeline(target_doc_path, document_type, face_coords)

        # 6. Duplicate Records Check
        duplicate_res = check_duplicate_records(candidate_info, file_hash, doc_record.id)

        # 7. Demo Watchlist Check
        watchlist_res = check_demo_watchlist(document_number or extracted_fields.get('document_number'))

        # 8. Composite Risk Engine Scoring
        risk_summary = calculate_screening_risk(
            validation_results,
            forensic_results,
            face_res,
            duplicate_res,
            watchlist_res
        )

        # Persist Screening Session
        screening = Screening(
            document_id=doc_record.id,
            user_id=session.get('user_id'),
            full_name=full_name or 'Unspecified Candidate',
            dob=dob or None,
            gender=gender or None,
            document_type=document_type,
            document_number=document_number or 'UNRECOGNIZED',
            nationality=nationality or None,
            expiry_date=expiry_date or None,
            risk_score=risk_summary['risk_score'],
            risk_level=risk_summary['risk_level'],
            recommendation=risk_summary['recommendation'],
            status='Pending Review',
            is_duplicate=duplicate_res['is_duplicate'],
            is_watchlist_match=watchlist_res['is_match']
        )
        db.session.add(screening)
        db.session.flush()

        # Persist Validation Results
        for v in validation_results:
            vr = ValidationResult(
                screening_id=screening.id,
                check_name=v['check_name'],
                category=v.get('category', 'Validation'),
                status=v['status'],
                message=v['message'],
                score_impact=v['score_impact']
            )
            db.session.add(vr)

        # Persist Forensic Results
        for f in forensic_results:
            fr = ForensicResult(
                screening_id=screening.id,
                check_name=f['check_name'],
                status=f['status'],
                message=f['message'],
                score_impact=f['score_impact'],
                details_json=f.get('details_json')
            )
            db.session.add(fr)

        # Persist Face Result
        fr_face = FaceResult(
            screening_id=screening.id,
            face_detected=face_res['face_detected'],
            face_count=face_res['face_count'],
            document_face_coords=face_res['document_face_coords'],
            similarity_score=face_res['similarity_score'],
            status=face_res['status'],
            message=face_res['message']
        )
        db.session.add(fr_face)

        db.session.commit()

        log_action('Screening Completed', screening_id=screening.id, details=f"Screening #{screening.id} generated risk score {screening.risk_score} ({screening.risk_level})")

        flash(f"Screening analysis complete (Risk: {screening.risk_level}).", 'success')
        return redirect(url_for('screening.screening_result', screening_id=screening.id))

    return render_template('upload.html')


@screening_bp.route('/result/<int:screening_id>')
@login_required
def screening_result(screening_id):
    """Comprehensive screening analysis result page with interactive image viewer."""
    screening = Screening.query.get_or_404(screening_id)
    document = Document.query.get(screening.document_id)
    extracted_data = ExtractedData.query.filter_by(document_id=screening.document_id).all()
    face_result = FaceResult.query.filter_by(screening_id=screening.id).first()

    # Parse details json for forensic results to support viewer overlays
    forensic_items = []
    for f in screening.forensic_results:
        f_dict = f.to_dict()
        if f.details_json:
            try:
                import json
                f_dict['details'] = json.loads(f.details_json)
            except Exception:
                f_dict['details'] = {}
        else:
            f_dict['details'] = {}
        forensic_items.append(f_dict)

    log_action('Result Viewed', screening_id=screening.id, details=f"Viewed screening result #{screening.id}")

    return render_template(
        'result.html',
        screening=screening,
        document=document,
        extracted_data=extracted_data,
        validations=screening.validation_results,
        forensics=forensic_items,
        face=face_result
    )


@screening_bp.route('/result/<int:screening_id>/review', methods=['POST'])
@login_required
def submit_human_review(screening_id):
    """Updates human reviewer decision and notes."""
    screening = Screening.query.get_or_404(screening_id)
    new_status = request.form.get('review_status', 'Reviewed')
    notes = request.form.get('reviewer_notes', '').strip()

    valid_statuses = ['Pending Review', 'Reviewed', 'Requires Manual Verification', 'Cleared After Review']
    if new_status in valid_statuses:
        screening.status = new_status
        screening.reviewer_notes = notes
        screening.reviewed_at = datetime.utcnow()
        screening.reviewed_by = session.get('username', 'Officer')
        db.session.commit()

        log_action('Review Decision Added', screening_id=screening.id, details=f"Status set to '{new_status}' with notes.")
        flash('Human review determination saved successfully.', 'success')

    return redirect(url_for('screening.screening_result', screening_id=screening.id))


@screening_bp.route('/uploads/<filename>')
@login_required
def serve_upload(filename):
    """Safely serves uploaded document files for preview."""
    return send_from_directory(Config.UPLOAD_FOLDER, filename)


@screening_bp.route('/processed/<filename>')
@login_required
def serve_processed(filename):
    """Serves processed ELA and visual forensic maps."""
    return send_from_directory(Config.PROCESSED_FOLDER, filename)
