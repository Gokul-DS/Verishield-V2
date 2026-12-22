from functools import wraps

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from models.user import User
from services.access import authorized_user
from services.audit_service import log_action
from services.local_privacy import remaining_seconds, revoke, sign_in

auth_bp = Blueprint("auth", __name__)


def login_required(f):
    """Enforces active user session on protected routes."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the VeriShield platform.", "warning")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)

    return decorated_function


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """User authentication with hashed password verification."""
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Please enter both username/email and password.", "danger")
            return render_template("login.html")

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier)
        ).first()

        if (
            user
            and user.check_password(password)
            and (current_app.config["DEMO_MODE"] or authorized_user(user))
        ):
            sign_in(user)
            session["user_id"] = user.id
            session["username"] = user.username
            session["role"] = user.role
            log_action(
                "Login",
                user_id=user.id,
                username=user.username,
                details=f"User '{user.username}' logged in successfully.",
            )
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(url_for("dashboard.index"))
        else:
            flash("Invalid username or password.", "danger")

    return render_template("login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clears user session and logs out."""
    username = session.get("username", "Unknown")
    user_id = session.get("user_id")
    if user_id:
        log_action(
            "Logout",
            user_id=user_id,
            username=username,
            details=f"User '{username}' logged out.",
        )
    revoke()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("auth.login"))


def _session_response(extend=False):
    if not session.get("view_key") or current_app.config["DEMO_MODE"]:
        return {"remaining": 0}, 401
    if request.headers.get("X-Workspace-View") != session["view_key"]:
        return {"remaining": 0}, 409
    seconds = remaining_seconds(extend=extend)
    return {"remaining": seconds, "warning": min(60, current_app.config["IDLE_SECONDS"] // 2)}, 200 if seconds else 401


@auth_bp.get("/session/state")
def session_state():
    return _session_response()


@auth_bp.post("/session/continue")
def continue_session():
    return _session_response(extend=True)
