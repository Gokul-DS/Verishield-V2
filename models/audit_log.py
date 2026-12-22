from clock_utc import utc_now
from database import db
from datetime import datetime


class AuditLog(db.Model):
    """Tracks user and system actions for compliance, explainability, and audit trail."""
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    username = db.Column(db.String(80), default='System')
    action = db.Column(db.String(100), nullable=False, index=True)  # Login, Logout, Upload, Screening, Review, Report, Delete, Settings
    screening_id = db.Column(db.Integer, db.ForeignKey('screenings.id', ondelete='SET NULL'), nullable=True, index=True)
    ip_address = db.Column(db.String(50), nullable=True)
    details = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': self.username,
            'action': self.action,
            'screening_id': self.screening_id,
            'ip_address': self.ip_address,
            'details': self.details,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S') if self.timestamp else None
        }
