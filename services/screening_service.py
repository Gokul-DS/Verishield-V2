"""One screening pipeline for the HTML form and multipart API."""

import json

from flask import session

from database import db
from models.document import Document
from models.extracted_data import ExtractedData
from models.face_result import FaceResult
from models.forensic_result import ForensicResult
from models.screening import Screening
from models.validation_result import ValidationResult
from services.audit_service import log_action
from services.duplicate_service import check_duplicate_records, compute_sha256
from services.face_service import process_face_screening
from services.forensics_service import execute_forensics_pipeline
from services.mrz_service import parse_and_validate_mrz
from services.risk_service import calculate_screening_risk
from services.upload_service import prepare_upload
from services.validation_service import validate_document_data
from services.watchlist_service import check_demo_watchlist

MRZ_KEYS = {
    "full_name": "mrz_name",
    "document_number": "mrz_doc_number",
    "dob": "mrz_dob",
    "expiry_date": "mrz_expiry",
    "nationality": "mrz_nationality",
    "gender": "mrz_gender",
}


def screen_upload(document, form, photo=None):
    claims = {key: form.get(key, "").strip() for key in MRZ_KEYS}
    claims["document_type"] = form.get("document_type", "").strip() or "Passport"
    scan = prepare_upload(document, claims, photo)
    try:
        record, checks = _analyze(scan, claims, document.filename)
        from services.private_files import collect

        collect(scan)
        db.session.commit()
    except Exception:
        db.session.rollback()
        from services.retention import drain, schedule

        schedule("UPLOAD_FOLDER", scan.path.name)
        schedule("PROCESSED_FOLDER", f"ela_vis_{scan.path.stem}.png")
        if scan.face_path:
            schedule("UPLOAD_FOLDER", scan.face_path.name)
        db.session.commit()
        drain()
        raise
    log_action(
        "Screening Completed",
        screening_id=record.id,
        details=f"Screening #{record.id} completed using {scan.ocr['ocr_mode']}.",
    )
    return record, scan.ocr, checks


def _analyze(scan, claims, filename):
    path = str(scan.path)
    ocr = scan.ocr
    fields = ocr["extracted_fields"]
    mrz = parse_and_validate_mrz(ocr["raw_text"])
    # Compare independent sources before filling any display fields.
    checks = validate_document_data(claims, ocr, mrz)
    profile = {
        key: claims[key] or fields.get(key) or mrz["fields"].get(mrz_key) or None
        for key, mrz_key in MRZ_KEYS.items()
    }
    if ocr["ocr_mode"] == "PP-OCRv6":
        # Reviewer claims are comparison inputs, never extracted evidence.
        for key, mrz_key in MRZ_KEYS.items():
            coded = mrz["fields"].get(mrz_key) if mrz.get("checksum_valid") else None
            profile[key] = fields.get(key) or coded or None
        from services.date_fields import read_dates
        from services.validation_service import parse_flexible_date

        uncertain = read_dates(ocr["raw_text"])[1]
        for key in ("dob", "expiry_date"):
            printed = fields.get(key)
            coded = (
                mrz["fields"].get(MRZ_KEYS[key]) if mrz.get("checksum_valid") else None
            )
            conflict = (
                printed
                and coded
                and parse_flexible_date(printed) != parse_flexible_date(coded)
            )
            profile[key] = None if conflict or key in uncertain else (printed or coded)
    face = process_face_screening(path, str(scan.face_path) if scan.face_path else None)
    coords = face.get("document_face_coords")
    boxes = list(map(int, coords.split(","))) if coords else None
    findings = execute_forensics_pipeline(path, claims["document_type"], boxes)
    digest = compute_sha256(path)
    duplicate = check_duplicate_records(profile, digest)
    watchlist = check_demo_watchlist(profile["document_number"])
    risk = calculate_screening_risk(checks, findings, face, duplicate, watchlist)

    document = Document(
        document_type=claims["document_type"],
        original_filename=filename,
        stored_filename=scan.path.name,
        file_hash=digest,
        file_size=scan.path.stat().st_size,
        mime_type="image/png" if scan.path.suffix == ".png" else "image/jpeg",
        presented_face_filename=scan.face_path.name if scan.face_path else None,
    )
    db.session.add(document)
    db.session.flush()
    for source, values in [(ocr["ocr_mode"], fields), ("MRZ", mrz["fields"])]:
        for key, value in values.items():
            db.session.add(
                ExtractedData(
                    document_id=document.id,
                    field_name=key,
                    field_value=str(value),
                    source=source,
                    confidence=ocr["confidence"],
                )
            )
    if ocr.get("regions"):
        db.session.add(
            ExtractedData(
                document_id=document.id,
                field_name="regions",
                source="OCR_REGIONS",
                field_value=json.dumps(ocr["regions"]),
                confidence=ocr["confidence"],
            )
        )

    profile["full_name"] = profile["full_name"] or "Unspecified Candidate"
    profile["document_number"] = profile["document_number"] or "UNRECOGNIZED"
    record = Screening(
        document_id=document.id,
        user_id=session.get("user_id"),
        **profile,
        document_type=claims["document_type"],
        risk_score=risk["risk_score"],
        risk_level=risk["risk_level"],
        recommendation=risk["recommendation"],
        status=risk["review_status"],
        is_duplicate=duplicate["is_duplicate"],
        is_watchlist_match=watchlist["is_match"],
    )
    db.session.add(record)
    db.session.flush()
    for check in checks:
        db.session.add(ValidationResult(screening_id=record.id, **check))
    for finding in findings:
        db.session.add(ForensicResult(screening_id=record.id, **finding))
    db.session.add(
        FaceResult(
            screening_id=record.id,
            face_count=face["face_count"],
            face_detected=face["face_detected"],
            document_face_coords=coords,
            similarity_score=face["similarity_score"],
            status=face["status"],
            message=face["message"],
        )
    )
    return record, checks
