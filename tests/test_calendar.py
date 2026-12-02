"""Calendar events without Home Assistant: the calendar module's HA imports are replaced with small stand-ins."""
import importlib.util
import pathlib
import sys
import types
import unittest
from dataclasses import dataclass
from datetime import date

PKG = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "study_planner"


def _stub(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


@dataclass
class CalendarEvent:
    start: date
    end: date
    summary: str
    description: str | None = None


class _Base:  # stand-in for entity base classes
    def __init__(self, *a, **k):
        pass

    def __class_getitem__(cls, item):
        return cls


class _Entity:
    pass


for name in ("homeassistant", "homeassistant.components", "homeassistant.helpers", "homeassistant.util"):
    _stub(name)
_stub("homeassistant.components.calendar", CalendarEntity=_Entity, CalendarEvent=CalendarEvent)
_stub("homeassistant.config_entries", ConfigEntry=object)
_stub("homeassistant.core", HomeAssistant=object)
_stub("homeassistant.helpers.device_registry", DeviceInfo=dict)
_stub("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
_stub("homeassistant.helpers.update_coordinator", CoordinatorEntity=_Base)
_stub("homeassistant.util.dt")

pkg = types.ModuleType("sp_cal")
pkg.__path__ = [str(PKG)]
sys.modules["sp_cal"] = pkg
_stub("sp_cal.const", DOMAIN="study_planner")
_stub("sp_cal.coordinator", StudyPlannerCoordinator=object)
for _name in ("schedule", "calendar"):
    _spec = importlib.util.spec_from_file_location(f"sp_cal.{_name}", PKG / f"{_name}.py")
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[f"sp_cal.{_name}"] = _mod
    _spec.loader.exec_module(_mod)
cal = sys.modules["sp_cal.calendar"]
WORDS = cal._TEXT["es"]

ACC = {
    "timetable": {"monday": ["Mates", None, "Lengua"], "wednesday": ["Gimnasia"]},
    "exams": [{"subject": "Mates", "title": "Tema 3", "date": "2026-12-05"}, {"subject": "Bad", "date": "nope"}],
    "tasksOpen": [{"title": "Fracciones", "subject": "Mates", "due": "2026-12-03"}, {"title": "Sin fecha"}],
}


class CalendarTests(unittest.TestCase):
    def test_agenda_has_exams_and_tasks_sorted_and_skips_bad_dates(self):
        events = cal.agenda_events(ACC, WORDS)
        self.assertEqual([e.summary for e in events], ["Tarea: Fracciones (Mates)", "Examen: Mates (Tema 3)"])
        self.assertEqual(events[0].start, date(2026, 12, 3))
        self.assertEqual(events[0].end, date(2026, 12, 4))

    def test_timetable_one_event_per_school_day_with_lessons(self):
        events = cal.timetable_events(ACC, WORDS, date(2026, 11, 30), date(2026, 12, 7))  # Monday to next Monday
        self.assertEqual([e.start for e in events], [date(2026, 11, 30), date(2026, 12, 2)])
        self.assertEqual(events[0].summary, "Clases: Mates, Lengua")
        self.assertEqual(events[0].description, "1. Mates\n3. Lengua")
        self.assertEqual(events[1].summary, "Clases: Gimnasia")

    def test_empty_account(self):
        self.assertEqual(cal.agenda_events({}, WORDS), [])
        self.assertEqual(cal.timetable_events({}, WORDS, date(2026, 11, 30), date(2026, 12, 7)), [])


if __name__ == "__main__":
    unittest.main()
