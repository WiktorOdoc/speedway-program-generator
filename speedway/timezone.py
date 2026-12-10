"""Central European time, so that no time zone package has to be installed.

Python has no time zone data of its own on Windows.
"""
from datetime import datetime, timedelta


def _last_sunday_1am(year: int, month: int) -> datetime:
    """When EU clocks change, in UTC. Only for months with 31 days."""
    last_day = datetime(year, month, 31, 1)
    return last_day - timedelta(days=(last_day.weekday() + 1) % 7)


def central_european_time(timestamp: float) -> datetime:
    """Local time in Poland for a Unix timestamp in seconds."""
    utc = datetime(1970, 1, 1) + timedelta(seconds=timestamp)
    summer = _last_sunday_1am(utc.year, 3) <= utc < _last_sunday_1am(utc.year, 10)
    return utc + timedelta(hours=2 if summer else 1)
