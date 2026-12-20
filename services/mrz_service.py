from datetime import date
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
    # Preserve positions. Padding, truncation and unrelated lines can invent a match.
    lines = [re.sub(r'\s+', '', line.upper()) for line in raw_text.splitlines() if line.strip()]
    for index, first in enumerate(lines):
        if not re.match(r'^[PIACV][A-Z<][A-Z<]{3}', first):
            continue
        for kind, width, count in [('TD3', 44, 2), ('TD1', 30, 3), ('TD2', 36, 2)]:
            group = lines[index:index + count]
            if len(group) != count or not all(
                len(line) == width and re.fullmatch(r'[A-Z0-9<]+', line) for line in group
            ):
                continue
            if '<<' in (group[2] if kind == 'TD1' else first):
                return kind, group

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
            'checksum_valid': None,  # Not applicable
            'checksum_details': [],
            'summary_message': 'No Machine Readable Zone (MRZ) detected in document.'
        }

    # ICAO Doc 9303 Parts 4, 5 and 6. Only the common fixed-length layouts
    # are supported. Extended numbers and unreadable dates require inspection.
    first, second = mrz_lines[:2]
    fields = {'doc_code': first[:2].replace('<', ''),
              'issuing_country': first[2:5].replace('<', '')}
    checks = []

    def check(label, value, printed):
        calculated = compute_mrz_check_digit(value)
        checks.append({'field': label + ' Checksum', 'expected': printed,
                       'calculated': calculated, 'valid': calculated == printed})

    if mrz_type == 'TD1':
        number, birth, expiry = first[5:15], second[:7], second[8:15]
        name, sex, nationality = mrz_lines[2], second[7], second[15:18]
        composite = first[5:] + second[:7] + second[8:15] + second[18:29]
    else:
        number, birth, expiry = second[:10], second[13:20], second[21:28]
        name, sex, nationality = first[5:], second[20], second[10:13]
        composite = number + birth + second[21:-1]

    fields['mrz_name'] = ' '.join(name.replace('<', ' ').split()).title()
    fields['mrz_doc_number'] = number[:-1].replace('<', '')
    fields['mrz_nationality'] = nationality.replace('<', '')
    fields['mrz_gender'] = {'M': 'MALE', 'F': 'FEMALE'}.get(sex, 'UNSPECIFIED')
    for label, value in [('Document Number', number), ('Date of Birth', birth),
                         ('Expiry Date', expiry)]:
        check(label, value[:-1], value[-1])
    if not first.startswith('V'):
        if mrz_type == 'TD3' and second[28:43] != '<' * 15:
            check('Optional Data', second[28:42], second[42])
        check('Composite', composite, second[-1])

    for key, raw in [('mrz_dob', birth[:6]), ('mrz_expiry', expiry[:6])]:
        if raw.isdigit():
            year = 2000 + int(raw[:2])
            if key == 'mrz_dob' and raw > date.today().strftime('%y%m%d'):
                year -= 100
            try:
                fields[key] = date(year, int(raw[2:4]), int(raw[4:])).isoformat()
            except ValueError:
                pass

    valid = all(item['valid'] for item in checks)
    valid = valid and all(fields.get(k) for k in ('mrz_dob', 'mrz_expiry', 'mrz_doc_number'))
    return {
        'has_mrz': True,
        'format': mrz_type,
        'fields': fields,
        'raw_mrz_lines': mrz_lines,
        'checksum_valid': bool(valid),
        'checksum_details': checks,
        'summary_message': ('The tested MRZ check digits match.' if valid else
                            'Review the MRZ. A field was unreadable or a check digit failed.')
    }
