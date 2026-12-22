"""Bind one deletion preview to the signed-in session and current source references."""
from hashlib import sha256
import json

from flask import current_app, session
from itsdangerous import BadData, URLSafeTimedSerializer

from models.screening import Screening
from services.assignments import current, revision
from services.local_privacy import csrf_token

PREVIEW_SECONDS = 600


def _signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="case-removal-v1")


def preview(record):
    source = record.document
    references = Screening.query.filter_by(document_id=record.document_id).count()
    slot = current(record)
    owner = slot.owner.username if slot and slot.owner else None
    # Do not include original filenames, notes or applicant details in the posted token.
    state = [
        session["user_id"], csrf_token(), revision(record), record.status, record.document_id,
        references, source.file_hash if source else None,
        source.stored_filename if source else None, source.presented_face_filename if source else None,
    ]
    stamp = sha256(json.dumps(state, separators=(",", ":")).encode()).hexdigest()
    return {"stamp": stamp, "owner": owner, "others": max(0, references - 1)}


def issue(snapshot):
    return _signer().dumps(snapshot["stamp"])


def matches(token, snapshot):
    if not token or len(token) > 512 or not token.isascii():
        return False
    try:
        return _signer().loads(token, max_age=PREVIEW_SECONDS) == snapshot["stamp"]
    except BadData:
        return False
