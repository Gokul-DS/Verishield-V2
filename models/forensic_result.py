from database import db


class ForensicResult(db.Model):
    """Stores computer vision image forensic analysis results."""
    __tablename__ = 'forensic_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(db.Integer, db.ForeignKey('screenings.id', ondelete='CASCADE'), nullable=False, index=True)
    check_name = db.Column(db.String(150), nullable=False)  # Image Quality, ELA / Compression, Copy-Move, Photo Edge, Metadata, Stamp/Seal
    status = db.Column(db.String(20), nullable=False)  # PASS, WARNING, INFO, REVIEW
    message = db.Column(db.Text, nullable=False)
    score_impact = db.Column(db.Integer, default=0)
    details_json = db.Column(db.Text, nullable=True)  # Store numeric metrics, bounding boxes, or EXIF keys

    def to_dict(self):
        return {
            'id': self.id,
            'check_name': self.check_name,
            'status': self.status,
            'message': self.message,
            'score_impact': self.score_impact,
            'details_json': self.details_json
        }
