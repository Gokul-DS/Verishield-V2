"""Case-to-case movement must reflect fresh state and never save a different case."""
from urllib.parse import parse_qs, urlsplit

import pytest

from database import db
from models.screening import Screening
from test_queue import seed
from test_assignments import assign, desk, live, provision, read


def advance(client, case, query="", status="Reviewed", token=None):
    if token is None:
        token = read(client, case)["revision"]
    response = client.post(
        f"/result/{case}/review?from_queue=1&{query}",
        data={"review_status": status, "revision": token, "after": "next"},
    )
    assert response.status_code in (302, 303)
    url = urlsplit(response.location)
    assert not url.netloc
    return url.path, parse_qs(url.query)


@pytest.mark.parametrize("sort,first,following", [("oldest", 101, 103), ("newest", 103, 101)])
def test_tie_break_and_filters(auth_client, monkeypatch, sort, first, following):
    seed(monkeypatch, [("Pending Review", 40), ("Requires Manual Verification", 40),
                       ("Pending Review", 40), ("Reviewed", 50)])
    path, query = advance(auth_client, first, f"view=pending&owner=free&sort={sort}")
    assert path == f"/result/{following}"
    assert query["view"] == ["pending"] and query["owner"] == ["free"]
    assert query["sort"] == [sort]
    assert db.session.get(Screening, following).reviewed_at is None
    path, _ = advance(auth_client, following, f"view=pending&sort={sort}")
    assert path == "/review-queue"


def test_page_recomputed_on_close(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 10)] * 15)
    path, args = advance(auth_client, 112)
    assert path == "/result/113" and args["page"] == ["1"]
    path, args = advance(auth_client, 113, status="Pending Review")
    assert path == "/result/114" and args["page"] == ["2"]


def test_new_owner_and_stale_tab(desk):
    member, _, _ = provision(desk, "reviewer")
    former = read(desk)["revision"]
    assign(member)
    path, _ = advance(desk, 101, token=former)
    assert path == "/result/101"
    assert db.session.get(Screening, 101).reviewed_at is None
    assign(member, "release")
    assign(member, case=102)
    path, _ = advance(desk, 101)
    assert path == "/review-queue"
    assert db.session.get(Screening, 102).reviewed_at is None


def test_no_wrap_no_foreign_redirect(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 42)])
    path, params = advance(auth_client, 101, "sort=bad&owner=bad&view=bad&next=https://example.invalid")
    assert path == "/review-queue"
    assert params == {"view": ["all"], "owner": ["all"], "page": ["1"], "sort": ["oldest"]}


def test_aged_and_manual_only(auth_client, monkeypatch):
    seed(monkeypatch, [("Pending Review", 1441), ("Requires Manual Verification", 1440),
                       ("Requires Manual Verification", 1439)])
    assert advance(auth_client, 101, "view=aged")[0] == "/result/102"
    assert advance(auth_client, 102, "view=aged")[0] == "/review-queue"
    assert db.session.get(Screening, 103).reviewed_at is None
