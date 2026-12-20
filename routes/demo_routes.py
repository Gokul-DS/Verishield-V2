import os
import shutil
from uuid import uuid4
from flask import Blueprint, redirect, url_for, flash, session
from config import Config
from database import db
from models.document import Document
from models.screening import Screening
from models.validation_result import ValidationResult
from models.forensic_result import ForensicResult
from models.face_result import FaceResult
from models.extracted_data import ExtractedData
from routes.auth_routes import login_required
from services.demo_generator import generate_all_demo_scenarios
from services.ocr_service import extract_text_and_fields
from services.mrz_service import parse_and_validate_mrz
from services.validation_service import validate_document_data
from services.forensics_service import execute_forensics_pipeline
from services.face_service import process_face_screening
from services.duplicate_service import check_duplicate_records, compute_sha256
from services.watchlist_service import check_demo_watchlist
from services.risk_service import calculate_screening_risk
from services.audit_service import log_action

demo_bp = Blueprint('demo', __name__, url_prefix='/demo')


@demo_bp.route('/run/<int:scenario_id>')
@login_required
def run_scenario(scenario_id):
    """Executes one of the 5 predefined synthetic demo scenarios with 1-click."""
    generate_all_demo_scenarios()

    scenarios_meta = {
        1: {'file': 'demo_scenario_1_normal.png', 'name': 'ALEX MORGAN', 'type': 'Passport', 'num': 'L89201145', 'dob': '1992-05-14', 'exp': '2032-05-13', 'nat': 'UTOPIAN'},
        2: {'file': 'demo_scenario_2_expired.png', 'name': 'JORDAN SMITH', 'type': 'Visa', 'num': 'V90823411', 'dob': '1988-11-20', 'exp': '2021-08-10', 'nat': 'SAMPLELAND'},
        3: {'file': 'demo_scenario_3_mismatch.png', 'name': 'TAYLOR REED', 'type': 'Passport', 'num': 'P55443322', 'dob': '1995-02-18', 'exp': '2030-02-17', 'nat': 'UTOPIAN'},
        4: {'file': 'demo_scenario_4_tampered.png', 'name': 'CASEY CHEN', 'type': 'National ID', 'num': 'ID44882200', 'dob': '2001-09-30', 'exp': '2035-09-29', 'nat': 'DEMOSTATE'},
        5: {'file': 'demo_scenario_5_watchlist.png', 'name': 'DEMO SUSPECT ALPHA', 'type': 'Passport', 'num': 'WL99887766', 'dob': '1984-07-12', 'exp': '2029-07-11', 'nat': 'UTOPIA'},
    }

    sc = scenarios_meta.get(scenario_id, scenarios_meta[1])
    run_id = uuid4().hex

    src = os.path.join(Config.DEMO_DATA_FOLDER, sc['file'])
    stored_name = f"demo_sc{scenario_id}_{run_id}_{sc['file']}"
    target_path = os.path.join(Config.UPLOAD_FOLDER, stored_name)
    shutil.copyfile(src, target_path)

    # Optional presented face sample for scenario 1
    pres_face_path = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_presented_face.png')

    file_hash = compute_sha256(target_path)
    file_size = os.path.getsize(target_path)

    doc_record = Document(
        document_type=sc['type'],
        original_filename=sc['file'],
        stored_filename=stored_name,
        file_hash=file_hash,
        file_size=file_size,
        presented_face_filename='demo_presented_face.png' if scenario_id == 1 else None
    )
    db.session.add(doc_record)
    db.session.flush()

    candidate_info = {
        'full_name': sc['name'],
        'document_type': sc['type'],
        'document_number': sc['num'],
        'dob': sc['dob'],
        'expiry_date': sc['exp'],
        'nationality': sc['nat']
    }

    # Pipeline
    ocr_res = extract_text_and_fields(target_path, sc['type'], candidate_info, demo=True)
    mrz_res = parse_and_validate_mrz(ocr_res.get('raw_text', ''))
    validation_results = validate_document_data(candidate_info, ocr_res, mrz_res)
    face_res = process_face_screening(target_path, pres_face_path if scenario_id == 1 else None)
    forensic_results = execute_forensics_pipeline(target_path, sc['type'])
    duplicate_res = check_duplicate_records(candidate_info, file_hash, doc_record.id)
    watchlist_res = check_demo_watchlist(sc['num'])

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
        full_name=sc['name'],
        dob=sc['dob'],
        document_type=sc['type'],
        document_number=sc['num'],
        nationality=sc['nat'],
        expiry_date=sc['exp'],
        risk_score=risk_summary['risk_score'],
        risk_level=risk_summary['risk_level'],
        recommendation=risk_summary['recommendation'],
        status='Pending Review',
        is_duplicate=duplicate_res['is_duplicate'],
        is_watchlist_match=watchlist_res['is_match']
    )
    db.session.add(screening)
    db.session.flush()

    # Save Extracted Data
    for k, v in ocr_res.get('extracted_fields', {}).items():
        db.session.add(ExtractedData(document_id=doc_record.id, field_name=k, field_value=str(v), confidence=ocr_res['confidence'], source=ocr_res['ocr_mode']))
    if mrz_res.get('has_mrz'):
        mrz_source = 'DEMO_MRZ' if ocr_res['ocr_mode'] == 'SYNTHETIC_FALLBACK' else 'MRZ'
        for k, v in mrz_res.get('fields', {}).items():
            db.session.add(ExtractedData(document_id=doc_record.id, field_name=k, field_value=str(v), confidence=ocr_res['confidence'], source=mrz_source))

    for v in validation_results:
        db.session.add(ValidationResult(screening_id=screening.id, check_name=v['check_name'], category=v['category'], status=v['status'], message=v['message'], score_impact=v['score_impact']))
    for f in forensic_results:
        db.session.add(ForensicResult(screening_id=screening.id, check_name=f['check_name'], status=f['status'], message=f['message'], score_impact=f['score_impact'], details_json=f.get('details_json')))
    db.session.add(FaceResult(screening_id=screening.id, face_detected=face_res['face_detected'], face_count=face_res['face_count'], similarity_score=face_res['similarity_score'], status=face_res['status'], message=face_res['message']))

    db.session.commit()

    log_action('Demo Scenario Executed', screening_id=screening.id, details=f"Demo Scenario #{scenario_id} ({sc['name']}) executed.")
    flash(f"Demo Scenario #{scenario_id} ({sc['name']}) evaluated successfully (Risk: {screening.risk_level}).", 'success')
    return redirect(url_for('screening.screening_result', screening_id=screening.id))
