"""Compare database results to a deterministic in-memory workload, including date ties."""
from datetime import timedelta
from itertools import product
from types import SimpleNamespace

import clock_utc
from database import db
from models.screening import Screening
from services.assignments import Assignment
from services.review_queue import ReviewQueue
from test_live_screening import live, provision
from test_queue import NOW, seed


def test_workload_matrix(live, monkeypatch):
    _, reviewer, _ = provision(live, "reviewer")
    with live.session_transaction() as state:
        uid = state["user_id"]
    values = [
        SimpleNamespace(id=101 + i, status=status, owner=owner,
                        created_at=NOW - timedelta(minutes=age))
        for i, (status, owner, age, _) in enumerate(product(
            ("Pending Review", "Requires Manual Verification", "Reviewed", "Cleared After Review"),
            (None, uid, reviewer),
            (-1, 0, 30, 1439, 1440, 1441, 2880, 10080),
            range(5),
        ))
    ]
    assert len(values) == 480
    seed(monkeypatch, [(row.status, (NOW-row.created_at).total_seconds()/60) for row in values])
    for row in values:
        if row.owner and row.status in ("Pending Review", "Requires Manual Verification"):
            db.session.add(Assignment(screening_id=row.id, owner_id=row.owner,
                                      version=str(row.id), claimed_at=NOW))
    db.session.commit()
    assert clock_utc.utc_now() == NOW
    for owner, view, sort in product(
        ("all", "mine", "free", "taken"), ("all", "pending", "manual", "aged"),
        ("oldest", "newest")
    ):
        open_rows = [row for row in values if row.status in ("Pending Review", "Requires Manual Verification")]
        if owner == "mine":
            open_rows = [r for r in open_rows if r.owner == uid]
        elif owner == "free":
            open_rows = [r for r in open_rows if r.owner is None]
        elif owner == "taken":
            open_rows = [r for r in open_rows if r.owner is not None]
        groups = {
            "all": open_rows,
            "pending": [r for r in open_rows if r.status == "Pending Review"],
            "manual": [r for r in open_rows if r.status == "Requires Manual Verification"],
            "aged": [r for r in open_rows if NOW - r.created_at >= timedelta(hours=24)],
        }
        expected = sorted(groups[view], key=lambda row: (row.created_at, row.id), reverse=sort == "newest")
        ids = []
        for page in range(1, 2 + (len(expected)-1)//12):
            query = ReviewQueue(dict(owner=owner, view=view, sort=sort, page=page), uid)
            output = query.page_data()
            assert output["totals"] == {key: len(rows) for key, rows in groups.items()}
            assert output["pages"] == (len(expected)+11)//12
            ids.extend(row.id for row in output["rows"])
            cursor = (page - 1) * 12
            following = next(((row.id, index//12+1) for index, row in enumerate(expected)
                              if index > cursor and row.owner in (None, uid)), None)
            assert query.next_case(db.session.get(Screening, expected[cursor].id)) == following
        assert ids == [row.id for row in expected]
