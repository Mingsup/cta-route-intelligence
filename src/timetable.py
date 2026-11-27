from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable

TIME_FORMATS = ("%H:%M", "%I:%M %p", "%Y-%m-%d %H:%M:%S")


def parse_time(value: str | datetime) -> datetime:
    """Parse a supported time value using a neutral anchor date."""
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in TIME_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed if "%Y" in fmt else parsed.replace(year=2000, month=1, day=1)
        except ValueError:
            pass
    raise ValueError(f"Invalid time '{value}'. Use HH:MM or h:mm AM/PM.")


def normalize_departures(values: Iterable[str | datetime]) -> list[datetime]:
    """Return chronologically ordered departures, rolling times over midnight."""
    raw = list(values)
    if not raw:
        raise ValueError("Timetable must contain at least one departure.")
    result: list[datetime] = []
    for value in raw:
        current = parse_time(value)
        if result:
            while current < result[-1]:
                current += timedelta(days=1)
            if current == result[-1]:
                raise ValueError("Timetable departures must be unique and chronological.")
        result.append(current)
    return result


def headways(values: Iterable[str | datetime]) -> list[float]:
    departures = normalize_departures(values)
    return [(b - a).total_seconds() / 60 for a, b in zip(departures, departures[1:])]


def replace_departure(values: Iterable[str | datetime], index: int, new_time: str | datetime) -> list[datetime]:
    departures = normalize_departures(values)
    if not 0 <= index < len(departures):
        raise IndexError("Selected departure does not exist.")
    candidate = parse_time(new_time)
    candidate = candidate.replace(year=departures[index].year, month=departures[index].month, day=departures[index].day)
    while index > 0 and candidate <= departures[index - 1]:
        candidate += timedelta(days=1)
    if index < len(departures) - 1 and candidate >= departures[index + 1]:
        raise ValueError("Proposed departure must remain between surrounding departures.")
    departures[index] = candidate
    return departures

