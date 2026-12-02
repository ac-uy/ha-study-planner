"""Study Planner: timetable, exams and tasks of a student, for Home Assistant."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SERVICE_GET_SCHEDULE
from .coordinator import StudyPlannerCoordinator
from .schedule import events_on, events_text, find_next, lessons, matches, resolve_day, spoken

PLATFORMS = ["sensor", "calendar"]

SCHEDULE_SCHEMA = vol.Schema(
    {
        vol.Optional("child"): cv.string,
        vol.Optional("day"): cv.string,
        vol.Optional("subject"): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def get_schedule(call: ServiceCall) -> dict[str, Any]:
        """Answers 'what does X have on Wednesday' and 'when is X's next gym class'."""
        child = (call.data.get("child") or "").strip().casefold()
        subject = (call.data.get("subject") or "").strip()
        day_text = call.data.get("day")
        now = dt_util.now()
        today = now.date()

        target = resolve_day(day_text, today)
        if target is None:
            raise ServiceValidationError(f"I do not know the day '{day_text}'. Use today, tomorrow or a weekday name.")

        results: list[dict[str, Any]] = []
        for coordinator in hass.data.get(DOMAIN, {}).values():
            data = coordinator.data
            age = round((now - data["updated_at"]).total_seconds() / 60) if data.get("updated_at") else None
            for acc in data["accounts"].values():
                name = acc.get("name", "")
                if child and child not in name.casefold():
                    continue
                timetable = acc.get("timetable") or {}
                result: dict[str, Any] = {"child": name, "data_age_minutes": age}
                if subject and not day_text:
                    # No day given: look for the next lesson of that subject, today included.
                    found = find_next(timetable, subject, today)
                    result["subject"] = subject
                    result["next_lesson"] = found
                    result["summary"] = (
                        f"{found['weekday']} {found['date']}, period {found['lessons'][0]['period']}" if found else ""
                    )
                else:
                    items = matches(lessons(timetable, target), subject) if subject else lessons(timetable, target)
                    extra = [e for e in events_on(acc, target) if not subject or subject.casefold() in e["title"].casefold()]
                    text = spoken(items)
                    if extra:
                        text = (text + " + " if text else "") + events_text(extra)
                    result.update({"date": target.isoformat(), "lessons": items, "events": extra, "summary": text})
                results.append(result)

        if not results:
            raise ServiceValidationError("No child matches that name." if child else "Study Planner is not set up.")
        return {"results": results}

    hass.services.async_register(
        DOMAIN, SERVICE_GET_SCHEDULE, get_schedule, schema=SCHEDULE_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = StudyPlannerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
