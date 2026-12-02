"""Sensors: one device per child (or one for a child's own account), plus a last-updated sensor."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import StudyPlannerCoordinator
from .schedule import events_on, events_text, lessons, spoken


@dataclass(frozen=True, kw_only=True)
class PlannerSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any], date], Any]
    attrs_fn: Callable[[dict[str, Any], date], dict[str, Any]] | None = None


def _day(acc: dict[str, Any], day: date) -> list[dict[str, Any]]:
    return lessons(acc.get("timetable") or {}, day)


def _next_exam_value(acc: dict[str, Any], _today: date) -> date | None:
    exam = acc.get("nextExam")
    return date.fromisoformat(exam["date"]) if exam and exam.get("date") else None


def _next_exam_attrs(acc: dict[str, Any], today: date) -> dict[str, Any]:
    exam = acc.get("nextExam")
    if not exam or not exam.get("date"):
        return {}
    return {
        "subject": exam.get("subject"),
        "title": exam.get("title"),
        "days_left": (date.fromisoformat(exam["date"]) - today).days,
    }


def _lessons_attrs(offset: int) -> Callable[[dict[str, Any], date], dict[str, Any]]:
    def attrs(acc: dict[str, Any], today: date) -> dict[str, Any]:
        day = today + timedelta(days=offset)
        items = _day(acc, day)
        extra = events_on(acc, day)
        text = spoken(items)
        if extra:
            text = (text + " + " if text else "") + events_text(extra)
        return {"date": day.isoformat(), "lessons": items, "events": extra, "summary": text}
    return attrs


def _tasks_attrs(key: str) -> Callable[[dict[str, Any], date], dict[str, Any]]:
    def attrs(acc: dict[str, Any], _today: date) -> dict[str, Any]:
        tasks = acc.get(key) or []
        return {"tasks": tasks, "summary": ", ".join(t.get("title", "") for t in tasks)}
    return attrs


def _study_attrs(acc: dict[str, Any], _today: date) -> dict[str, Any]:
    study = acc.get("studyThisWeek") or {}
    goal = study.get("goalMinutes") or 0
    extra = acc.get("study") or {}
    return {
        "goal_minutes": goal,
        "percent_of_goal": round(100 * (study.get("minutes") or 0) / goal) if goal else None,
        # Chart data for the dashboard: minutes per day (14 days), per week (8 weeks), by subject (30 days) and goals.
        "daily": extra.get("daily") or [],
        "weeks": extra.get("weeks") or [],
        "by_subject": extra.get("bySubject") or [],
        "goals": extra.get("goals") or [],
    }


def _week_percent(acc: dict[str, Any], _today: date) -> int | None:
    study = acc.get("studyThisWeek") or {}
    goal = study.get("goalMinutes") or 0
    return min(100, round(100 * (study.get("minutes") or 0) / goal)) if goal else None


def _exams_attrs(acc: dict[str, Any], today: date) -> dict[str, Any]:
    exams = acc.get("exams") or []
    out = []
    for e in exams:
        try:
            out.append({**e, "days_left": (date.fromisoformat(e["date"]) - today).days})
        except (KeyError, ValueError):
            continue
    return {"exams": out}


DESCRIPTIONS: tuple[PlannerSensorDescription, ...] = (
    PlannerSensorDescription(
        key="next_exam", translation_key="next_exam", device_class=SensorDeviceClass.DATE,
        value_fn=_next_exam_value, attrs_fn=_next_exam_attrs,
    ),
    PlannerSensorDescription(
        key="lessons_today", translation_key="lessons_today",
        value_fn=lambda acc, today: len(_day(acc, today)), attrs_fn=_lessons_attrs(0),
    ),
    PlannerSensorDescription(
        key="lessons_tomorrow", translation_key="lessons_tomorrow",
        value_fn=lambda acc, today: len(_day(acc, today + timedelta(days=1))), attrs_fn=_lessons_attrs(1),
    ),
    PlannerSensorDescription(
        key="tasks_due_soon", translation_key="tasks_due_soon",
        value_fn=lambda acc, _t: len(acc.get("tasksDueSoon") or []), attrs_fn=_tasks_attrs("tasksDueSoon"),
    ),
    PlannerSensorDescription(
        key="tasks_overdue", translation_key="tasks_overdue",
        value_fn=lambda acc, _t: len(acc.get("tasksOverdue") or []), attrs_fn=_tasks_attrs("tasksOverdue"),
    ),
    PlannerSensorDescription(
        key="upcoming_exams", translation_key="upcoming_exams",
        value_fn=lambda acc, _t: len(acc.get("exams") or []), attrs_fn=_exams_attrs,
    ),
    PlannerSensorDescription(
        key="study_minutes_today", translation_key="study_minutes_today",
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda acc, _t: (acc.get("study") or {}).get("today", 0),
    ),
    PlannerSensorDescription(
        key="study_streak", translation_key="study_streak",
        native_unit_of_measurement=UnitOfTime.DAYS,
        value_fn=lambda acc, _t: (acc.get("study") or {}).get("streak", 0),
    ),
    PlannerSensorDescription(
        key="study_week_percent", translation_key="study_week_percent",
        native_unit_of_measurement=PERCENTAGE, value_fn=_week_percent,
    ),
    PlannerSensorDescription(
        key="study_minutes_week", translation_key="study_minutes_week",
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda acc, _t: (acc.get("studyThisWeek") or {}).get("minutes", 0), attrs_fn=_study_attrs,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: StudyPlannerCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [LastUpdatedSensor(coordinator)]
    for key in coordinator.data["accounts"]:
        entities.extend(PlannerSensor(coordinator, key, desc) for desc in DESCRIPTIONS)
    async_add_entities(entities)


class PlannerSensor(CoordinatorEntity[StudyPlannerCoordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: PlannerSensorDescription

    def __init__(self, coordinator: StudyPlannerCoordinator, account_key: str, description: PlannerSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._account_key = account_key
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{account_key}_{description.key}"
        name = (coordinator.data["accounts"].get(account_key) or {}).get("name") or "Study Planner"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{account_key}")}, name=name, manufacturer="Study Planner",
        )

    @property
    def available(self) -> bool:
        return super().available and self._account_key in self.coordinator.data["accounts"]

    def _account(self) -> dict[str, Any]:
        return self.coordinator.data["accounts"][self._account_key]

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self._account(), dt_util.now().date())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self._account(), dt_util.now().date()) if fn else None


class LastUpdatedSensor(CoordinatorEntity[StudyPlannerCoordinator], SensorEntity):
    """When the server last built the summary. If this is old, the data is stale: wait for the next refresh."""

    _attr_has_entity_name = True
    _attr_translation_key = "last_updated"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: StudyPlannerCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_last_updated"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)}, name="Study Planner", manufacturer="Study Planner")

    @property
    def native_value(self) -> Any:
        return self.coordinator.data["updated_at"]
