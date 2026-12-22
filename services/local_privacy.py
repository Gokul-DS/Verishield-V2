"""Local workspace sessions, request verification and access checks."""

from collections import deque
from secrets import compare_digest, token_urlsafe
from threading import RLock
from time import monotonic

from flask import abort, current_app, request, session

from database import db
from models.user import User
from services.access import authorized_user, can


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = token_urlsafe(32)
    return session["_csrf"]


def sign_in(user):
    session.clear()
    session["sid"] = token_urlsafe(32)
    # The public view marker detects an account change in a different tab.
    # It is separate from both the server session ID and form token.
    session["view_key"] = token_urlsafe(16)
    state = current_app.extensions["workstation"]
    with state["lock"]:
        state["sessions"][session["sid"]] = (user.id, monotonic())
        state["failures"].clear()


def revoke(all_sessions=False):
    state = current_app.extensions["workstation"]
    with state["lock"]:
        if all_sessions:
            state["sessions"].clear()
        else:
            state["sessions"].pop(session.get("sid"), None)
    session.clear()


def install(app):
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_NAME="vs_demo" if app.config["DEMO_MODE"] else "vs_local",
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
        IDLE_SECONDS=900,
    )
    app.jinja_env.globals["csrf_token"] = csrf_token
    state = app.extensions["workstation"] = {
        "sessions": {},
        "failures": deque(maxlen=5),
        "lock": RLock(),
    }

    @app.before_request
    def check_session():
        if request.endpoint == "static" or app.config["DEMO_MODE"]:
            return
        now = monotonic()
        with state["lock"]:
            active = state["sessions"]
            for sid, (_, last) in list(active.items()):
                if now - last >= app.config["IDLE_SECONDS"]:
                    del active[sid]
            if "user_id" in session:
                sid = session.get("sid")
                user = db.session.get(User, session["user_id"])
                if (
                    not authorized_user(user)
                    or user.role != session.get("role")
                    or active.get(sid, (None,))[0] != user.id
                ):
                    session.clear()
                else:
                    if request.endpoint and not can(request.endpoint):
                        abort(
                            403, "This action is unavailable for your workspace role."
                        )
                    # Timers check remaining time without keeping an idle login alive.
                    # The explicit continue endpoint updates only after CSRF validation.
                    if request.endpoint not in ("auth.session_state", "auth.continue_session"):
                        active[sid] = (user.id, now)
            if request.endpoint == "auth.login" and request.method == "POST":
                attempts = state["failures"]
                while attempts and now - attempts[0] >= 60:
                    attempts.popleft()
                if len(attempts) >= 5:
                    return (
                        "Too many attempts. Wait one minute and try again.",
                        429,
                        {"Retry-After": "60"},
                    )
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            supplied = request.headers.get("X-CSRF-Token") or request.form.get(
                "_csrf", ""
            )
            expected = session.get("_csrf")
            if not expected or not compare_digest(expected.encode(), supplied.encode()):
                abort(
                    403,
                    "Session expired or invalid form. Reload the page and try again.",
                )
            if request.endpoint == "auth.login":
                with state["lock"]:
                    state["failures"].append(now)

    @app.after_request
    def private_response(response):
        response.headers.update(
            {
                "Cache-Control": "private, no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'",
            }
        )
        return response


def revoke_user(user_id):
    state = current_app.extensions["workstation"]
    with state["lock"]:
        for sid, (owner, _) in list(state["sessions"].items()):
            if owner == user_id:
                del state["sessions"][sid]


def remaining_seconds(*, extend=False):
    from math import ceil

    if current_app.config["DEMO_MODE"] or "user_id" not in session:
        return 0
    state = current_app.extensions["workstation"]
    sid = session.get("sid")
    with state["lock"]:
        record = state["sessions"].get(sid)
        if not record or record[0] != session["user_id"]:
            return 0
        now = monotonic()
        limit = current_app.config["IDLE_SECONDS"]
        remaining = limit - (now - record[1])
        if remaining <= 0:
            state["sessions"].pop(sid, None)
            return 0
        if extend:
            state["sessions"][sid] = (record[0], now)
            return limit
        return ceil(remaining)
