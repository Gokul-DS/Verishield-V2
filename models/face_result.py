from database import db


class FaceResult(db.Model):
    """Stores Face Detection and Similarity Comparison results."""
    __tablename__ = 'face_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(db.Integer, db.ForeignKey('screenings.id', ondelete='CASCADE'), nullable=False, index=True)
    face_detected = db.Column(db.Boolean, default=False)
    face_count = db.Column(db.Integer, default=0)
    document_face_coords = db.Column(db.String(100), nullable=True)  # x,y,w,h bounding box
    similarity_score = db.Column(db.Float, nullable=True)  # 0.0 - 100.0%
    status = db.Column(db.String(50), default='UNABLE TO COMPARE')  # STRONG SIMILARITY, MODERATE SIMILARITY, LOW SIMILARITY, UNABLE TO COMPARE
    message = db.Column(db.Text, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'face_detected': self.face_detected,
            'face_count': self.face_count,
            'similarity_score': round(self.similarity_score, 1) if self.similarity_score is not None else None,
            'status': self.status,
            'message': self.message
        }
