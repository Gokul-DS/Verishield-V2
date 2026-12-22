import pytest
from services.ocr_service import parse_document_fields
from services.validation_service import validate_document_data
from services.risk_service import calculate_screening_risk


@pytest.mark.parametrize('label',['Passport No.', 'Document Number', 'ID #', 'Passport number'])
def test_number_label(label):
    text = f'Reference A7654321\n{label}: B1234567'
    assert parse_document_fields(text,'Passport')['document_number']=='B1234567'


def test_name_and_date_same_line():
    fields = parse_document_fields('Full Name: Jane Lee Date of Birth: 1995-06-14','Passport')
    assert fields == {'full_name':'Jane Lee','dob':'1995-06-14'}


@pytest.mark.parametrize('adjusted',[True,False])
def test_uncertainty_requires_review(adjusted):
    text = 'Document Number: D1234567'
    if not adjusted:
        text += '\nDocument Number: X7654321'
    fields = parse_document_fields(text, 'Permit')
    if not adjusted:
        assert 'document_number' not in fields
    ocr = dict(ocr_mode='PP-OCRv6',raw_text=text,confidence=99,lowest_confidence=98,
               contrast_adjusted=adjusted,line_count=2,extracted_fields=fields)
    checks=validate_document_data({'document_type':'Permit'},ocr,{})
    assert any(('Low contrast' if adjusted else 'Conflicting printed') in c['message'] for c in checks)
    result=calculate_screening_risk(checks,[],None,None,None)
    assert result['risk_level']=='UNRATED'
    assert result['review_status']=='Requires Manual Verification'
