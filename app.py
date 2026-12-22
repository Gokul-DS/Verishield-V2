import vault
import os
from datetime import datetime, timezone
from flask import Flask, render_template, redirect, url_for, session, request
from config import Config
from database import db, init_db
from models.user import User


def create_app(config_class=Config):
    """Application Factory for VeriShield."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Database & seed data
    init_db(app)
    from services.local_privacy import install
    install(app)

    # Register Blueprints
    from routes import (
        auth_bp, dashboard_bp, screening_bp, history_bp,
        report_bp, audit_bp, settings_bp, api_bp, demo_bp, info_bp
    )
    from services.access import can
    from routes.team_routes import team_bp
    app.jinja_env.globals['can'] = can
    if not app.config['DEMO_MODE']:
        app.register_blueprint(team_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(screening_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(api_bp)
    if app.config['DEMO_MODE']:
        app.register_blueprint(demo_bp)
    app.register_blueprint(info_bp)

    # Custom Jinja Template Filters
    @app.template_filter('format_dt')
    def format_dt(value):
        if not value:
            return 'Recent'
        if isinstance(value, str):
            try:
                dt = datetime.strptime(value.split('.')[0], '%Y-%m-%d %H:%M:%S')
                return dt.strftime('%Y-%m-%d %H:%M')
            except Exception:
                return value
        if hasattr(value, 'strftime'):
            return value.strftime('%Y-%m-%d %H:%M')
        return str(value)

    @app.template_filter('mask_doc')
    def mask_doc(val):
        if not val or len(val) < 4:
            return val or 'N/A'
        if len(val) <= 6:
            return val[0] + "****" + val[-1]
        return val[:2] + ("*" * (len(val) - 4)) + val[-2:]

    @app.template_filter('risk_color')
    def risk_color(risk_level):
        if risk_level == 'LOW':
            return 'success'
        elif risk_level == 'MEDIUM':
            return 'warning'
        return 'danger'

    # Global Context Processor
    @app.context_processor
    def inject_global_context():
        user = None
        if 'user_id' in session:
            user = db.session.get(User, session['user_id'])
        return {
            'app_name': Config.APP_NAME,
            'app_tagline': Config.APP_TAGLINE,
            'version': Config.VERSION,
            'current_year': datetime.now(timezone.utc).year,
            'current_time_str': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
            'is_logged_in': 'user_id' in session,
            'current_user': user,
            'private_profile': vault.active is not None,
            'demo_mode': app.config['DEMO_MODE']
        }

    # Root Route
    @app.route('/')
    def root():
        if 'user_id' in session:
            return redirect(url_for('dashboard.index'))
        return render_template('login.html')

    # Friendly Error Handlers
    @app.errorhandler(404)
    def handle_404(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(413)
    def handle_413(e):
        return render_template('errors/upload_error.html', message="Uploaded file exceeds 10 MB limit."), 413

    @app.errorhandler(500)
    def handle_500(e):
        return render_template('errors/500.html'), 500

    return app


if __name__ == '__main__' and not Config.DEMO_MODE:
    raise SystemExit('Use desktop.py or Start-VeriShield.bat to open a private workspace.')

app = create_app()

if __name__ == '__main__':
    if app.config['DEMO_MODE']:
        from services.demo_generator import generate_all_demo_scenarios
        generate_all_demo_scenarios()
        print("Demo credentials: admin / admin123")
    else:
        print("Live screening with local PP-OCRv6 inference.")
    print("Open http://127.0.0.1:5000/")
    if os.environ.get('VERISHIELD_OPEN_BROWSER') == '1':
        import webbrowser
        from werkzeug.serving import make_server

        with make_server('127.0.0.1', 5000, app, threaded=True) as server:
            webbrowser.open('http://127.0.0.1:5000/')
            server.serve_forever()
    else:
        app.run(debug=False, host='127.0.0.1', port=5000)
