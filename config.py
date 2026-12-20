import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(os.path.join(BASE_DIR, '.env'))


class Config:
    """VeriShield Global Configuration Class"""
    APP_NAME = os.environ.get('APP_NAME', 'VeriShield')
    APP_TAGLINE = os.environ.get('APP_TAGLINE', 'Screen smarter. Verify with confidence.')
    VERSION = '2.1.0-local'

    BASE_DIR = BASE_DIR
    DEMO_MODE = os.environ.get('DEMO_MODE', 'false').lower() in ('true', '1', 't')
    LIVE_ROOT = Path(os.environ.get('VERISHIELD_DATA_DIR', Path.home() / '.verishield')).resolve()
    DATA_ROOT = BASE_DIR if DEMO_MODE else LIVE_ROOT
    OCR_ENGINE = 'Tesseract' if DEMO_MODE else 'PP-OCRv6 (ONNX CPU)'
    UPLOAD_FOLDER = os.path.join(DATA_ROOT, 'uploads')
    PROCESSED_FOLDER = os.path.join(DATA_ROOT, 'processed')
    REPORTS_FOLDER = os.path.join(DATA_ROOT, 'reports')
    DEMO_DATA_FOLDER = os.path.join(BASE_DIR, 'demo_data')

    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    WTF_CSRF_ENABLED = False
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_UPLOAD_SIZE', 10 * 1024 * 1024))
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
    ALLOWED_MIME_TYPES = {
        'image/png', 'image/jpeg', 'image/pjpeg', 'image/jpg',
        'application/pdf', 'application/x-pdf'
    }

    DOCUMENT_RETENTION_DAYS = int(os.environ.get('DOCUMENT_RETENTION_DAYS', 30))

    if DEMO_MODE:
        DATABASE_URL = os.environ.get('DATABASE_URL', f"sqlite:///{BASE_DIR / 'verishield.db'}")
    else:
        # Never reuse a checkout's seeded demo database for real scans.
        DATABASE_URL = os.environ.get('LIVE_DATABASE_URL', f"sqlite:///{LIVE_ROOT / 'live.db'}")
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 3600,
        'pool_pre_ping': True
    } if 'sqlite' not in DATABASE_URL.lower() else {}

    TESSERACT_PATH = os.environ.get('TESSERACT_PATH', r'C:\Program Files\Tesseract-OCR\tesseract.exe')
    OCR_CONFIDENCE_THRESHOLD = float(os.environ.get('OCR_CONFIDENCE_THRESHOLD', 40.0 if DEMO_MODE else 75.0))

    # Configurable Risk Weights
    RISK_WEIGHT_EXPIRED_DOC = int(os.environ.get('RISK_WEIGHT_EXPIRED_DOC', 25))
    RISK_WEIGHT_REQUIRED_MISSING = int(os.environ.get('RISK_WEIGHT_REQUIRED_MISSING', 10))
    RISK_WEIGHT_OCR_MRZ_MISMATCH = int(os.environ.get('RISK_WEIGHT_OCR_MRZ_MISMATCH', 20))
    RISK_WEIGHT_TAMPERING = int(os.environ.get('RISK_WEIGHT_TAMPERING', 20))
    RISK_WEIGHT_PHOTO_CONCERN = int(os.environ.get('RISK_WEIGHT_PHOTO_CONCERN', 15))
    RISK_WEIGHT_MRZ_CHECKSUM_FAIL = int(os.environ.get('RISK_WEIGHT_MRZ_CHECKSUM_FAIL', 15))
    RISK_WEIGHT_DUPLICATE_RECORD = int(os.environ.get('RISK_WEIGHT_DUPLICATE_RECORD', 15))
    RISK_WEIGHT_WATCHLIST_MATCH = int(os.environ.get('RISK_WEIGHT_WATCHLIST_MATCH', 30))
    RISK_WEIGHT_FACE_MISMATCH = int(os.environ.get('RISK_WEIGHT_FACE_MISMATCH', 20))
    RISK_WEIGHT_LOW_IMAGE_QUALITY = int(os.environ.get('RISK_WEIGHT_LOW_IMAGE_QUALITY', 10))

    RISK_THRESHOLD_LOW = int(os.environ.get('RISK_THRESHOLD_LOW', 30))
    RISK_THRESHOLD_MEDIUM = int(os.environ.get('RISK_THRESHOLD_MEDIUM', 60))

    DEFAULT_ADMIN_USER = os.environ.get('DEFAULT_ADMIN_USER', 'admin')
    DEFAULT_ADMIN_EMAIL = os.environ.get('DEFAULT_ADMIN_EMAIL', 'admin@verishield.local')
    DEFAULT_ADMIN_PASSWORD = 'admin123' if DEMO_MODE else os.environ.get('LIVE_ADMIN_PASSWORD')


for p in [Config.UPLOAD_FOLDER, Config.PROCESSED_FOLDER, Config.REPORTS_FOLDER]:
    os.makedirs(p, exist_ok=True)
