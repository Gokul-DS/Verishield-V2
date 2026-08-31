import os
import io
from config import Config
from services.duplicate_service import compute_sha256


def test_sha256_computation():
    sample_file = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    if os.path.exists(sample_file):
        hash_val = compute_sha256(sample_file)
        assert len(hash_val) == 64
        assert isinstance(hash_val, str)


def test_upload_allowed_extensions(auth_client):
    data = {
        'document_type': 'Passport',
        'full_name': 'Test User',
        'document_number': 'T99887766',
        'document_file': (io.BytesIO(b"fake image bytes content"), 'test_doc.png')
    }
    res = auth_client.post('/screening', data=data, content_type='multipart/form-data', follow_redirects=True)
    assert res.status_code == 200
    assert b"Screening" in res.data or b"Preliminary Risk Score" in res.data
