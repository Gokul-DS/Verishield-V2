from services.mrz_service import compute_mrz_check_digit, parse_and_validate_mrz


def test_compute_mrz_check_digit():
    # ICAO standard test vector
    # 'HA672242<6' -> compute check digit for 'HA672242<'
    # HA: 17*7 + 10*3 = 119 + 30 = 149
    # 67: 6*1 + 7*7 = 6 + 49 = 55
    # 22: 2*3 + 2*1 = 6 + 2 = 8
    # 42: 4*7 + 2*3 = 28 + 6 = 34
    # <: 0*1 = 0
    # Total = 149 + 55 + 8 + 34 + 0 = 246 % 10 = 6
    chk = compute_mrz_check_digit('HA672242<')
    assert chk == '6'


def test_parse_valid_mrz_td3():
    mrz_text = (
        "P<UTO<<MORGAN<<ALEX<<<<<<<<<<<<<<<<<<<<<<<<<\n"
        "L892011454UTO9205141M3205138<<<<<<<<<<<<<<02"
    )
    res = parse_and_validate_mrz(mrz_text)
    assert res['has_mrz'] is True
    assert res['format'] == 'TD3'
    assert res['fields']['mrz_doc_number'] == 'L89201145'
    assert res['fields']['mrz_gender'] == 'MALE'
