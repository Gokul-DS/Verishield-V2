from clock_utc import utc_now
from database import db
from datetime import datetime


class Screening(db.Model):
    """Screening Session Model holding composite risk evaluation and reviewer decisions."""
    __tablename__ = 'screenings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)

    # Candidate Profile Details for easy querying & display
    full_name = db.Column(db.String(150), nullable=False)
    dob = db.Column(db.String(50), nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    document_type = db.Column(db.String(50), nullable=False)
    document_number = db.Column(db.String(100), nullable=False, index=True)
    nationality = db.Column(db.String(100), nullable=True)
    expiry_date = db.Column(db.String(50), nullable=True)

    # Risk Scoring
    risk_score = db.Column(db.Integer, default=0, nullable=False)  # 0 - 100
    risk_level = db.Column(db.String(20), default='LOW', nullable=False)  # LOW, MEDIUM, HIGH
    recommendation = db.Column(db.Text, nullable=False)

    # Human Review Workflow
    # Status: 'Pending Review', 'Reviewed', 'Requires Manual Verification', 'Cleared After Review'
    status = db.Column(db.String(50), default='Pending Review', nullable=False)
    reviewer_notes = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.String(80), nullable=True)

    # Duplicate / Watchlist summary flags
    is_duplicate = db.Column(db.Boolean, default=False)
    is_watchlist_match = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)

    # Relationships
    validation_results = db.relationship('ValidationResult', backref='screening', lazy=True, cascade="all, delete-orphan")
    forensic_results = db.relationship('ForensicResult', backref='screening', lazy=True, cascade="all, delete-orphan")
    face_results = db.relationship('FaceResult', backref='screening', lazy=True, cascade="all, delete-orphan")
    audit_logs = db.relationship('AuditLog', backref='screening', lazy=True)

    @property
    def reported_score(self):
        return None if self.risk_level == 'UNRATED' else self.risk_score

    def to_dict(self):
        return {
            'id': self.id,
            'document_id': self.document_id,
            'full_name': self.full_name,
            'document_type': self.document_type,
            'document_number': self.document_number,
            'risk_score': self.reported_score,
            'risk_level': self.risk_level,
            'status': self.status,
            'recommendation': self.recommendation,
            'reviewer_notes': self.reviewer_notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
