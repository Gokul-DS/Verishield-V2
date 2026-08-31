from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import check_password_hash
from database import db
from models.user import User
from services.audit_service import log_action

auth_bp = Blueprint('auth', __name__)


def login_required(f):
    """Enforces active user session on protected routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access the VeriShield platform.', 'warning')
            return redirect(url_for('auth.login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User authentication with hashed password verification."""
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        identifier = (request.form.get('username') or '').strip()
        password = request.form.get('password', '')

        if not identifier or not password:
            flash('Please enter both username/email and password.', 'danger')
            return render_template('login.html')

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier)
        ).first()

        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            log_action('Login', user_id=user.id, username=user.username, details=f"User '{user.username}' logged in successfully.")
            flash(f"Welcome back, {user.username}!", 'success')
            next_url = request.args.get('next')
            return redirect(next_url if next_url else url_for('dashboard.index'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    """Clears user session and logs out."""
    username = session.get('username', 'Unknown')
    user_id = session.get('user_id')
    if user_id:
        log_action('Logout', user_id=user_id, username=username, details=f"User '{username}' logged out.")
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))
