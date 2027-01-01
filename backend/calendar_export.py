"""A trip as a calendar file (iCalendar, RFC 5545).

One all-day event for each day: the plan gives parts of the day, not hours,
and made-up hours would fill people's calendars with false appointments.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

from backend.pdf_export import _MEALS, trip_title


def _text(value):
    """Escape a text value; commas and semicolons separate lists."""
    return (str(value).replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\r", "").replace("\n", "\\n"))


def _fold(line):
    """Lines may be 75 bytes long; longer ones continue after a space."""
    parts, size = [""], 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > 75:
            parts.append(" ")
            size = 1
        parts[-1] += char
        size += width
    return "\r\n".join(parts)


def build_calendar(plan, source):
    """The file's text, or None if the trip has no dates or no days.

    `source` is the plan's own id. It only goes in scrambled, because a trip's
    id is the key to it, but stays the same: importing the file again updates
    the events instead of adding them twice.
    """
    trip = (plan or {}).get("extracted_requirements") or {}
    days = [d for d in (plan or {}).get("itinerary") or []
            if isinstance(d, dict)]
    try:
        leave = date.fromisoformat(trip.get("depart_date") or "")
    except (TypeError, ValueError):
        return None
    if not days:
        return None

    place = trip.get("destination") or "your trip"
    now = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//AI Travel Company//Trip//EN", "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_text(trip_title(trip))}",
    ]
    for index, day in enumerate(days):
        when = leave + timedelta(index)
        about = [f"{label}: {day[key]}" for label, key in _MEALS
                 if day.get(key)]
        if day.get("places"):
            about.append("Places: " + ", ".join(map(str, day["places"])))
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uuid.uuid5(uuid.NAMESPACE_OID, f'{source}/{index}')}",
            f"DTSTAMP:{now}",
            f"DTSTART;VALUE=DATE:{when:%Y%m%d}",
            f"DTEND;VALUE=DATE:{when + timedelta(1):%Y%m%d}",
            f"SUMMARY:{_text(f'Day {index + 1} in {place}')}",
            f"DESCRIPTION:{_text(chr(10).join(about))}",
            f"LOCATION:{_text(place)}",
            # Days of a trip shouldn't make people look busy at work.
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(map(_fold, lines)) + "\r\n"
