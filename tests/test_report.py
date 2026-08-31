from services.report_service import generate_pdf_report
from models.screening import Screening
from models.document import Document
from models.validation_result import ValidationResult
from models.forensic_result import ForensicResult
from database import db


def test_pdf_report_generation(app):
    with app.app_context():
        doc = Document(document_type='Passport', original_filename='test.png', stored_filename='test.png', file_hash='testhash123')
        db.session.add(doc)
        db.session.flush()

        s = Screening(
            document_id=doc.id,
            full_name='ALEX MORGAN',
            document_type='Passport',
            document_number='L89201145',
            risk_score=15,
            risk_level='LOW',
            recommendation='Standard profile',
            status='Pending Review'
        )
        db.session.add(s)
        db.session.flush()

        vr = ValidationResult(screening_id=s.id, check_name='Format Check', status='PASS', message='Valid format', score_impact=0)
        fr = ForensicResult(screening_id=s.id, check_name='Image Quality', status='PASS', message='High quality', score_impact=0)
        db.session.add(vr)
        db.session.add(fr)
        db.session.commit()

        path, pdf_bytes = generate_pdf_report(s, doc)
        assert len(pdf_bytes) > 500
        assert pdf_bytes.startswith(b'%PDF-')
