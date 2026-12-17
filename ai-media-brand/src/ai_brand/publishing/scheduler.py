"""Indian Standard Time (IST) publishing slot scheduler."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def compute_next_ist_slots(
    count: int,
    slots_hhmm: tuple[str, ...] = ("09:00", "12:30", "16:30", "19:30", "21:30"),
    occupied_iso_set: set[str] | None = None,
    now_ist: datetime | None = None,
) -> list[datetime]:
    """Return the next `count` available future IST publishing timestamps."""
    if count <= 0:
        return []
    occupied = occupied_iso_set or set()
    ref = now_ist.astimezone(IST) if now_ist else datetime.now(IST)

    results: list[datetime] = []
    day_offset = 0
    while len(results) < count and day_offset < 30:
        day_date = (ref + timedelta(days=day_offset)).date()
        for hhmm in slots_hhmm:
            hh, mm = (int(x) for x in hhmm.split(":"))
            candidate = datetime(
                day_date.year, day_date.month, day_date.day, hh, mm, tzinfo=IST
            )
            if candidate <= ref + timedelta(minutes=2):
                continue
            if candidate.isoformat() in occupied:
                continue
            results.append(candidate)
            occupied.add(candidate.isoformat())
            if len(results) >= count:
                break
        day_offset += 1
    return results
