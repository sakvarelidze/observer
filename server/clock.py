"""UTC time in the form the database stores: naive datetimes (no tzinfo) in UTC.

Replaces datetime.utcnow()/utcfromtimestamp(), which Python deprecates.
"""
import datetime


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def utcfromtimestamp(ts: float) -> datetime.datetime:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).replace(tzinfo=None)
