"""Calendars per child: Agenda (exams and tasks with a due date) and Horario (the lessons of each school day)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import StudyPlannerCoordinator
from .schedule import events_on, events_text, lessons, spoken

MAX_RANGE_DAYS = 400

_TEXT = {
    "es": {"exam": "Examen", "task": "Tarea", "classes": "Clases"},
    "en": {"exam": "Exam", "task": "Task", "classes": "Classes"},
}


def _special(day: date, e: dict[str, Any]) -> CalendarEvent:
    """A special day: timed (one hour) when it has a time, otherwise all day."""
    if e.get("time"):
        hh, mm = (int(x) for x in e["time"].split(":"))
        start = datetime.combine(day, datetime.min.time()).replace(hour=hh, minute=mm, tzinfo=dt_util.get_default_time_zone())
        return CalendarEvent(start=start, end=start + timedelta(hours=1), summary=f"⭐ {e['title']}", description=e.get("note") or None)
    return _all_day(day, f"⭐ {e['title']}", e.get("note") or None)


def _words(hass: HomeAssistant) -> dict[str, str]:
    return _TEXT["es" if hass.config.language.startswith("es") else "en"]


def _all_day(day: date, summary: str, description: str | None = None) -> CalendarEvent:
    return CalendarEvent(start=day, end=day + timedelta(days=1), summary=summary, description=description)


def agenda_events(acc: dict[str, Any], words: dict[str, str]) -> list[CalendarEvent]:
    events: list[CalendarEvent] = []
    for exam in acc.get("exams") or []:
        try:
            day = date.fromisoformat(exam["date"])
        except (KeyError, ValueError):
            continue
        title = f" ({exam['title']})" if exam.get("title") else ""
        events.append(_all_day(day, f"{words['exam']}: {exam.get('subject', '')}{title}"))
    for task in acc.get("tasksOpen") or []:
        try:
            day = date.fromisoformat(task["due"])
        except (KeyError, ValueError):
            continue
        subject = f" ({task['subject']})" if task.get("subject") else ""
        events.append(_all_day(day, f"{words['task']}: {task.get('title', '')}{subject}"))
    for special in acc.get("events") or []:
        try:
            day = date.fromisoformat(special["date"])
        except (KeyError, ValueError):
            continue
        if special.get("title"):
            events.append(_special(day, special))
    return sorted(events, key=_sort_key)


def _day_of(value: date | datetime, is_end: bool = False) -> date:
    """All-day events use dates, timed ones datetimes; compare both as dates (a timed end counts as its day)."""
    if isinstance(value, datetime):
        return value.date() + timedelta(days=1) if is_end else value.date()
    return value


def _sort_key(e: CalendarEvent) -> str:
    return e.start.isoformat() if isinstance(e.start, datetime) else e.start.isoformat() + "T00:00"


def timetable_events(acc: dict[str, Any], words: dict[str, str], start: date, end: date) -> list[CalendarEvent]:
    events: list[CalendarEvent] = []
    timetable = acc.get("timetable") or {}
    day = start
    while day < end:
        items = lessons(timetable, day)
        extra = events_on(acc, day)
        if items or extra:
            text = spoken(items)
            if extra:
                text = (text + " + " if text else "") + events_text(extra)
            lines = [f"{i['period']}. {i['subject']}" for i in items] + [f"⭐ {e['title']}" + (f" ({e['note']})" if e.get("note") else "") for e in extra]
            events.append(_all_day(day, f"{words['classes']}: {text}", "\n".join(lines)))
        day += timedelta(days=1)
    return events


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: StudyPlannerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        PlannerCalendar(coordinator, key, kind) for key in coordinator.data["accounts"] for kind in ("agenda", "horario")
    )


class PlannerCalendar(CoordinatorEntity[StudyPlannerCoordinator], CalendarEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: StudyPlannerCoordinator, account_key: str, kind: str) -> None:
        super().__init__(coordinator)
        self._account_key = account_key
        self._kind = kind
        self._attr_translation_key = kind
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{account_key}_calendar_{kind}"
        name = (coordinator.data["accounts"].get(account_key) or {}).get("name") or "Study Planner"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, f"{entry_id}_{account_key}")}, name=name, manufacturer="Study Planner")

    @property
    def available(self) -> bool:
        return super().available and self._account_key in self.coordinator.data["accounts"]

    def _events(self, start: date, end: date) -> list[CalendarEvent]:
        acc = self.coordinator.data["accounts"][self._account_key]
        words = _words(self.hass)
        if self._kind == "agenda":
            return [e for e in agenda_events(acc, words) if _day_of(e.start) < end and _day_of(e.end, True) > start]
        return timetable_events(acc, words, start, min(end, start + timedelta(days=MAX_RANGE_DAYS)))

    @property
    def event(self) -> CalendarEvent | None:
        today = dt_util.now().date()
        upcoming = self._events(today, today + timedelta(days=30))
        return upcoming[0] if upcoming else None

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return self._events(start_date.date(), end_date.date() + timedelta(days=1))
