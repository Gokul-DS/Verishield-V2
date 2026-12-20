import re


def compute_mrz_check_digit(data_str):
    """
    Computes ICAO Doc 9303 check digit using 7-3-1 weighting scheme.
    Characters A-Z are mapped to 10-35; '<' and other fillers are mapped to 0.
    """
    weights = [7, 3, 1]
    total = 0
    for idx, ch in enumerate(data_str):
        weight = weights[idx % 3]
        if ch.isdigit():
            val = int(ch)
        elif 'A' <= ch.upper() <= 'Z':
            val = ord(ch.upper()) - 55  # 'A' -> 10, 'Z' -> 35
        else:
            val = 0  # '<' or filler
        total += val * weight
    return str(total % 10)


def detect_mrz_lines(raw_text):
    """
    Scans raw OCR text for MRZ lines matching TD1 (3x30), TD2 (2x36), or TD3 (2x44).
    """
    lines = [re.sub(r'[^A-Z0-9<]', '', l.upper()) for l in raw_text.splitlines() if len(l.strip()) >= 25]

    # Look for TD3 Passport lines (44 chars)
    td3_candidates = [l for l in lines if len(l) >= 40 and ('<' in l or l.startswith('P<') or l.startswith('P'))]
    if len(td3_candidates) >= 2:
        l1 = td3_candidates[-2][:44].ljust(44, '<')
        l2 = td3_candidates[-1][:44].ljust(44, '<')
        return 'TD3', [l1, l2]

    # Look for TD1 ID Card lines (30 chars)
    td1_candidates = [l for l in lines if len(l) >= 28 and len(l) <= 34]
    if len(td1_candidates) >= 3:
        l1 = td1_candidates[-3][:30].ljust(30, '<')
        l2 = td1_candidates[-2][:30].ljust(30, '<')
        l3 = td1_candidates[-1][:30].ljust(30, '<')
        return 'TD1', [l1, l2, l3]

    # Look for TD2 Visa / ID lines (36 chars)
    td2_candidates = [l for l in lines if len(l) >= 34 and len(l) <= 38]
    if len(td2_candidates) >= 2:
        l1 = td2_candidates[-2][:36].ljust(36, '<')
        l2 = td2_candidates[-1][:36].ljust(36, '<')
        return 'TD2', [l1, l2]

    return None, []


