from services.risk_service import calculate_screening_risk


def test_risk_score_low():
    validations = [{'check_name': 'Format Check', 'status': 'PASS', 'score_impact': 0}]
    forensics = [{'check_name': 'Image Quality', 'status': 'PASS', 'score_impact': 0}]
    res = calculate_screening_risk(validations, forensics, None, None, None)
    assert res['risk_score'] == 0
    assert res['risk_level'] == 'LOW'


def test_risk_score_capping_and_factors():
    validations = [
        {'check_name': 'Expired Document', 'status': 'WARN', 'score_impact': 25, 'message': 'Expired'},
        {'check_name': 'MRZ Checksum Mismatch', 'status': 'WARN', 'score_impact': 15, 'message': 'Checksum fail'},
        {'check_name': 'Doc Number Mismatch', 'status': 'WARN', 'score_impact': 20, 'message': 'Mismatch'},
    ]
    forensics = [
        {'check_name': 'ELA Compression Anomaly', 'status': 'WARNING', 'score_impact': 20, 'message': 'ELA warning'},
        {'check_name': 'Photo Region Integrity', 'status': 'REVIEW', 'score_impact': 15, 'message': 'Photo concern'}
    ]
    watchlist_res = {'is_match': True, 'message': 'Watchlist match'}

    res = calculate_screening_risk(validations, forensics, None, None, watchlist_res)
    # Sum = 25+15+20 + 20+15 + 30 = 125 -> capped at 100
    assert res['risk_score'] == 100
    assert res['risk_level'] == 'HIGH'
    assert len(res['contributing_factors']) >= 5
