from clock_utc import utc_now
from database import db
from datetime import datetime


class WatchlistRecord(db.Model):
    """Configurable local database watchlist records for demonstration purposes."""
    __tablename__ = 'watchlist_records'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    document_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    entity_name = db.Column(db.String(150), nullable=False)
    nationality = db.Column(db.String(100), nullable=True)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='ACTIVE', nullable=False)  # ACTIVE, INACTIVE
    risk_category = db.Column(db.String(50), default='HIGH', nullable=False)  # CRITICAL, HIGH, MEDIUM
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'document_number': self.document_number,
            'entity_name': self.entity_name,
            'nationality': self.nationality,
            'reason': self.reason,
            'status': self.status,
            'risk_category': self.risk_category,
            'created_at': self.created_at.strftime('%Y-%m-%d') if self.created_at else None
        }
