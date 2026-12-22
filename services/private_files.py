from database import db
from flask import send_file, abort
from io import BytesIO
import vault


class Asset(db.Model):
    __tablename__ = 'local_assets'
    name = db.Column(db.String(300), primary_key=True)
    data = db.Column(db.LargeBinary, nullable=False)


def collect(scan):
    if vault.active is None:
        return
    from config import Config
    from pathlib import Path
    overlay = Path(Config.PROCESSED_FOLDER) / f'ela_vis_{scan.path.stem}.png'
    paths = [p for p in (scan.path, scan.face_path, overlay) if p and p.exists()]
    from sqlalchemy import func
    from services.ocr_service import OcrError
    used = db.session.query(func.sum(func.length(Asset.data))).scalar() or 0
    if used + sum(p.stat().st_size for p in paths) > 64*1024*1024:
        raise OcrError('Profile image limit reached (64 MiB). Remove old samples or create a new profile.', 413)
    for path in (scan.path, scan.face_path, overlay):
        if path and (path != overlay or path.exists()):
            db.session.add(Asset(name=path.name, data=path.read_bytes()))
            path.unlink()


def serve(name):
    asset = db.session.get(Asset, name)
    if not asset:
        abort(404)
    return send_file(BytesIO(asset.data),download_name=name)
