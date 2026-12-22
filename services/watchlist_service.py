from flask import current_app
from database import db
from models.watchlist_record import WatchlistRecord


def check_demo_watchlist(document_number):
    """
    Checks document number against the local demonstration watchlist database.
    Clearly labeled as DEMO / CONFIGURABLE WATCHLIST.
    """
    if not current_app.config['DEMO_MODE']:
        return {'is_match': False, 'record': None, 'message': 'Watchlist check disabled.'}
    if not document_number:
        return {
            'is_match': False,
            'record': None,
            'message': 'No document number provided for watchlist check.'
        }

    clean_num = document_number.strip().upper()
    match = WatchlistRecord.query.filter(
        WatchlistRecord.document_number.ilike(clean_num),
        WatchlistRecord.status == 'ACTIVE'
    ).first()

    if match:
        return {
            'is_match': True,
            'record': match.to_dict(),
            'message': f"⚠ DEMO WATCHLIST MATCH: Flagged under '{match.reason}' (Risk: {match.risk_category}). Manual review required."
        }

    return {
        'is_match': False,
        'record': None,
        'message': "No matching records found in Demo / Configurable Watchlist."
    }


def add_watchlist_record(document_number, entity_name, reason, nationality="UTOPIA", risk_category="HIGH"):
    """Adds a new record to the demo watchlist."""
    num = document_number.strip().upper()
    existing = WatchlistRecord.query.filter_by(document_number=num).first()
    if existing:
        existing.entity_name = entity_name
        existing.reason = reason
        existing.nationality = nationality
        existing.risk_category = risk_category
        existing.status = 'ACTIVE'
    else:
        rec = WatchlistRecord(
            document_number=num,
            entity_name=entity_name,
            nationality=nationality,
            reason=reason,
            risk_category=risk_category,
            status='ACTIVE'
        )
        db.session.add(rec)
    db.session.commit()
    return True


def delete_watchlist_record(record_id):
    """Deletes a record from the demo watchlist."""
    rec = db.session.get(WatchlistRecord, record_id)
    if rec:
        db.session.delete(rec)
        db.session.commit()
        return True
    return False
