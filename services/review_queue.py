"""Shared queue filters for the list, case links and forward navigation."""
from datetime import timedelta

from sqlalchemy import and_, case, func, or_

import clock_utc
from models.screening import Screening
from models.user import User
from services.assignments import Assignment, OPEN

SIZE = 12
OWNERS = ("all", "mine", "free", "taken")
VIEWS = ("all", "pending", "manual", "aged")


def options(args):
    """Carry only bounded list controls. Never accept a redirect URL."""
    owner = args.get("owner")
    view = args.get("view")
    return dict(
        owner=owner if owner in OWNERS else "all",
        view=view if view in VIEWS else "all",
        sort="newest" if args.get("sort") == "newest" else "oldest",
        page=max(1, min(args.get("page", 1, type=int), 2**31 - 1)),
    )


def context(args):
    return dict(from_queue=1, **options(args)) if args.get("from_queue") == "1" else {}


class ReviewQueue:
    def __init__(self, params, user_id):
        self.now = clock_utc.utc_now()
        self.params = params
        self.user_id = user_id
        self.newest = params["sort"] == "newest"
        self.order = (Screening.created_at, Screening.id)
        if self.newest:
            self.order = tuple(column.desc() for column in self.order)
        self.opened = Screening.query.outerjoin(
            Assignment, Assignment.screening_id == Screening.id
        ).filter(Screening.status.in_(OPEN))
        scopes = {
            "mine": Assignment.owner_id == user_id,
            "free": Assignment.owner_id.is_(None),
            "taken": Assignment.owner_id.isnot(None),
        }
        if params["owner"] != "all":
            self.opened = self.opened.filter(scopes[params["owner"]])
        self.filters = {
            "pending": Screening.status == OPEN[0],
            "manual": Screening.status == OPEN[1],
            "aged": Screening.created_at <= self.now - timedelta(hours=24),
        }
        self.selected = self.opened
        if params["view"] != "all":
            self.selected = self.selected.filter(self.filters[params["view"]])

    def page_data(self):
        counts = self.opened.with_entities(
            func.count(Screening.id),
            *(func.count(case((self.filters[key], 1))) for key in VIEWS[1:])
        ).one()
        totals = dict(zip(VIEWS, counts))
        pages = max(1, (totals[self.params["view"]] + SIZE - 1) // SIZE)
        params = dict(self.params, page=min(pages, self.params["page"]))
        rows = self.selected.outerjoin(User, User.id == Assignment.owner_id).with_entities(
            Screening.id, Screening.document_type, Screening.status, Screening.created_at,
            User.username.label("owner_name"), Assignment.owner_id,
        ).order_by(*self.order).offset((params["page"] - 1) * SIZE).limit(SIZE).all()
        return dict(rows=rows, totals=totals, pages=pages, now=self.now,
                    link_args=dict(from_queue=1, **params), **params)

    def next_case(self, record):
        """Use the last case as a cursor even when it left the queue on save."""
        created = Screening.created_at
        after_time = created < record.created_at if self.newest else created > record.created_at
        after_id = Screening.id < record.id if self.newest else Screening.id > record.id
        following = self.selected.filter(
            or_(after_time, and_(created == record.created_at, after_id)),
            or_(Assignment.owner_id.is_(None), Assignment.owner_id == self.user_id),
        ).with_entities(Screening.id, created).order_by(*self.order).first()
        if not following:
            return None
        # Return to the correct page even when reviewed rows leave the current page.
        before_time = created > following.created_at if self.newest else created < following.created_at
        before_id = Screening.id > following.id if self.newest else Screening.id < following.id
        earlier = self.selected.filter(
            or_(before_time, and_(created == following.created_at, before_id))
        ).with_entities(func.count(Screening.id)).scalar()
        return following.id, 1 + earlier // SIZE
