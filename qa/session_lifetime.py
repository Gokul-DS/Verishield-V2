"""Exercise the real inactivity timer with isolated Flask clients and a scratch profile.

Run from the repository root. This intentionally takes the configured 15 minutes.
No document processing, external calls or clock substitution are needed.
"""
import os
from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vault


def login(app):
    client = app.test_client()
    client.get("/login")
    with client.session_transaction() as state:
        token = state["_csrf"]
    result = client.post("/login", data={
        "_csrf": token, "username": "sessiontest",
        "password": os.environ["LIVE_ADMIN_PASSWORD"],
    })
    assert result.status_code == 302
    assert client.get("/dashboard").status_code == 200
    return client


def exercise(app):
    limit = app.config["IDLE_SECONDS"]
    assert limit == 900
    idle = login(app)
    with idle.session_transaction() as state:
        old_token = state["_csrf"]
    started = monotonic()
    active = login(app)
    checks = 0
    while monotonic() - started < limit + 3:
        response = active.get("/review-queue")
        assert response.status_code == 200
        assert "no-store" in response.headers["Cache-Control"]
        # Static assets must not extend an idle login.
        assert idle.get("/static/css/desk.css").status_code == 200
        checks += 1
        elapsed = monotonic() - started
        print(f"Active check {checks}, {elapsed:.1f} s", flush=True)
        sleep(max(0, min(30, limit + 3 - elapsed)))
    assert idle.get("/api/history").status_code == 401
    denied = idle.post("/history/delete/1", data={"_csrf": old_token})
    assert denied.status_code == 403
    assert "/login" in idle.get("/review-queue").location
    assert active.get("/api/history").status_code == 200
    assert active.get("/review-queue").status_code == 200
    print(f"PASS idle expired and active retained at {monotonic() - started:.1f} seconds")


def run():
    if not __debug__:
        raise RuntimeError("This check requires assertions.")
    with TemporaryDirectory() as temp, vault.profile(
        Path(temp) / "profiles", "sessiontest", token_urlsafe(22), True
    ):
        os.environ.update(DEMO_MODE="false", VERISHIELD_DATA_DIR=temp,
                          DEFAULT_ADMIN_USER="sessiontest", LIVE_ADMIN_PASSWORD=token_urlsafe(20),
                          LIVE_DATABASE_URL="sqlite:///:memory:")
        from app import app
        exercise(app)


if __name__ == "__main__":
    run()
