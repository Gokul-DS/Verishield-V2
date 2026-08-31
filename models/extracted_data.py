from database import db


class ExtractedData(db.Model):
    """Extracted OCR & MRZ Fields for a Document."""
    __tablename__ = 'extracted_data'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='CASCADE'), nullable=False, index=True)
    field_name = db.Column(db.String(100), nullable=False)  # full_name, document_number, dob, expiry_date, nationality, gender, etc.
    field_value = db.Column(db.Text, nullable=True)
    confidence = db.Column(db.Float, default=0.0)  # 0.0 - 100.0
    source = db.Column(db.String(20), default='OCR')  # OCR, MRZ, HEURISTIC

    def to_dict(self):
        return {
            'id': self.id,
            'field_name': self.field_name,
            'field_value': self.field_value,
            'confidence': round(self.confidence, 1),
            'source': self.source
        }
