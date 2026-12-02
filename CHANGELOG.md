# Changelog

## [0.3.0] - 2026-12-02

### Added
- Special days (swimming, trips) from Study Planner 2.6.0: in the Lessons today/tomorrow sensors (`events` attribute, and added to `summary`, for example "Mates, Lengua + Natación"), in the Agenda calendar (timed when they have a time) and the Timetable calendar, and in `study_planner.get_schedule`.

## [0.2.0] - 2026-12-02

### Added
- Two calendars per child: **Agenda** (exams and tasks with a due date, as all-day events) and **Timetable** (the lessons of each school day).
- Sensors: upcoming exams (with the list as an attribute), study today, study streak, weekly goal (%).
- Chart data on the "Study this week" sensor: minutes per day (14 days), per week (8 weeks), by subject (30 days) and goal progress.
- Needs Study Planner 2.4.0 or later for the new data; older servers still work, the new sensors just stay empty.

## [0.1.0] - 2026-11-22

First version.

- Config flow with the connection code from the app, re-authentication when the token is rotated.
- Sensors per child: next exam, lessons today and tomorrow, tasks due soon, overdue tasks, study minutes this week. Diagnostic sensor: last updated.
- Service `study_planner.get_schedule` with response data.
- English and Spanish.
