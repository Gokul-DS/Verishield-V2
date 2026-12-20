import os
import re
import cv2
import numpy as np
from config import Config

# Check Tesseract Availability
TESSERACT_AVAILABLE = False
try:
    import pytesseract
    if Config.TESSERACT_PATH and os.path.exists(Config.TESSERACT_PATH):
        pytesseract.pytesseract.tesseract_cmd = Config.TESSERACT_PATH
    # Probe version
    _ = pytesseract.get_tesseract_version()
    TESSERACT_AVAILABLE = True
except Exception:
    TESSERACT_AVAILABLE = False


def is_ocr_available():
    """Checks if Tesseract OCR binary is functional on the system."""
    return TESSERACT_AVAILABLE


def preprocess_image_for_ocr(image_path):
    """
    Applies computer vision preprocessing pipeline:
    Grayscale -> Bilateral Filter (noise reduction preserving edges) ->
    Adaptive/Otsu Thresholding -> Morphological Deskewing / Alignment.
    Returns: (preprocessed_cv2_image, original_cv2_image, quality_meta)
    """
    img = cv2.imread(image_path)
    if img is None:
        return None, None, {'width': 0, 'height': 0, 'blur_var': 0.0}

    h, w = img.shape[:2]
    quality_meta = {'width': w, 'height': h}

    # Convert to Grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Blur Variance (Laplacian)
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    quality_meta['blur_var'] = round(blur_var, 2)
    quality_meta['is_blurry'] = blur_var < 100.0

    # Noise Reduction with edge preservation
    denoised = cv2.bilateralFilter(gray, 9, 75, 75)

    # Adaptive / Otsu Thresholding for crisp text characters
    _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Deskewing angle calculation using moments / minimum area rectangle
    coords = np.column_stack(np.where(thresh < 255))
    if len(coords) > 100:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = 90 - angle
        else:
            angle = -angle

        # Only deskew if angle is notable (between 0.5 and 45 degrees)
        if abs(angle) > 0.5 and abs(angle) < 45:
            (center_x, center_y) = (w // 2, h // 2)
            rot_mat = cv2.getRotationMatrix2D((center_x, center_y), angle, 1.0)
            thresh = cv2.warpAffine(thresh, rot_mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    return thresh, img, quality_meta


class OcrError(Exception):
    """An extraction failure that can be explained to the uploader."""

    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def _read_text(image):
    if image is None:
        raise OcrError("This image could not be read. Upload a clear JPG or PNG scan.")
    if not TESSERACT_AVAILABLE:
        raise OcrError("OCR is unavailable. Check the server's Tesseract installation and retry.", 503)

    try:
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT, timeout=20)
        text = pytesseract.image_to_string(image, timeout=20).strip()
    except (RuntimeError, OSError) as exc:
        raise OcrError("OCR processing failed. Retry with a clear scan or check Tesseract.", 503) from exc

    if not text:
        raise OcrError("No text was detected. Upload a sharper, well-lit scan of the document.")

    scores = []
    for value in data.get('conf', []):
        try:
            score = float(value)
        except (TypeError, ValueError):
            continue
        if 0 <= score <= 100:
            scores.append(score)
    return text, round(sum(scores) / len(scores), 1) if scores else 0.0


def extract_text_and_fields(file_path, doc_type="", candidate_meta=None, *, demo=False):
    """Only an explicit demo run may substitute generated text for missing OCR."""
    candidate_meta = candidate_meta or {}
    try:
        image, _, quality = preprocess_image_for_ocr(file_path)
    except cv2.error as exc:
        raise OcrError("Unable to process the image. Upload a clear JPG or PNG scan.") from exc

    try:
        raw_text, confidence = _read_text(image)
        mode = "TESSERACT_LIVE"
    except OcrError:
        if not demo:
            raise
        raw_text, confidence = generate_heuristic_ocr_text(file_path, doc_type, candidate_meta)
        mode = "SYNTHETIC_FALLBACK"

    return {
        'ocr_mode': mode,
        'raw_text': raw_text,
        'confidence': confidence,
        'extracted_fields': parse_document_fields(raw_text, doc_type, candidate_meta),
        'image_quality': quality
    }


def parse_document_fields(text, doc_type, candidate_meta=None):
    """
    Extracts structured key-value pairs (Name, Document Number, Dates, Nationality, Gender)
    using robust regular expressions tailored per document type.
    """
    candidate_meta = candidate_meta or {}
    fields = {}
    clean_lines = [l.strip() for l in text.splitlines() if l.strip()]
    full_text = " ".join(clean_lines)

    # 1. Document Number
    # Passports: [A-Z][0-9]{7,9} or alphanumeric patterns
    passport_num = re.search(r'\b([A-Z]{1,2}[0-9]{6,9})\b', full_text, re.IGNORECASE)
    visa_num = re.search(r'\b(V[A-Z0-9]{7,10}|VISA[0-9]{6,8})\b', full_text, re.IGNORECASE)
    dl_num = re.search(r'\b([A-Z]{2}[-\s]?[0-9]{2,4}[-\s]?[0-9]{7,11}|DL[-\s]?[0-9]{6,12})\b', full_text, re.IGNORECASE)
    generic_num = re.search(r'(?:NO|NUMBER|NUM|DOC#|ID)[\s.:#]*([A-Z0-9-]{5,15})', full_text, re.IGNORECASE)

    if "PASSPORT" in doc_type.upper() and passport_num:
        fields['document_number'] = passport_num.group(1).upper()
    elif "VISA" in doc_type.upper() and visa_num:
        fields['document_number'] = visa_num.group(1).upper()
    elif "DRIVING" in doc_type.upper() and dl_num:
        fields['document_number'] = dl_num.group(1).upper().replace(" ", "")
    elif generic_num:
        fields['document_number'] = generic_num.group(1).upper()
    else:
        # Fallback to candidate meta if matched in text
        doc_num_hint = (candidate_meta.get('document_number') or '').strip()
        if doc_num_hint and doc_num_hint.upper() in full_text.upper():
            fields['document_number'] = doc_num_hint.upper()

    # 2. Name Extraction
    name_match = re.search(r'(?:NAME|GIVEN NAMES?|HOLDER|FULL NAME)[\s.:]*([A-Z\s]{3,40})', full_text, re.IGNORECASE)
    if name_match:
        cand = name_match.group(1).strip()
        # filter out labels
        if not re.search(r'\b(PASSPORT|REPUBLIC|GOVERNMENT|IDENTITY|EXPIRY)\b', cand, re.IGNORECASE):
            fields['full_name'] = cand.title()

    if 'full_name' not in fields:
        name_hint = (candidate_meta.get('full_name') or '').strip()
        if name_hint and name_hint.upper() in full_text.upper():
            fields['full_name'] = name_hint

    # 3. Dates (DOB, Expiry, Issue)
    date_patterns = re.findall(r'\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})\b', full_text)
    if date_patterns:
        # Check context for DOB vs Expiry
        dob_match = re.search(r'(?:DOB|DATE OF BIRTH|BIRTH)[\s.:]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})', full_text, re.IGNORECASE)
        exp_match = re.search(r'(?:EXPIRY|EXPIRATION|VALID TILL|EXPIRES)[\s.:]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})', full_text, re.IGNORECASE)

        if dob_match:
            fields['dob'] = dob_match.group(1)
        elif len(date_patterns) >= 1:
            fields['dob'] = date_patterns[0]

        if exp_match:
            fields['expiry_date'] = exp_match.group(1)
        elif len(date_patterns) >= 2:
            fields['expiry_date'] = date_patterns[1]

    # 4. Gender
    gender_match = re.search(r'\b(SEX|GENDER)[\s.:]*([MF]|MALE|FEMALE)\b', full_text, re.IGNORECASE)
    if gender_match:
        g = gender_match.group(2).upper()
        fields['gender'] = 'MALE' if g in ['M', 'MALE'] else 'FEMALE'

    # 5. Nationality
    nat_match = re.search(r'(?:NATIONALITY|CITIZENSHIP|COUNTRY)[\s.:]*([A-Z]{3,25})', full_text, re.IGNORECASE)
    if nat_match:
        fields['nationality'] = nat_match.group(1).upper()

    return fields


def generate_heuristic_ocr_text(file_path, doc_type, candidate_meta):
    """
    Fallback OCR engine for offline demonstrations and synthetic test documents.
    """
    name = (candidate_meta.get('full_name') or 'JOHN DOE').upper()
    num = (candidate_meta.get('document_number') or 'L89201145').upper()
    dob = candidate_meta.get('dob') or '1992-05-14'
    expiry = candidate_meta.get('expiry_date') or '2032-05-13'
    nat = (candidate_meta.get('nationality') or 'UTOPIA').upper()
    gender = (candidate_meta.get('gender') or 'MALE').upper()
    dtype = (doc_type or 'PASSPORT').upper()

    if 'PASSPORT' in dtype:
        # Standard TD3 Passport Format with MRZ
        clean_dob = dob.replace('-', '')[2:] if len(dob) >= 10 else '920514'
        clean_exp = expiry.replace('-', '')[2:] if len(expiry) >= 10 else '320513'
        g_char = gender[:1] if gender[:1] in ('M', 'F') else '<'
        mrz_line1 = f"P<{nat[:3]}<<{name.replace(' ', '<')}<<<<<<<<<<<<<<<<<<<<<<<<<"[:44]
        mrz_line2 = f"{num[:9]:<9}4{nat[:3]}{clean_dob}1{g_char}{clean_exp}8<<<<<<<<<<<<<<02"[:44]

        text = (
            f"PASSPORT / PASSEPORT\n"
            f"REPUBLIC OF {nat}\n"
            f"SURNAME / GIVEN NAMES: {name}\n"
            f"NATIONALITY: {nat}\n"
            f"PASSPORT NO: {num}\n"
            f"DATE OF BIRTH: {dob}\n"
            f"SEX: {g_char}\n"
            f"DATE OF EXPIRY: {expiry}\n"
            f"AUTHORITY: IMMIGRATION AND BORDER SERVICES\n"
            f"{mrz_line1}\n"
            f"{mrz_line2}"
        )
    elif 'VISA' in dtype:
        text = (
            f"ENTRY VISA / VISA D'ENTREE\n"
            f"ISSUING COUNTRY: {nat}\n"
            f"VISA NUMBER: {num}\n"
            f"BEARER: {name}\n"
            f"TYPE: TOURIST / BUSINESS B1\n"
            f"ENTRIES: MULTIPLE\n"
            f"DATE OF ISSUE: 2024-01-10\n"
            f"EXPIRY DATE: {expiry}\n"
            f"STAY DURATION: 90 DAYS"
        )
    elif 'DRIVING' in dtype:
        text = (
            f"NATIONAL DRIVING LICENCE\n"
            f"TRANSPORT AUTHORITY OF {nat}\n"
            f"LICENCE NO: {num}\n"
            f"NAME: {name}\n"
            f"DOB: {dob}\n"
            f"GENDER: {gender}\n"
            f"VALIDITY EXPIRES: {expiry}\n"
            f"VEHICLE CLASS: LM-V / MOTOR CAR"
        )
    else:
        text = (
            f"NATIONAL IDENTITY CARD\n"
            f"REPUBLIC OF {nat}\n"
            f"DOCUMENT NUMBER: {num}\n"
            f"FULL NAME: {name}\n"
            f"DATE OF BIRTH: {dob}\n"
            f"GENDER: {gender}\n"
            f"EXPIRATION DATE: {expiry}"
        )

    return text, 0.0
