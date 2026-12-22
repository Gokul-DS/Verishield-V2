import re
from datetime import datetime

from clock_utc import utc_now
from config import Config


def parse_flexible_date(date_str):
    """Parses various date string formats into a standard datetime object."""
    if not date_str:
        return None
    date_str = str(date_str).strip()
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%m-%d-%Y",
        "%d.%m.%Y",
        "%m.%d.%Y",
        "%Y.%m.%d",
        "%Y%m%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


def clean_token(val):
    """Normalizes string for robust token comparison."""
    if not val:
        return ""
    return re.sub(r"[^a-zA-Z0-9]", "", str(val).lower())


def validate_document_data(candidate_info, ocr_data, mrz_data):
    """
    Module 2: Document Validation Engine.
    Executes real checks across:
    1. Date Validation (Future DOB, Expiry, Expired Document)
    2. Required Fields Validation (Type specific)
    3. Format & Regex Validation
    4. Consistency Validation (Form vs OCR vs MRZ)
    """
    validation_checks = []
    if ocr_data.get("ocr_mode") == "SYNTHETIC_FALLBACK":
        validation_checks.append(
            {
                "check_name": "Demo extraction",
                "category": "Evidence source",
                "status": "INFO",
                "score_impact": 0,
                "message": "Simulated demo. OCR text and machine-readable fields were generated from sample data.",
            }
        )
    elif ocr_data.get("ocr_mode") == "PP-OCRv6":
        confidence = ocr_data["confidence"]
        lines = ocr_data["line_count"]
        lowest = ocr_data["lowest_confidence"]
        summary = (
            f"PP-OCRv6 read {lines} text regions. Mean recognition confidence "
            f"{confidence}%, lowest {lowest}%."
        )
        from services.date_fields import CONFUSED_LABEL, read_dates

        warnings = []
        typed_name = candidate_info.get("full_name") or ""
        scanned_name = ocr_data["extracted_fields"].get("full_name") or ""
        if typed_name and scanned_name and typed_name.strip():

            def normalized_name(value):
                return " ".join(value.casefold().split())

            if normalized_name(typed_name) != normalized_name(scanned_name):
                warnings.append(
                    "Entered name differs from OCR. Compare spelling and order against the scan."
                )
        if CONFUSED_LABEL.search(ocr_data.get("raw_text") or ""):
            warnings.append(
                "Possible O/0 confusion in a date label. Check the label and date against the scan."
            )
        from services.ocr_service import labelled_numbers

        if len(labelled_numbers(ocr_data.get("raw_text") or "")) > 1:
            warnings.append(
                "Conflicting printed document numbers. Check the original scan."
            )
        if ocr_data.get("low_focus"):
            warnings.append(
                "Low sharpness. Check the readings against the original or retake the scan in focus."
            )
        if ocr_data.get("contrast_adjusted"):
            warnings.append(
                "Low contrast. OCR used a contrast-adjusted copy. Inspect the original or rescan."
            )
        for field in read_dates(ocr_data.get("raw_text") or "")[1]:
            label = {
                "expiry_date": "Expiry date",
                "dob": "Date of birth",
                "issue_date": "Issue date",
            }[field]
            warnings.append(
                f"{label} is ambiguous, invalid or conflicting. Check the original."
            )
        if lowest < Config.OCR_CONFIDENCE_THRESHOLD:
            warnings.append("Review low-confidence text against the scan.")
        if candidate_info.get("document_type") == "Passport" and not mrz_data.get(
            "has_mrz"
        ):
            warnings.append(
                "No complete passport MRZ was read. Inspect the lower lines manually."
            )
        if not ocr_data["extracted_fields"].get("document_number") and not mrz_data.get(
            "fields", {}
        ).get("mrz_doc_number"):
            warnings.append(
                "Document number could not be read independently. Check the document manually."
            )
        validation_checks.append(
            {
                "check_name": "Neural text recognition",
                "category": "Evidence source",
                "status": "WARN" if warnings else "INFO",
                "score_impact": 0,
                "message": " ".join([summary, *warnings]),
            }
        )
    elif ocr_data.get("ocr_mode") == "TESSERACT_LIVE":
        confidence = ocr_data.get("confidence", 0)
        if confidence < Config.OCR_CONFIDENCE_THRESHOLD or not ocr_data.get(
            "extracted_fields"
        ):
            validation_checks.append(
                {
                    "check_name": "OCR quality",
                    "category": "Evidence source",
                    "status": "WARN",
                    "score_impact": 0,
                    "message": "Check the original scan manually. "
                    + (
                        "No structured fields were extracted."
                        if not ocr_data.get("extracted_fields")
                        else f"Mean OCR confidence was {confidence}%, below {Config.OCR_CONFIDENCE_THRESHOLD}%."
                    ),
                }
            )

    doc_type = (candidate_info.get("document_type") or "Passport").strip()
    form_name = (candidate_info.get("full_name") or "").strip()
    form_num = (candidate_info.get("document_number") or "").strip()
    form_dob = candidate_info.get("dob")
    form_exp = candidate_info.get("expiry_date")
    candidate_info.get("nationality")

    ocr_fields = ocr_data.get("extracted_fields", {})
    mrz_fields = mrz_data.get("fields", {})

    if ocr_data.get("ocr_mode") == "PP-OCRv6" and not mrz_data.get("checksum_valid"):
        mrz_fields = {
            k: v for k, v in mrz_fields.items() if k not in ("mrz_dob", "mrz_expiry")
        }
    now = utc_now()
    if ocr_data.get("ocr_mode") == "PP-OCRv6":
        birth = parse_flexible_date(ocr_fields.get("dob") or mrz_fields.get("mrz_dob"))
        expiry = parse_flexible_date(
            ocr_fields.get("expiry_date") or mrz_fields.get("mrz_expiry")
        )
        issue = parse_flexible_date(ocr_fields.get("issue_date"))
        if issue:
            problems = []
            if birth and issue < birth:
                problems.append("Issue date precedes birth.")
            if expiry and issue > expiry:
                problems.append("Issue date follows expiry.")
            if issue.date() > now.date():
                problems.append("Issue date is in the future.")
            if problems:
                validation_checks.append(
                    {
                        "check_name": "Issue date chronology",
                        "category": "Evidence source",
                        "status": "WARN",
                        "score_impact": 0,
                        "message": " ".join(problems)
                        + " Verify these dates on the original.",
                    }
                )
        if birth and expiry and expiry <= birth:
            validation_checks.append(
                {
                    "check_name": "Date order",
                    "category": "Evidence source",
                    "status": "WARN",
                    "score_impact": 0,
                    "message": "Expiry is on or before the birth date. Inspect both dates on the original.",
                }
            )
        printed = ocr_fields.get("document_number")
        coded = mrz_fields.get("mrz_doc_number")
        if (
            printed
            and coded
            and mrz_data.get("checksum_valid")
            and clean_token(printed) != clean_token(coded)
        ):
            validation_checks.append(
                {
                    "check_name": "Printed and machine-readable numbers",
                    "category": "Evidence source",
                    "status": "WARN",
                    "score_impact": 0,
                    "message": "The printed number differs from the machine-readable zone. Inspect both readings.",
                }
            )

    # =========================================================================
    # 1. REQUIRED FIELDS CHECK
    # =========================================================================
    required_map = {
        "Passport": ["full_name", "document_number", "dob", "expiry_date"],
        "Visa": ["full_name", "document_number", "expiry_date"],
        "National ID": ["full_name", "document_number", "dob"],
        "Driving License": ["full_name", "document_number", "dob"],
        "Permit": ["full_name", "document_number"],
    }
    expected_reqs = required_map.get(doc_type, ["full_name", "document_number"])
    missing_reqs = []
    for req in expected_reqs:
        key = {
            "full_name": "mrz_name",
            "document_number": "mrz_doc_number",
            "expiry_date": "mrz_expiry",
        }.get(req, f"mrz_{req}")
        val = ocr_fields.get(req) or mrz_fields.get(key)
        if ocr_data.get("ocr_mode") != "PP-OCRv6":
            val = val or candidate_info.get(req)
        if not val:
            missing_reqs.append(req.replace("_", " ").title())

    if missing_reqs:
        validation_checks.append(
            {
                "check_name": "Required Document Fields",
                "category": "Required Fields",
                "status": "WARN",
                "score_impact": Config.RISK_WEIGHT_REQUIRED_MISSING,
                "message": f"Expected required field(s) missing: {', '.join(missing_reqs)}.",
            }
        )
    else:
        validation_checks.append(
            {
                "check_name": "Required Document Fields",
                "category": "Required Fields",
                "status": "PASS",
                "score_impact": 0,
                "message": "All mandatory identity document fields are present.",
            }
        )

    # =========================================================================
    # 2. DATE VALIDATIONS
    # =========================================================================
    # Reviewer entries must never conceal a conflicting printed date.
    def date_to_check(key, mrz_key, entered, label):
        live = ocr_data.get("ocr_mode") == "PP-OCRv6"
        if live and (
            key in read_dates(ocr_data.get("raw_text") or "")[1]
            or not (ocr_fields.get(key) or mrz_fields.get(mrz_key))
        ):
            return None
        values = [
            v for v in (ocr_fields.get(key), mrz_fields.get(mrz_key), entered) if v
        ]
        dates = [parse_flexible_date(v) for v in values]
        if len(values) > 1 and (None in dates or len(set(dates)) > 1):
            validation_checks.append(
                {
                    "check_name": label + " comparison",
                    "category": "Evidence source" if live else "Consistency Validation",
                    "status": "WARN",
                    "score_impact": 0,
                    "message": f"{label} differs between sources or is unreadable. Check the original.",
                }
            )
            if (
                live
                and ocr_fields.get(key)
                and mrz_fields.get(mrz_key)
                and dates[0] != dates[1]
            ):
                return None
        return values[0] if values else None

    dob_val = date_to_check("dob", "mrz_dob", form_dob, "Date of birth")
    if dob_val:
        dob_dt = parse_flexible_date(dob_val)
        if dob_dt:
            if dob_dt > now:
                validation_checks.append(
                    {
                        "check_name": "Date of Birth Validity",
                        "category": "Date Validation",
                        "status": "FAIL",
                        "score_impact": 25,
                        "message": f"Date of birth ({dob_val}) is in the future.",
                    }
                )
            else:
                age_years = (now - dob_dt).days // 365
                validation_checks.append(
                    {
                        "check_name": "Date of Birth Validity",
                        "category": "Date Validation",
                        "status": "PASS",
                        "score_impact": 0,
                        "message": f"Date of birth is not in the future ({dob_val}, approx {age_years} years old).",
                    }
                )
        else:
            validation_checks.append(
                {
                    "check_name": "Date of Birth Validity",
                    "category": "Date Validation",
                    "status": "WARN",
                    "score_impact": 10,
                    "message": f"Date of birth format is unparseable: '{dob_val}'.",
                }
            )

    # B. Expiry Date
    exp_val = date_to_check("expiry_date", "mrz_expiry", form_exp, "Expiry date")
    if exp_val:
        exp_dt = parse_flexible_date(exp_val)
        if exp_dt:
            if exp_dt.date() < now.date():
                days_expired = (now - exp_dt).days
                validation_checks.append(
                    {
                        "check_name": "Document Expiry Status",
                        "category": "Date Validation",
                        "status": "WARN",
                        "score_impact": Config.RISK_WEIGHT_EXPIRED_DOC,
                        "message": f"Document expired on {exp_val} ({days_expired} days ago).",
                    }
                )
            else:
                validation_checks.append(
                    {
                        "check_name": "Document Expiry Status",
                        "category": "Date Validation",
                        "status": "PASS",
                        "score_impact": 0,
                        "message": f"Document is within validity period (expires {exp_val}).",
                    }
                )
        else:
            validation_checks.append(
                {
                    "check_name": "Document Expiry Status",
                    "category": "Date Validation",
                    "status": "WARN",
                    "score_impact": 10,
                    "message": f"Document expiry date format could not be verified: '{exp_val}'.",
                }
            )

    # =========================================================================
    # 3. FORMAT & REGEX VALIDATION
    # =========================================================================
    if form_num:
        clean_num = clean_token(form_num)
        if len(clean_num) < 4 or len(clean_num) > 25:
            validation_checks.append(
                {
                    "check_name": "Document Number Format",
                    "category": "Format Validation",
                    "status": "WARN",
                    "score_impact": 10,
                    "message": f"Document number length ({len(clean_num)}) is outside standard format bounds (4-25 chars).",
                }
            )
        else:
            validation_checks.append(
                {
                    "check_name": "Document Number Format",
                    "category": "Format Validation",
                    "status": "PASS",
                    "score_impact": 0,
                    "message": "Document number format conforms to standard syntactic parameters.",
                }
            )

    # =========================================================================
    # 4. CROSS-FIELD CONSISTENCY VALIDATION
    # =========================================================================
    # A. Form Doc Number vs OCR / MRZ
    ocr_num = ocr_fields.get("document_number")
    mrz_num = mrz_fields.get("mrz_doc_number")

    if form_num and ocr_num:
        if clean_token(form_num) == clean_token(ocr_num):
            validation_checks.append(
                {
                    "check_name": "Form vs OCR Document Number Match",
                    "category": "Consistency Validation",
                    "status": "PASS",
                    "score_impact": 0,
                    "message": f"Form document number matches extracted OCR value ('{form_num}').",
                }
            )
        else:
            validation_checks.append(
                {
                    "check_name": "Form vs OCR Document Number Match",
                    "category": "Consistency Validation",
                    "status": "WARN",
                    "score_impact": Config.RISK_WEIGHT_OCR_MRZ_MISMATCH,
                    "message": f"Mismatch: Form says '{form_num}', but OCR extracted '{ocr_num}'.",
                }
            )

    # B. MRZ vs Form / OCR Number
    if mrz_num and (form_num or ocr_num):
        target = form_num or ocr_num
        if clean_token(mrz_num) == clean_token(target):
            validation_checks.append(
                {
                    "check_name": "MRZ vs Document Number Consistency",
                    "category": "Consistency Validation",
                    "status": "PASS",
                    "score_impact": 0,
                    "message": f"MRZ document number ('{mrz_num}') matches document text.",
                }
            )
        else:
            validation_checks.append(
                {
                    "check_name": "MRZ vs Document Number Consistency",
                    "category": "Consistency Validation",
                    "status": "WARN",
                    "score_impact": Config.RISK_WEIGHT_OCR_MRZ_MISMATCH,
                    "message": f"Mismatch: Document text indicates '{target}', but MRZ reads '{mrz_num}'.",
                }
            )

    # C. Name Consistency
    mrz_name = mrz_fields.get("mrz_name")
    if form_name and mrz_name:
        form_tokens = {clean_token(t) for t in form_name.split() if clean_token(t)}
        mrz_tokens = {clean_token(t) for t in mrz_name.split() if clean_token(t)}
        if form_tokens and form_tokens == mrz_tokens:
            validation_checks.append(
                {
                    "check_name": "Form vs MRZ Name Consistency",
                    "category": "Consistency Validation",
                    "status": "PASS",
                    "score_impact": 0,
                    "message": f"Name on document ('{form_name}') is consistent with MRZ zone ('{mrz_name}').",
                }
            )
        else:
            validation_checks.append(
                {
                    "check_name": "Form vs MRZ Name Consistency",
                    "category": "Consistency Validation",
                    "status": "WARN",
                    "score_impact": 15,
                    "message": f"Name mismatch: Form indicates '{form_name}', but MRZ zone contains '{mrz_name}'.",
                }
            )

    # D. MRZ Checksum Status Integration
    if mrz_data.get("has_mrz"):
        if mrz_data.get("checksum_valid"):
            validation_checks.append(
                {
                    "check_name": "MRZ Checksum Algorithm",
                    "category": "Consistency Validation",
                    "status": "PASS",
                    "score_impact": 0,
                    "message": "The MRZ check digits tested by this parser matched.",
                }
            )
        else:
            validation_checks.append(
                {
                    "check_name": "MRZ Checksum Algorithm",
                    "category": "Consistency Validation",
                    "status": "WARN",
                    "score_impact": Config.RISK_WEIGHT_MRZ_CHECKSUM_FAIL,
                    "message": "MRZ check digit mismatch or unreadable field. Review the scan before drawing conclusions.",
                }
            )

    return validation_checks
