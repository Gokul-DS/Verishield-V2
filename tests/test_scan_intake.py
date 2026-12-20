from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter

from config import Config
from models.document import Document
from models.screening import Screening
from services import ocr_service
from services.mrz_service import parse_and_validate_mrz


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, 'UPLOAD_FOLDER', str(tmp_path))
    monkeypatch.setattr(Config, 'PROCESSED_FOLDER', str(tmp_path))


def scan(fmt='PNG'):
    data = BytesIO()
    Image.new('RGB', (540, 320), 'white').save(data, format=fmt)
    data.seek(0)
    return data, 'sample.' + fmt.lower()


def set_ocr(monkeypatch, text):
    monkeypatch.setattr(ocr_service, 'TESSERACT_AVAILABLE', True)
    monkeypatch.setattr(ocr_service.pytesseract, 'image_to_data',
                        lambda *args, **kwargs: {'conf': ['-1', '20.5', '30.5', '']})
    monkeypatch.setattr(ocr_service.pytesseract, 'image_to_string', lambda *args, **kwargs: text)


def assert_rejected(tmp_path):
    assert Screening.query.count() == 0
    assert Document.query.count() == 0
    assert not list(tmp_path.iterdir())


def test_missing_document_preserves_input(auth_client, tmp_path):
    response = auth_client.post('/screening', data={'full_name': 'Alex Sample'})
    assert b'Choose a document file' in response.data
    assert b'value="Alex Sample"' in response.data
    assert_rejected(tmp_path)


@pytest.mark.parametrize('route', ['/screening', '/api/screen'])
def test_offline_upload_never_generates_identity(auth_client, tmp_path, monkeypatch, route):
    monkeypatch.setattr(ocr_service, 'TESSERACT_AVAILABLE', False)
    response = auth_client.post(route, data={
        'document_file': scan(), 'presented_face_file': scan(), 'full_name': 'Alex Sample'
    })
    if route == '/api/screen':
        assert response.status_code == 503
        assert response.json['status'] == 'error'
    assert b'OCR is unavailable' in response.data
    assert_rejected(tmp_path)


def test_empty_text_and_timeout(client, tmp_path, monkeypatch):
    set_ocr(monkeypatch, '  ')
    response = client.post('/api/screen', data={'document_file': scan()})
    assert response.status_code == 422
    assert_rejected(tmp_path)

    def timeout(*args, **kwargs):
        raise RuntimeError('timeout')

    monkeypatch.setattr(ocr_service.pytesseract, 'image_to_string', timeout)
    response = client.post('/api/screen', data={'document_file': scan()})
    assert response.status_code == 503
    assert_rejected(tmp_path)


def test_invalid_image_and_pdf_without_scan(client, tmp_path):
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(pdf)
    pdf.seek(0)
    for upload in [(BytesIO(b'invalid'), 'sample.png'), (pdf, 'blank.pdf')]:
        response = client.post('/api/screen', data={'document_file': upload})
        assert response.status_code == 422
        assert_rejected(tmp_path)


def test_low_confidence_and_repeat_upload(auth_client, monkeypatch):
    monkeypatch.setattr(Config, 'OCR_CONFIDENCE_THRESHOLD', 40)
    set_ocr(monkeypatch, 'PASSPORT NO: L89201145')
    response = auth_client.post('/screening', data={'document_file': scan()}, follow_redirects=True)
    assert b'Mean OCR confidence was 25.5%' in response.data
    assert b'Form vs OCR Document Number Match' not in response.data
    record = Screening.query.one()
    assert record.document_number == 'L89201145'
    warning = next(v for v in record.validation_results if v.check_name == 'OCR quality')
    assert warning.score_impact == 0

    response = auth_client.post('/api/screen', data={'document_file': scan()})
    data = response.json['data']
    assert data['ocr_confidence'] == 25.5
    assert data['ocr_warnings'] == [warning.message]
    assert data['is_duplicate'] is True
    assert len({d.stored_filename for d in Document.query.all()}) == 2


def test_scanned_pdf(auth_client, monkeypatch):
    set_ocr(monkeypatch, 'PASSPORT NO: L89201145')
    response = auth_client.post('/api/screen', data={'document_file': scan('PDF')})
    assert response.status_code == 200
    assert Document.query.one().stored_filename.endswith('.png')


@pytest.mark.parametrize('scenario', range(1, 6))
def test_offline_demo_label(auth_client, monkeypatch, scenario):
    monkeypatch.setattr(ocr_service, 'TESSERACT_AVAILABLE', False)
    response = auth_client.get(f'/demo/run/{scenario}', follow_redirects=True)
    assert b'Simulated demo' in response.data
    assert b'Demo data' in response.data
    assert b'88.5%' not in response.data


def test_unreadable_mrz_birth_date():
    mrz = 'P<UTO<<MORGAN<<ALEX<<<<<<<<<<<<<<<<<<<<<<<<<\nL892011454UTOXX05141M3205138<<<<<<<<<<<<<<02'
    result = parse_and_validate_mrz(mrz)
    assert result['has_mrz']
    assert not result['checksum_valid']
    assert 'mrz_dob' not in result['fields']
