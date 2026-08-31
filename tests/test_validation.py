from services.validation_service import validate_document_data, parse_flexible_date
from datetime import datetime


def test_date_parsing():
    dt1 = parse_flexible_date('2024-05-14')
    assert dt1.year == 2024
    dt2 = parse_flexible_date('14/05/2024')
    assert dt2.day == 14


def test_validation_future_dob():
    candidate = {
        'full_name': 'JOHN DOE',
        'document_type': 'Passport',
        'document_number': 'P12345678',
        'dob': '2099-01-01',  # Future
        'expiry_date': '2030-01-01'
    }
    checks = validate_document_data(candidate, {'extracted_fields': {}}, {'has_mrz': False})
    dob_check = next((c for c in checks if 'Date of Birth' in c['check_name']), None)
    assert dob_check is not None
    assert dob_check['status'] == 'FAIL'


def test_validation_expired_document():
    candidate = {
        'full_name': 'JOHN DOE',
        'document_type': 'Passport',
        'document_number': 'P12345678',
        'dob': '1990-01-01',
        'expiry_date': '2020-01-01'  # Expired
    }
    checks = validate_document_data(candidate, {'extracted_fields': {}}, {'has_mrz': False})
    exp_check = next((c for c in checks if 'Expiry Status' in c['check_name']), None)
    assert exp_check is not None
    assert exp_check['status'] == 'WARN'
