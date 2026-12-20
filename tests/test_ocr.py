import os
from config import Config
from services.ocr_service import extract_text_and_fields, parse_document_fields


def test_ocr_field_parsing():
    sample_text = """
    REPUBLIC OF UTOPIA
    PASSPORT
    SURNAME / GIVEN NAMES: ALEX MORGAN
    NATIONALITY: UTOPIAN
    PASSPORT NO: L89201145
    DATE OF BIRTH: 1992-05-14
    SEX: M
    DATE OF EXPIRY: 2032-05-13
    """
    fields = parse_document_fields(sample_text, 'Passport', {})
    assert 'document_number' in fields
    assert fields['document_number'] == 'L89201145'
    assert 'dob' in fields
    assert '1992-05-14' in fields['dob']


def test_extract_text_and_fields_fallback(monkeypatch):
    monkeypatch.setattr('services.ocr_service.TESSERACT_AVAILABLE', False)
    sample_file = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    res = extract_text_and_fields(sample_file, 'Passport', {'full_name': 'ALEX MORGAN', 'document_number': 'L89201145'}, demo=True)
    assert res['confidence'] == 0
    assert res['ocr_mode'] == 'SYNTHETIC_FALLBACK'
    assert 'raw_text' in res
    assert 'extracted_fields' in res
