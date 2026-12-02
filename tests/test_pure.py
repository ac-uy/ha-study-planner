"""Tests for the parts that do not need Home Assistant. Run: python -m unittest discover tests"""
import base64
import importlib.util
import json
import pathlib
import unittest
from datetime import date

PKG = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "study_planner"


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


schedule = load("schedule")
connection_code = load("connection_code")

TOKEN = "ab" * 32
TT = {
    "monday": ["Maths", "PE", None, "English"],
    "tuesday": ["Science"],
    "wednesday": ["Gym", None, "Maths"],
    "thursday": [],
    "friday": ["Music"],
}
WED = date(2026, 11, 25)  # a Wednesday


class ScheduleTests(unittest.TestCase):
    def test_resolve_day(self):
        self.assertEqual(schedule.resolve_day(None, WED), WED)
        self.assertEqual(schedule.resolve_day("hoy", WED), WED)
        self.assertEqual(schedule.resolve_day("Tomorrow", WED), date(2026, 11, 26))
        self.assertEqual(schedule.resolve_day("mañana", WED), date(2026, 11, 26))
        self.assertEqual(schedule.resolve_day("wednesday", WED), WED)
        self.assertEqual(schedule.resolve_day("Lunes", WED), date(2026, 11, 30))
        self.assertEqual(schedule.resolve_day("miércoles", WED), WED)
        self.assertIsNone(schedule.resolve_day("someday", WED))

    def test_lessons_skip_gaps_and_keep_period_numbers(self):
        self.assertEqual(
            schedule.lessons(TT, date(2026, 11, 23)),
            [{"period": 1, "subject": "Maths"}, {"period": 2, "subject": "PE"}, {"period": 4, "subject": "English"}],
        )

    def test_weekend_and_empty_day(self):
        self.assertEqual(schedule.lessons(TT, date(2026, 11, 28)), [])
        self.assertEqual(schedule.lessons(TT, date(2026, 11, 26)), [])
        self.assertEqual(schedule.lessons({}, WED), [])

    def test_spoken(self):
        self.assertEqual(schedule.spoken(schedule.lessons(TT, date(2026, 11, 23))), "Maths, PE, English")

    def test_matches_ignores_case_and_uses_substring(self):
        items = schedule.lessons(TT, date(2026, 11, 23))
        self.assertEqual([i["subject"] for i in schedule.matches(items, "pe")], ["PE"])
        self.assertEqual(schedule.matches(items, None), items)

    def test_events_on_and_text(self):
        acc = {"events": [{"title": "Excursión", "date": "2026-11-25", "time": "09:30"}, {"title": "Natación", "date": "2026-11-25", "time": ""},
                          {"title": "Otro día", "date": "2026-11-26"}, {"date": "2026-11-25"}]}
        found = schedule.events_on(acc, WED)
        self.assertEqual([e["title"] for e in found], ["Natación", "Excursión"])
        self.assertEqual(schedule.events_text(found), "Natación, Excursión 09:30")
        self.assertEqual(schedule.events_on({}, WED), [])

    def test_find_next(self):
        found = schedule.find_next(TT, "gym", date(2026, 11, 24))
        self.assertEqual(found["date"], "2026-11-25")
        self.assertEqual(found["weekday"], "wednesday")
        self.assertEqual(found["lessons"][0]["period"], 1)
        found = schedule.find_next(TT, "gym", date(2026, 11, 26))
        self.assertEqual(found["date"], "2026-12-02")
        self.assertIsNone(schedule.find_next(TT, "chemistry", WED))


class CodeTests(unittest.TestCase):
    def encode(self, obj, urlsafe=False):
        raw = json.dumps(obj).encode()
        return (base64.urlsafe_b64encode(raw) if urlsafe else base64.b64encode(raw)).decode()

    def test_valid(self):
        for urlsafe in (False, True):
            code = self.encode({"u": "https://api.example.com/", "t": TOKEN}, urlsafe)
            self.assertEqual(connection_code.decode_code(code), ("https://api.example.com", TOKEN))

    def test_tolerates_spaces_lines_and_missing_padding(self):
        code = self.encode({"u": "https://api.example.com", "t": TOKEN}).rstrip("=")
        spaced = " " + code[:20] + "\n" + code[20:] + " "
        self.assertEqual(connection_code.decode_code(spaced)[1], TOKEN)

    def test_rejects_bad_input(self):
        bad = [
            "",
            "not base64 !!",
            self.encode([1, 2]),
            self.encode({"u": "http://api.example.com", "t": TOKEN}),
            self.encode({"u": "https://api.example.com", "t": "short"}),
            self.encode({"u": "https://api.example.com", "t": TOKEN.upper()}),
            self.encode({"t": TOKEN}),
        ]
        for text in bad:
            with self.assertRaises(ValueError, msg=text):
                connection_code.decode_code(text)


if __name__ == "__main__":
    unittest.main()
