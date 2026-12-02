from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    """Return the current IST time as a naive datetime."""
    return datetime.now(IST).replace(tzinfo=None)


def to_naive_ist(dt: datetime) -> datetime:
    """Convert an aware datetime to naive IST, or return naive datetimes as-is."""
    if dt.tzinfo is not None:
        return dt.astimezone(IST).replace(tzinfo=None)
    return dt
