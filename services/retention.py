"""Commit cleanup tasks with record deletion. Retry locked files on restart."""
from pathlib import Path
from threading import Lock
from config import Config
from database import db

lock = Lock()


class PendingRemoval(db.Model):
    __tablename__ = 'pending_removals'
    id = db.Column(db.Integer, primary_key=True)
    folder = db.Column(db.String(32), nullable=False)
    filename = db.Column(db.String(300), nullable=False)


def schedule(folder, name):
    if name:
        import vault
        if vault.active:
            from services.private_files import Asset
            asset = db.session.get(Asset, name)
            if asset is not None:
                db.session.delete(asset)
        db.session.add(PendingRemoval(folder=folder, filename=name))


def drain():
    with lock:
        pending = 0
        for task in PendingRemoval.query.all():
            if (task.folder not in ('UPLOAD_FOLDER', 'PROCESSED_FOLDER', 'REPORTS_FOLDER')
                    or Path(task.filename).name != task.filename or task.filename in ('.', '..')
                    or any(c in task.filename for c in ('/', chr(92), ':'))):
                pending += 1
                continue
            try:
                (Path(getattr(Config, task.folder)) / task.filename).unlink(missing_ok=True)
            except OSError:
                pending += 1
            else:
                db.session.delete(task)
        db.session.commit()
        return pending
