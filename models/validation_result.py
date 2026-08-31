from database import db


class ValidationResult(db.Model):
    """Stores rule-based document validation checks (dates, formats, cross-field consistency)."""
    __tablename__ = 'validation_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(db.Integer, db.ForeignKey('screenings.id', ondelete='CASCADE'), nullable=False, index=True)
    check_name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), default='Validation')  # Date Rules, Required Fields, Format, Consistency
    status = db.Column(db.String(20), nullable=False)  # PASS, WARN, FAIL, INFO
    message = db.Column(db.Text, nullable=False)
    score_impact = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {
            'id': self.id,
            'check_name': self.check_name,
            'category': self.category,
            'status': self.status,
            'message': self.message,
            'score_impact': self.score_impact
        }
