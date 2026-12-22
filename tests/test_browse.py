"""Regression coverage for history and local audit searches."""
from datetime import datetime
from html.parser import HTMLParser

import pytest

from database import db
from models.audit_log import AuditLog
from models.screening import Screening
from test_live_screening import live, provision
from test_queue import seed


class Targets(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.methods = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.methods.append(attrs.get("method", "get").lower())
        for key in ("action", "href", "src", "formaction"):
            if attrs.get(key):
                self.urls.append(attrs[key])


@pytest.fixture
def records(live, monkeypatch):
    seed(monkeypatch, [("Pending Review", 10)] * 25)
    first = db.session.get(Screening, 101)
    first.full_name = "Private Applicant 50%_A"
    first.document_number = "R-000102"
    first.created_at = datetime(2026, 12, 21, 23, 59, 59, 999999)
    db.session.get(Screening, 102).created_at = datetime(2026, 12, 22)
    for index in range(25):
        db.session.add(AuditLog(
            action="Review assigned", username="review_team",
            screening_id=101 if index % 2 else 102,
            timestamp=datetime(2026, 12, 21, 23, 59, 59, 999999),
            details=f"Practice Event {index}.",
        ))
    db.session.commit()
    return live


@pytest.mark.parametrize("url,term", [("/history", "Applicant"), ("/audit", "Practice Event")])
def test_search_and_paging_do_not_emit_term_in_links(records, url, term):
    response = records.post(url, data={"search": term})
    assert response.status_code == 200
    parsed = Targets(response.text)
    assert parsed.methods and set(parsed.methods) == {"post"}
    assert not any("search=" in link or term in link for link in parsed.urls)
    assert "Next →" in response.text
    assert 'name="search" value="' + term + '"' in response.text
    assert "no-store" in response.headers["Cache-Control"]
    with records.session_transaction() as session:
        assert term not in str(dict(session))
    next_page = records.post(url, data={"search": term, "page": "2"})
    assert next_page.status_code == 200 and "Page 2 of" in next_page.text
    assert "Previous" in next_page.text


def test_exact_id_literal_symbols_and_large_ids(records):
    data = records.post("/history", data={"search": "#000102"}).text
    assert "#000102" in data and "#000101" not in data
    for symbol in ("%", "_", "50%_a"):
        page = records.post("/history", data={"search": symbol}).text
        assert "#000101" in page and "#000102" not in page
    for term in ("5" * 160, "²", "ゼロ", "10/20"):
        assert records.post("/history", data={"search": term}).status_code == 200
    assert records.post("/history", data={"search": "x"*201}).status_code == 400
    assert records.post("/audit", data={"case_id": "9"*30}).status_code == 400


def test_dates_exact_midnight_and_combined_filters(records):
    bounds = {"start": "2026-12-21", "end": "2026-12-21"}
    first = records.post("/history", data=bounds).text
    assert "#000101" in first and "#000102" not in first
    next_day = records.post("/history", data={"start": "2026-12-22", "search": "#102"}).text
    assert "#000102" in next_day
    filtered = records.post("/audit", data={
        **bounds, "action": "Review assigned", "case_id": "#101", "search": "review_team"
    }).text
    assert "of 12" in filtered
    assert "#000101" in filtered and "#000102" not in filtered
    assert "Review assigned" in filtered and "Immutable" not in filtered
    assert "Unavailable" in filtered
    assert "No events match" in records.post("/audit", data={"search": "%"}).text


@pytest.mark.parametrize("url", ["/history", "/audit"])
def test_invalid_dates_and_stale_page(records, url):
    for data in [{"start": "2026-02-29"}, {"start": "2026-12-29", "end": "2026-12-28"},
                 {"end": "2026-13-99"}]:
        response = records.post(url, data=data)
        assert response.status_code == 400
        assert 'role="alert"' in response.text and "<tbody>" not in response.text
    response = records.post(url, data={"page": "9"*35, "end": "9999-12-31"})
    assert response.status_code == 200 and "Previous" in response.text
    assert records.post(url, headers={}).status_code == 403


def test_operator_history_only(records):
    operator, _, _ = provision(records, "operator")
    assert operator.get("/history").status_code == 200
    assert operator.post("/history", data={"search": "#101"}).status_code == 200
    assert operator.post("/audit", data={"case_id": "101"}).status_code == 403
