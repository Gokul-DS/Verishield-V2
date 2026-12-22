import os
import subprocess
import sys
from pathlib import Path
import secrets
import pytest
from vault import profile, InvalidToken
from services.validation_service import validate_document_data

ROOT = Path(__file__).resolve().parents[1]


def test_profile_integrity(tmp_path):
    pw = secrets.token_urlsafe(24)
    with profile(tmp_path,'sam',pw,True) as v:
        v.save(b'synthetic payload')
        with pytest.raises(OSError):
            with profile(tmp_path,'sam',pw,False):
                pass
    with pytest.raises(InvalidToken):
        with profile(tmp_path,'sam',pw+'x',False):
            pass
    path = tmp_path/'sam.vault'
    raw = bytearray(path.read_bytes())
    assert b'synthetic payload' not in raw
    raw[-12] ^= 1
    path.write_bytes(raw)
    with pytest.raises(InvalidToken):
        with profile(tmp_path,'sam',pw,False):
            pass


def test_profile_lifecycle(tmp_path):
    env=dict(os.environ,TEST_ROOT=str(tmp_path), TEST_KEY=secrets.token_urlsafe(24),
             LIVE_ADMIN_PASSWORD=secrets.token_urlsafe(20),DEMO_MODE='false',
             LIVE_DATABASE_URL='sqlite:///:memory:')
    for name,action in [('sam','create'),('lee','empty'),('sam','restore'),('sam','deleted')]:
        subprocess.run([sys.executable,'-c',CHECK,name,action],cwd=ROOT,env=env,check=True)
        assert not list(tmp_path.rglob('*.png'))
        assert not list(tmp_path.rglob('*.db'))
        assert b'Jane Lee' not in (tmp_path/'sam.vault').read_bytes()


CHECK = """
import os,sys,vault
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
name,action=sys.argv[1:]
root=Path(os.environ['TEST_ROOT'])
with vault.profile(root,name,os.environ['TEST_KEY'],action in ('create','empty')), TemporaryDirectory(dir=root) as d:
    os.environ.update(DEFAULT_ADMIN_USER=name,VERISHIELD_DATA_DIR=d)
    from app import app
    from models.screening import Screening
    from services.private_files import Asset
    c=app.test_client()
    def post(url,data):
        with c.session_transaction() as s: token=s['_csrf']
        return c.post(url,data=data,headers={'X-CSRF-Token':token})
    c.get('/login')
    assert post('/login',dict(username=name,password=os.environ['LIVE_ADMIN_PASSWORD'])).status_code==302
    assert c.get('/dashboard').status_code==200
    sample=Path('samples/expired.png').read_bytes()
    if action=='create':
        r=post('/api/screen',dict(document_file=(BytesIO(sample),'sample.png'),document_type='Passport'))
        assert r.status_code==200,r.data[:250]
        assert not list(Path(d).rglob('*.png'))
    with app.app_context():
        if action in ('empty','deleted'):
            assert not Screening.query.count() and not Asset.query.count()
        else:
            record=Screening.query.one()
            filename=record.document.stored_filename
            assert record.expiry_date=='2020-01-01'
    if action=='restore':
        assert c.get('/uploads/'+filename).data==sample
        assert c.get('/report/1/download').data.startswith(b'%PDF')
        sys.path.insert(0, str(Path("tests").resolve()))
        from removal_helpers import preview_data
        assert post('/history/delete/1',preview_data(c,1)).status_code==302
        assert c.get('/uploads/'+filename).status_code==404
"""


@pytest.mark.parametrize('dob,exp,number,expected',[
    ('2000-01-02','2000-01-01','T1234567',{'Date order'}),
    ('2000-01-02','2000-01-02','T1234567',{'Date order'}),
    ('2000-01-02','2031-01-01','Z7654321',{'Printed and machine-readable numbers'}),
    ('2000-01-02','2031-01-01','T1234567',set())])
def test_cross_checks(dob,exp,number,expected):
    fields=dict(dob=dob,expiry_date=exp,document_number=number)
    data=dict(ocr_mode='PP-OCRv6',extracted_fields=fields,confidence=99,lowest_confidence=99,line_count=3)
    mrz=dict(has_mrz=True,checksum_valid=True,fields={'mrz_doc_number':'T1234567'})
    checks=validate_document_data(dict(document_type='Passport'),data,mrz)
    assert {c['check_name'] for c in checks} & {'Date order','Printed and machine-readable numbers'} == expected


def test_interrupted_save_preserves_previous_file(tmp_path, monkeypatch):
    password = secrets.token_urlsafe(22)
    with profile(tmp_path,'pilot',password,True) as v:
        v.save(b'previous')
        def fail(*args):
            raise OSError('synthetic disk error')
        monkeypatch.setattr(os,'replace',fail)
        with pytest.raises(OSError):
            v.save(b'new')
    with profile(tmp_path,'pilot',password,False) as restored:
        assert restored.initial==b'previous'


@pytest.mark.parametrize('name',['','a','../pilot','a/b','a:b','a.b','con','lpt1','nul'])
def test_invalid_workspace_name(tmp_path,name):
    with pytest.raises(ValueError):
        with profile(tmp_path,name,secrets.token_urlsafe(16),True):
            pass
