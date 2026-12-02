"""Pure helpers for the timetable. No Home Assistant imports, so they can be tested on their own."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]

_ALIASES = {
    "monday": 0, "lunes": 0,
    "tuesday": 1, "martes": 1,
    "wednesday": 2, "miercoles": 2, "miércoles": 2,
    "thursday": 3, "jueves": 3,
    "friday": 4, "viernes": 4,
    "saturday": 5, "sabado": 5, "sábado": 5,
    "sunday": 6, "domingo": 6,
}
_TODAY = {"today", "hoy"}
_TOMORROW = {"tomorrow", "mañana", "manana"}
_AFTER_TOMORROW = {"day after tomorrow", "pasado mañana", "pasado manana"}


def resolve_day(text: str | None, today: date) -> date | None:
    """Turn 'today', 'tomorrow' or a weekday name (English or Spanish) into the next matching date."""
    if not text:
        return today
    word = text.strip().casefold()
    if word in _TODAY:
        return today
    if word in _TOMORROW:
        return today + timedelta(days=1)
    if word in _AFTER_TOMORROW:
        return today + timedelta(days=2)
    idx = _ALIASES.get(word)
    if idx is None:
        return None
    return today + timedelta(days=(idx - today.weekday()) % 7)


def lessons(timetable: dict[str, Any], day: date) -> list[dict[str, Any]]:
    """The lessons of one date as [{'period': 1, 'subject': 'Maths'}, ...]. Empty on weekends."""
    if day.weekday() > 4:
        return []
    slots = (timetable or {}).get(DAYS[day.weekday()]) or []
    return [{"period": i + 1, "subject": s} for i, s in enumerate(slots) if s]


def events_on(acc: dict[str, Any], day: date) -> list[dict[str, Any]]:
    """Special days (swimming, trips) on one date, sorted by time. They do not follow the weekly timetable."""
    key = day.isoformat()
    found = [e for e in (acc.get("events") or []) if e.get("date") == key and e.get("title")]
    return sorted(found, key=lambda e: e.get("time") or "")


def events_text(items: list[dict[str, Any]]) -> str:
    """'Natación 09:30, Excursión'."""
    return ", ".join(e["title"] + (f" {e['time']}" if e.get("time") else "") for e in items)


def spoken(items: list[dict[str, Any]]) -> str:
    """'Maths, PE, English' in lesson order, handy for a text-to-speech message."""
    return ", ".join(i["subject"] for i in items)


def matches(items: list[dict[str, Any]], subject: str | None) -> list[dict[str, Any]]:
    """Lessons whose subject contains the text, ignoring case. No text keeps everything."""
    if not subject:
        return items
    needle = subject.strip().casefold()
    return [i for i in items if needle in i["subject"].casefold()]


def find_next(timetable: dict[str, Any], subject: str, start: date, days: int = 14) -> dict[str, Any] | None:
    """The first date from `start` (included) with a lesson matching `subject`."""
    for offset in range(days + 1):
        d = start + timedelta(days=offset)
        found = matches(lessons(timetable, d), subject)
        if found:
            return {"date": d.isoformat(), "weekday": DAYS[d.weekday()], "days_ahead": offset, "lessons": found}
    return None
