from services.ocr_service import extract_text_and_fields, is_ocr_available
from services.mrz_service import parse_and_validate_mrz
from services.validation_service import validate_document_data
from services.forensics_service import execute_forensics_pipeline
from services.face_service import process_face_screening
from services.duplicate_service import check_duplicate_records, compute_sha256
from services.watchlist_service import check_demo_watchlist
from services.risk_service import calculate_screening_risk
from services.report_service import generate_pdf_report
from services.audit_service import log_action
from services.demo_generator import generate_all_demo_scenarios

__all__ = [
    'extract_text_and_fields',
    'is_ocr_available',
    'parse_and_validate_mrz',
    'validate_document_data',
    'execute_forensics_pipeline',
    'process_face_screening',
    'check_duplicate_records',
    'compute_sha256',
    'check_demo_watchlist',
    'calculate_screening_risk',
    'generate_pdf_report',
    'log_action',
    'generate_all_demo_scenarios'
]
