"""The status endpoint must never act as an automatic keepalive."""
from services import local_privacy
from test_live_screening import live, provision
from test_queue import seed


def headers(client):
    with client.session_transaction() as state:
        return {"X-Workspace-View": state["view_key"], "X-CSRF-Token": state["_csrf"]}


def start_clock(client, monkeypatch):
    state = client.application.extensions["workstation"]
    with client.session_transaction() as cookie:
        state["sessions"][cookie["sid"]] = (cookie["user_id"], 1000.0)
    clock = [1000.0]
    monkeypatch.setattr(local_privacy, "monotonic", lambda: clock[0])
    return clock


def test_passive_state_never_extends(live, monkeypatch):
    h = headers(live)
    clock = start_clock(live, monkeypatch)
    start = clock[0]
    for seconds in (870, 840, 60, 30, 1):
        clock[0] = start + 900 - seconds
        response = live.get("/session/state", headers=h)
        assert response.status_code == 200
        assert response.json == {"remaining": seconds, "warning": 60}
        assert "no-store" in response.headers["Cache-Control"]
    clock[0] += 1
    assert live.get("/session/state", headers=h).status_code == 401
    assert live.get("/api/history").status_code == 401
    assert live.post("/session/continue", headers=h).status_code == 403


def test_only_explicit_continue_preserves_session(live, monkeypatch):
    h = headers(live)
    clock = start_clock(live, monkeypatch)
    clock[0] += 875
    assert live.post("/session/continue", headers={"X-Workspace-View": h["X-Workspace-View"]}).status_code == 403
    assert live.get("/session/state", headers=h).json["remaining"] == 25
    assert live.post("/session/continue", headers=h).json["remaining"] == 900
    clock[0] += 100
    assert live.get("/session/state", headers=h).json["remaining"] == 800


def test_old_page_cannot_extend_a_different_login(live, monkeypatch):
    h = headers(live)
    clock = start_clock(live, monkeypatch)
    clock[0] += 845
    wrong = dict(h, **{"X-Workspace-View": "earlier-view"})
    assert live.get("/session/state", headers=wrong).status_code == 409
    assert live.post("/session/continue", headers=wrong).status_code == 409
    assert live.get("/session/state", headers=h).json["remaining"] == 55


def test_revocation_stops_state(live):
    reviewer, uid, _ = provision(live, "reviewer")
    h = headers(reviewer)
    assert reviewer.get("/session/state", headers=h).status_code == 200
    live.post("/team", data={"action": "disable", "uid": uid})
    assert reviewer.get("/session/state", headers=h).status_code == 401
    assert reviewer.get("/review-queue").status_code == 302


def test_report_and_results_have_session_monitor(live, monkeypatch):
    seed(monkeypatch, [("Pending Review", 10)])
    with live.session_transaction() as cookie:
        sid = cookie["sid"]
    for path in ("/report/101", "/report/101?mode=summary", "/result/101", "/audit", "/history"):
        html = live.get(path).text
        assert 'id="idle-warning"' in html and '/static/js/session.js' in html
        assert sid not in html


def test_demo_has_no_monitor(auth_client):
    assert "idle-warning" not in auth_client.get("/dashboard").text
    assert auth_client.get("/session/state").status_code == 401
