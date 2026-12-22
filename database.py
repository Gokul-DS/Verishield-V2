import sys
from getpass import getpass
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import generate_password_hash
from config import Config

db = SQLAlchemy()


def init_db(app):
    """Initializes SQLAlchemy, creates all tables, and seeds initial data."""
    db.init_app(app)
    with app.app_context():
        # Import all models to ensure they are registered with SQLAlchemy
        from models.user import User
        from models.document import Document
        from models.extracted_data import ExtractedData
        from models.screening import Screening
        from models.validation_result import ValidationResult
        from models.forensic_result import ForensicResult
        from models.face_result import FaceResult
        from models.audit_log import AuditLog
        from models.watchlist_record import WatchlistRecord

        from services.access import Membership, Policy
        from services.assignments import Assignment
        from services.retention import drain
        import vault
        from services.private_files import Asset
        vault.attach(app, db)
        db.create_all()
        if drain():
            app.logger.warning('Local file cleanup pending. Close locked files and restart.')
        seed_initial_data(app)
        if vault.active:
            vault.checkpoint(vault.active)


def seed_initial_data(app):
    """Seeds default admin user and demo watchlist records if missing."""
    from models.user import User
    from models.watchlist_record import WatchlistRecord

    # Admin User
    admin = User.query.filter_by(username=Config.DEFAULT_ADMIN_USER).first()
    if not admin:
        password = app.config['DEFAULT_ADMIN_PASSWORD']
        if not app.config['DEMO_MODE']:
            if not password and sys.stdin and sys.stdin.isatty():
                print("Create the local VeriShield administrator password (12+ characters).")
                password = getpass("New password: ")
                if password != getpass("Confirm password: "):
                    raise RuntimeError("Passwords differ. Run setup again.")
            if not password or len(password) < 12:
                raise RuntimeError("Set LIVE_ADMIN_PASSWORD to at least 12 characters for the first run.")
        admin = User(
            username=Config.DEFAULT_ADMIN_USER,
            email=Config.DEFAULT_ADMIN_EMAIL,
            password_hash=generate_password_hash(password),
            role='admin'
        )
        db.session.add(admin)

    if not app.config['DEMO_MODE']:
        db.session.commit()
        return

    # Demo Watchlist Records
    demo_watchlist = [
        {
            'document_number': 'WL99887766',
            'entity_name': 'DEMO SUSPECT ALPHA',
            'nationality': 'UTOPIA',
            'reason': 'Demo flag: Simulated Stolen Document Notice #404',
            'status': 'ACTIVE',
            'risk_category': 'CRITICAL'
        },
        {
            'document_number': 'X76543219',
            'entity_name': 'DEMO SUSPECT BRAVO',
            'nationality': 'SAMPLELAND',
            'reason': 'Demo flag: Simulated Impersonation Watchlist Notice',
            'status': 'ACTIVE',
            'risk_category': 'HIGH'
        },
        {
            'document_number': 'P12345678',
            'entity_name': 'DEMO SUSPECT CHARLIE',
            'nationality': 'DEMOSTATE',
            'reason': 'Demo flag: Simulated Expired Travel Restriction Notice',
            'status': 'ACTIVE',
            'risk_category': 'MEDIUM'
        }
    ]

    for item in demo_watchlist:
        existing = WatchlistRecord.query.filter_by(document_number=item['document_number']).first()
        if not existing:
            rec = WatchlistRecord(**item)
            db.session.add(rec)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()


def get_db_diagnostics():
    """Returns current active database engine status and table counts."""
    try:
        engine_name = db.engine.name.upper()
        db.session.execute(text('SELECT 1'))
        from models.user import User
        from models.screening import Screening
        from models.document import Document
        from models.watchlist_record import WatchlistRecord

        user_count = User.query.count()
        doc_count = Document.query.count()
        screening_count = Screening.query.count()
        watchlist_count = WatchlistRecord.query.count()
        return {
            'status': 'Connected',
            'engine': engine_name,
            'user_count': user_count,
            'doc_count': doc_count,
            'screening_count': screening_count,
            'watchlist_count': watchlist_count
        }
    except Exception as e:
        return {
            'status': f'Error: {str(e)}',
            'engine': 'Unavailable',
            'user_count': 0,
            'doc_count': 0,
            'screening_count': 0,
            'watchlist_count': 0
        }
