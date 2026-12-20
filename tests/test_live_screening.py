"""Regression tests for the boundary between reviewer input and machine evidence."""
from io import BytesIO
import secrets

from PIL import Image
import pytest

from app import create_app
from config import Config
from models.screening import Screening
from models.watchlist_record import WatchlistRecord
from services.face_service import detect_faces
from services.mrz_service import parse_and_validate_mrz
from services.ocr_service import parse_document_fields
from services.validation_service import validate_document_data


@pytest.fixture
def live(tmp_path, monkeypatch):
    for key in ('UPLOAD_FOLDER', 'PROCESSED_FOLDER', 'REPORTS_FOLDER'):
        monkeypatch.setattr(Config, key, str(tmp_path))

    class Live(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
        DEMO_MODE = False
        DEFAULT_ADMIN_PASSWORD = secrets.token_urlsafe(18)
        OCR_ENGINE = 'PP-OCRv6 (ONNX CPU)'

    app = create_app(Live)
    client = app.test_client()
    with app.app_context():
        assert not WatchlistRecord.query.count()
        assert client.get('/api/history').status_code == 401
        assert b'admin123' not in client.get('/login').data
        client.post('/login', data={'username': Live.DEFAULT_ADMIN_USER,
                                   'password': Live.DEFAULT_ADMIN_PASSWORD})
        yield client


def test_live_pages_and_no_scenario_shortcut(live):
    for url in ['/dashboard', '/screening', '/settings', '/about', '/limitations']:
        result = live.get(url)
        assert result.status_code == 200
        assert b'/demo/run/' not in result.data
    assert live.get('/demo/run/1').status_code == 404
    assert live.get('/api/watchlist').status_code == 404
    result = live.post('/screening', data={'demo_scenario': 'demo_scenario_1_normal.png'})
    assert b'Choose a document file' in result.data
    assert not Screening.query.count()


def test_no_fixed_portrait_and_no_text_fallback(live, tmp_path):
    blank = tmp_path / 'blank.png'
    Image.new('RGB', (640, 400), 'white').save(blank)
    assert detect_faces(blank) == (0, [], None)
    response = live.post('/api/screen', data={'document_file': (BytesIO(blank.read_bytes()), 'blank.png'),
                                               'document_number': 'must not become evidence'})
    assert response.status_code == 422
    assert 'No readable text' in response.json['message']
    assert not Screening.query.count()
    assert list(tmp_path.iterdir()) == [blank]


def test_unlabelled_text_and_unrelated_dates():
    assert parse_document_fields('identity verification\nPrinted 01/05/2025', 'Visa') == {}
    fields = parse_document_fields('Full Name: Jane Lee\nExpiry: 2020-01-01', 'Passport')
    assert fields == {'full_name': 'Jane Lee', 'expiry_date': '2020-01-01'}


def test_claim_cannot_override_expired_scan():
    result = validate_document_data(
        {'document_type': 'Passport', 'expiry_date': '2099-01-01'},
        {'extracted_fields': {'expiry_date': '2020-01-01'}}, {})
    assert any(r['check_name'] == 'Expiry date comparison' and r['status'] == 'WARN' for r in result)
    assert any(r['check_name'] == 'Document Expiry Status' and r['status'] == 'WARN' for r in result)


def test_mrz_composite_and_missing_data():
    # ICAO Doc 9303 worked example. No personal document is distributed.
    data = 'P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C36UTO7408122F1204159ZE184226B<<<<<10'
    assert parse_and_validate_mrz(data)['checksum_valid']
    assert not parse_and_validate_mrz(data[:-1] + '1')['checksum_valid']
    assert parse_and_validate_mrz(data[:-1])['checksum_valid'] is None
    assert not parse_and_validate_mrz('First line of ordinary text\nSecond line of ordinary text')['has_mrz']


def test_missing_scan_evidence_overrides_complete_form():
    from services.risk_service import calculate_screening_risk

    claims = {'document_type': 'Passport', 'document_number': 'A1234567',
              'full_name': 'Review input', 'dob': '1990-01-02', 'expiry_date': '2040-01-02'}
    ocr = {'ocr_mode': 'PP-OCRv6', 'confidence': 99, 'lowest_confidence': 99,
           'line_count': 1, 'extracted_fields': {}}
    checks = validate_document_data(claims, ocr, {})
    assessment = calculate_screening_risk(checks, [], None, None, None)
    assert assessment['risk_level'] == 'UNRATED'
    assert assessment['review_status'] == 'Requires Manual Verification'
