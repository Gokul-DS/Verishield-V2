from routes.auth_routes import auth_bp
from routes.dashboard_routes import dashboard_bp
from routes.screening_routes import screening_bp
from routes.history_routes import history_bp
from routes.report_routes import report_bp
from routes.audit_routes import audit_bp
from routes.settings_routes import settings_bp
from routes.api_routes import api_bp
from routes.demo_routes import demo_bp
from routes.info_routes import info_bp

__all__ = [
    'auth_bp',
    'dashboard_bp',
    'screening_bp',
    'history_bp',
    'report_bp',
    'audit_bp',
    'settings_bp',
    'api_bp',
    'demo_bp',
    'info_bp'
]
