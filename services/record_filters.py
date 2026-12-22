"""Shared, request-scoped controls for history and local audit searches."""
from datetime import date, datetime, time
import re

from flask import request
from sqlalchemy import or_


class FilterError(ValueError):
    """A form error safe to display without echoing invalid input."""


def inputs():
    # Keep existing links usable. New searches and page changes use the POST body.
    return request.form if request.method == "POST" else request.args


def literal_search(columns, term):
    """Treat SQL wildcard characters as ordinary search text."""
    if len(term) > 200 or "\x00" in term:
        raise FilterError("Enter up to 200 characters of search text.")
    return or_(*(column.icontains(term, autoescape=True) for column in columns))


def record_id(value):
    value = value.strip().removeprefix("#")
    if not re.fullmatch(r"[0-9]{1,32}", value):
        return None
    number = int(value)
    return number if 0 < number <= 2**63 - 1 else None


def date_bound(value, label):
    if not value:
        return None
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError as exc:
        raise FilterError(f"Enter a valid {label} date.") from exc


def date_range(query, column, filters):
    start = date_bound(filters.get("start"), "start")
    end = date_bound(filters.get("end"), "end")
    if start and end and end < start:
        raise FilterError("The end date must be on or after the start date.")
    if start:
        query = query.filter(column >= datetime.combine(start, time.min))
    if end:
        query = query.filter(column <= datetime.combine(end, time.max))
    return query


def page_of(query, data, size):
    page = max(1, data.get("page", 1, type=int))
    if page > 1:
        # Clamp out-of-range and stale page links after records are removed.
        last = (query.order_by(None).count() + size - 1) // size
        page = min(page, max(1, last))
    return query.paginate(page=page, per_page=size, error_out=False)