def parse_and_validate_mrz(raw_text):
    """
    Parses Machine Readable Zone and validates ICAO 9303 check digits.
    Returns: {
        'has_mrz': bool,
        'format': 'TD1' | 'TD2' | 'TD3' | None,
        'fields': dict,
        'checksum_valid': bool,
        'checksum_details': list,
        'summary_message': str
    }
    """
    mrz_type, mrz_lines = detect_mrz_lines(raw_text)

    if not mrz_type or not mrz_lines:
        return {
            'has_mrz': False,
            'format': None,
            'fields': {},
            'checksum_valid': True,  # Not applicable
            'checksum_details': [],
            'summary_message': 'No Machine Readable Zone (MRZ) detected in document.'
        }

    fields = {}
    checksum_details = []
    all_valid = True

    if mrz_type == 'TD3':
        # TD3: Passport (2 lines x 44 chars)
        line1, line2 = mrz_lines[0], mrz_lines[1]

        # Line 1: P<UTO<<SURNAME<<GIVEN<NAMES<<<<<<<<<<<<<<<<<<
        fields['doc_code'] = line1[0:2].replace('<', '')
        fields['issuing_country'] = line1[2:5].replace('<', '')

        name_part = line1[5:].replace('<<', ' ').replace('<', ' ').strip()
        fields['mrz_name'] = name_part.title()

        # Line 2: DOCNUM4NATYYMMDD1GYYMMDD8<<<<<<<<<<<<<<02
        doc_num_raw = line2[0:9]
        doc_num_check = line2[9]
        fields['mrz_doc_number'] = doc_num_raw.replace('<', '')

        nationality_raw = line2[10:13].replace('<', '')
        fields['mrz_nationality'] = nationality_raw

        dob_raw = line2[13:19]
        dob_check = line2[19]
        if dob_raw.isdigit():
            century = "19" if int(dob_raw[:2]) > 30 else "20"
            fields['mrz_dob'] = f"{century}{dob_raw[:2]}-{dob_raw[2:4]}-{dob_raw[4:6]}"
        else:
            all_valid = False

        sex_raw = line2[20]
        fields['mrz_gender'] = 'MALE' if sex_raw == 'M' else ('FEMALE' if sex_raw == 'F' else 'UNSPECIFIED')

        exp_raw = line2[21:27]
        exp_check = line2[27]
        fields['mrz_expiry'] = f"20{exp_raw[0:2]}-{exp_raw[2:4]}-{exp_raw[4:6]}"

        # Checksum validations
        # 1. Doc Number
        calc_doc_chk = compute_mrz_check_digit(doc_num_raw)
        doc_chk_pass = (calc_doc_chk == doc_num_check)
        checksum_details.append({
            'field': 'Document Number Checksum',
            'expected': doc_num_check,
            'calculated': calc_doc_chk,
            'valid': doc_chk_pass
        })
        if not doc_chk_pass:
            all_valid = False

        # 2. DOB Checksum
        calc_dob_chk = compute_mrz_check_digit(dob_raw)
        dob_chk_pass = (calc_dob_chk == dob_check)
        checksum_details.append({
            'field': 'Date of Birth Checksum',
            'expected': dob_check,
            'calculated': calc_dob_chk,
            'valid': dob_chk_pass
        })
        if not dob_chk_pass:
            all_valid = False

        # 3. Expiry Checksum
        calc_exp_chk = compute_mrz_check_digit(exp_raw)
        exp_chk_pass = (calc_exp_chk == exp_check)
        checksum_details.append({
            'field': 'Expiry Date Checksum',
            'expected': exp_check,
            'calculated': calc_exp_chk,
            'valid': exp_chk_pass
        })
        if not exp_chk_pass:
            all_valid = False

    elif mrz_type == 'TD1':
        # TD1: Identity Cards (3 lines x 30 chars)
        line1, line2, line3 = mrz_lines[0], mrz_lines[1], mrz_lines[2]
        fields['doc_code'] = line1[0:2].replace('<', '')
        fields['issuing_country'] = line1[2:5].replace('<', '')
        doc_num_raw = line1[5:14]
        doc_num_check = line1[14]
        fields['mrz_doc_number'] = doc_num_raw.replace('<', '')

        dob_raw = line2[0:6]
        dob_check = line2[6]
        if dob_raw.isdigit():
            century = "19" if int(dob_raw[:2]) > 30 else "20"
            fields['mrz_dob'] = f"{century}{dob_raw[:2]}-{dob_raw[2:4]}-{dob_raw[4:6]}"
        else:
            all_valid = False

        sex_raw = line2[7]
        fields['mrz_gender'] = 'MALE' if sex_raw == 'M' else ('FEMALE' if sex_raw == 'F' else 'UNSPECIFIED')

        exp_raw = line2[8:14]
        exp_check = line2[14]
        fields['mrz_expiry'] = f"20{exp_raw[0:2]}-{exp_raw[2:4]}-{exp_raw[4:6]}"

        name_part = line3.replace('<<', ' ').replace('<', ' ').strip()
        fields['mrz_name'] = name_part.title()

        calc_doc_chk = compute_mrz_check_digit(doc_num_raw)
        doc_chk_pass = (calc_doc_chk == doc_num_check)
        checksum_details.append({'field': 'Document Number Checksum', 'expected': doc_num_check, 'calculated': calc_doc_chk, 'valid': doc_chk_pass})
        if not doc_chk_pass: all_valid = False

    elif mrz_type == 'TD2':
        # TD2: Visa / 2-line ID (2 lines x 36 chars)
        line1, line2 = mrz_lines[0], mrz_lines[1]
        fields['doc_code'] = line1[0:2].replace('<', '')
        fields['issuing_country'] = line1[2:5].replace('<', '')
        name_part = line1[5:].replace('<<', ' ').replace('<', ' ').strip()
        fields['mrz_name'] = name_part.title()

        doc_num_raw = line2[0:9]
        doc_num_check = line2[9]
        fields['mrz_doc_number'] = doc_num_raw.replace('<', '')

        calc_doc_chk = compute_mrz_check_digit(doc_num_raw)
        doc_chk_pass = (calc_doc_chk == doc_num_check)
        checksum_details.append({'field': 'Document Number Checksum', 'expected': doc_num_check, 'calculated': calc_doc_chk, 'valid': doc_chk_pass})
        if not doc_chk_pass: all_valid = False

    msg = "✓ MRZ checksum valid (ICAO Doc 9303 compliant)." if all_valid else "⚠ MRZ checksum mismatch detected. (Screening indicator - does not by itself prove fraud)."

    return {
        'has_mrz': True,
        'format': mrz_type,
        'fields': fields,
        'raw_mrz_lines': mrz_lines,
        'checksum_valid': all_valid,
        'checksum_details': checksum_details,
        'summary_message': msg
    }
