from datetime import datetime, timezone


def utc_now():
    """Keep existing SQLite timestamps as naive UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
