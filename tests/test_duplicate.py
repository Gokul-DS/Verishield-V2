from services.duplicate_service import check_duplicate_records
from models.screening import Screening
from models.document import Document
from database import db


def test_duplicate_document_number(app):
    with app.app_context():
        # Insert a screening record
        doc = Document(document_type='Passport', original_filename='test.png', stored_filename='test.png', file_hash='dummyhash123')
        db.session.add(doc)
        db.session.flush()
        s = Screening(document_id=doc.id, full_name='ALEX MORGAN', document_type='Passport', document_number='DUP12345', recommendation='Test')
        db.session.add(s)
        db.session.commit()

        # Check duplicate
        res = check_duplicate_records({'document_number': 'DUP12345'}, 'newhash')
        assert res['is_duplicate'] is True
        assert res['duplicate_type'] == 'DOCUMENT_NUMBER'
