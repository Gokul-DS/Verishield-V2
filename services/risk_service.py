from config import Config


def calculate_screening_risk(validation_results, forensic_results, face_result, duplicate_result, watchlist_result):
    """
    Module: Transparent Rule-Based Preliminary Risk Scoring Engine.
    Aggregates indicators from all 4 screening modules + Watchlist + Duplicate detection.
    Score is strictly capped between 0 and 100.
    """
    raw_score = 0
    contributing_factors = []

    # 1. Document Validation Indicators
    for v in validation_results:
        impact = v.get('score_impact', 0)
        if impact > 0 and v.get('status') in ['WARN', 'FAIL']:
            raw_score += impact
            contributing_factors.append({
                'category': 'Validation',
                'name': v.get('check_name'),
                'impact': impact,
                'details': v.get('message')
            })

    # 2. Forensic Analysis Indicators
    for f in forensic_results:
        impact = f.get('score_impact', 0)
        if impact > 0 and f.get('status') in ['WARNING', 'REVIEW']:
            raw_score += impact
            contributing_factors.append({
                'category': 'Forensics',
                'name': f.get('check_name'),
                'impact': impact,
                'details': f.get('message')
            })

    # 3. Face Comparison Indicator
    if face_result:
        status = face_result.get('status')
        sim = face_result.get('similarity_score', 0)
        if status == 'LOW SIMILARITY':
            impact = Config.RISK_WEIGHT_FACE_MISMATCH
            raw_score += impact
            contributing_factors.append({
                'category': 'Face Analysis',
                'name': 'Face Similarity Discrepancy',
                'impact': impact,
                'details': f"Low visual similarity ({sim}%) between document and presented face."
            })
        elif status == 'UNABLE TO COMPARE' and not face_result.get('face_detected'):
            impact = 10
            raw_score += impact
            contributing_factors.append({
                'category': 'Face Analysis',
                'name': 'No Portrait Detected',
                'impact': impact,
                'details': "Unable to detect a clear portrait photograph on the document."
            })

    # 4. Duplicate Record Indicator
    if duplicate_result and duplicate_result.get('is_duplicate'):
        impact = Config.RISK_WEIGHT_DUPLICATE_RECORD
        raw_score += impact
        contributing_factors.append({
            'category': 'Duplicate Screening',
            'name': 'Duplicate Document/Record',
            'impact': impact,
            'details': duplicate_result.get('details')
        })

    # 5. Demo Watchlist Match
    if watchlist_result and watchlist_result.get('is_match'):
        impact = Config.RISK_WEIGHT_WATCHLIST_MATCH
        raw_score += impact
        contributing_factors.append({
            'category': 'Watchlist Check',
            'name': 'Demo Watchlist Match',
            'impact': impact,
            'details': watchlist_result.get('message')
        })

    # Strict Cap at 100
    final_score = max(0, min(100, raw_score))

    # Risk Classification
    if final_score < Config.RISK_THRESHOLD_LOW:
        risk_level = 'LOW'
        recommendation = "Low preliminary risk profile. Standard identity verification procedure recommended."
    elif final_score < Config.RISK_THRESHOLD_MEDIUM:
        risk_level = 'MEDIUM'
        recommendation = "Medium preliminary risk profile. Secondary manual document inspection recommended."
    else:
        risk_level = 'HIGH'
        recommendation = "High preliminary risk profile. Refer to authorized officer for comprehensive manual verification."

    needs_review = any(
        v.get('category') == 'Evidence source' and v.get('status') == 'WARN'
        for v in validation_results
    )
    live = any(v.get('check_name') == 'Neural text recognition' for v in validation_results)
    if live and any(v.get('status') in ('WARN', 'FAIL') for v in validation_results):
        needs_review = True
    # Keep rule points internally for audit, but withhold the assessment when
    # the scan itself cannot support it (even if the form has every field).
    if live and any(v.get('status') == 'WARN' and v.get('category') in
                    ('Evidence source', 'Required Fields') for v in validation_results):
        risk_level = 'UNRATED'
        recommendation = "The scan lacks sufficient reliable evidence. Inspect the original or upload a clearer scan."
    elif needs_review:
        recommendation = "Incomplete or inconsistent document evidence. Verify the original document manually. " + (
            recommendation if risk_level == 'HIGH' else "The score covers only the available indicators."
        )

    return {
        'review_status': 'Requires Manual Verification' if needs_review else 'Pending Review',
        'risk_score': final_score,
        'risk_level': risk_level,
        'recommendation': recommendation,
        'contributing_factors': contributing_factors
    }
