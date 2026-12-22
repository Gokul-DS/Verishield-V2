from clock_utc import utc_now
from database import db
from datetime import datetime


class Document(db.Model):
    """Document Model storing metadata, file hash, and storage paths."""
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    document_type = db.Column(db.String(50), nullable=False)  # Passport, Visa, National ID, Driving License, Permit
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_hash = db.Column(db.String(64), nullable=False, index=True)  # SHA-256
    mime_type = db.Column(db.String(100), default='image/png')
    file_size = db.Column(db.Integer, default=0)
    uploaded_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # Presented face photo (optional)
    presented_face_filename = db.Column(db.String(255), nullable=True)

    # Relationships
    screenings = db.relationship('Screening', backref='document', lazy=True, cascade="all, delete-orphan")
    extracted_data = db.relationship('ExtractedData', backref='document', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id,
            'document_type': self.document_type,
            'original_filename': self.original_filename,
            'stored_filename': self.stored_filename,
            'file_hash': self.file_hash,
            'file_size': self.file_size,
            'uploaded_at': self.uploaded_at.isoformat() if self.uploaded_at else None
        }
