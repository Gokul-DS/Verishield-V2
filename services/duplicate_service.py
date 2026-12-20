import hashlib
import re
from sqlalchemy import func
from models.document import Document
from models.screening import Screening


def compute_sha256(file_path):
    """Calculates SHA-256 hash of a file for exact duplicate image screening."""
    h = hashlib.sha256()
    with open(file_path, 'rb') as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def check_duplicate_records(candidate_info, file_hash, current_doc_id=None):
    """
    Checks for potential duplicate screenings across:
    1. Exact SHA-256 File Hash match (Duplicate document upload)
    2. Exact Document Number match
    3. Name + DOB combination match
    Returns: {
        'is_duplicate': bool,
        'duplicate_type': str | None,
        'details': str,
        'matched_screening_ids': list
    }
    """
    doc_number = (candidate_info.get('document_number') or '').strip().upper()
    full_name = (candidate_info.get('full_name') or '').strip().upper()
    dob = candidate_info.get('dob')

    matched_ids = []

    # 1. SHA-256 File Hash Check
    if file_hash:
        query = Document.query.filter_by(file_hash=file_hash)
        if current_doc_id:
            query = query.filter(Document.id != current_doc_id)
        hash_matches = query.all()
        if hash_matches:
            for d in hash_matches:
                for s in d.screenings:
                    matched_ids.append(s.id)
            return {
                'is_duplicate': True,
                'duplicate_type': 'EXACT_FILE_HASH',
                'details': f"Potential duplicate document upload detected (identical file hash matches {len(hash_matches)} previous record(s)).",
                'matched_screening_ids': matched_ids
            }

    # 2. Document Number Check
    if doc_number:
        query = Screening.query.filter(func.upper(Screening.document_number) == doc_number)
        num_matches = query.all()
        if num_matches:
            matched_ids = [s.id for s in num_matches]
            return {
                'is_duplicate': True,
                'duplicate_type': 'DOCUMENT_NUMBER',
                'details': f"Potential duplicate record: Document number '{doc_number}' has already been screened in {len(num_matches)} past record(s).",
                'matched_screening_ids': matched_ids
            }

    # 3. Name + DOB Check
    if full_name and dob:
        name_clean = re.sub(r'[^A-Z0-9]', '', full_name)
        candidates = Screening.query.filter_by(dob=dob).all()
        identity_matches = []
        for c in candidates:
            c_name_clean = re.sub(r'[^A-Z0-9]', '', (c.full_name or '').upper())
            if name_clean and name_clean == c_name_clean:
                identity_matches.append(c.id)

        if identity_matches:
            return {
                'is_duplicate': True,
                'duplicate_type': 'IDENTITY_TUPLE',
                'details': f"Potential duplicate identity indicator: Matching Full Name & DOB found in {len(identity_matches)} past record(s).",
                'matched_screening_ids': identity_matches
            }

    return {
        'is_duplicate': False,
        'duplicate_type': None,
        'details': "No potential duplicate records detected in system screening database.",
        'matched_screening_ids': []
    }
