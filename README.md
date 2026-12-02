# Study Planner for Home Assistant

Shows a student's timetable, next exam, tasks and study time from the [Study Planner](https://github.com/ac-uy/study-focus-planner) app in Home Assistant, so a voice assistant can answer "what classes does Alex have on Wednesday?" or "when is the next gym class?".

## Install

1. Home Assistant 2026.11 or newer: Settings, **Marketplace**, add `https://github.com/ac-uy/ha-study-planner` as a custom repository (category Integration), download it and restart Home Assistant. On older versions use HACS the same way (Custom repositories).
2. In the Study Planner app open **Integrations**, press **Generate token** and copy the **connection code**. Sign in with a parent account (student accounts do not have this page). A parent's token covers all their children.
3. In Home Assistant: Settings, Devices & services, Add integration, **Study Planner**. Paste the code.

No YAML and no restart are needed after step 1.

## What you get

One device per child (a parent account gets one per linked child), refreshed every 5 minutes:

| Entity | State | Attributes |
| --- | --- | --- |
| Next exam | date | subject, title, days_left |
| Lessons today | number | date, lessons (period and subject), summary |
| Lessons tomorrow | number | same |
| Tasks due soon | number | tasks, summary |
| Overdue tasks | number | tasks, summary |
| Study this week | minutes | goal_minutes, percent_of_goal |

| Upcoming exams | number | exams (subject, title, date, days_left) |
| Study today | minutes | |
| Study streak | days | |
| Weekly goal | % | |

The "Study this week" sensor also carries chart data: `daily` (14 days), `weeks` (8 weeks), `by_subject` (30 days) and `goals`. For example, an ApexCharts column chart can use `data_generator: return entity.attributes.daily.map(d => [new Date(d.date + 'T12:00:00').getTime(), d.minutes]);`.

Two calendars per child: **Agenda** (exams, tasks with a due date and special days) and **Timetable** (each school day's lessons, plus special days such as swimming). The Lessons today/tomorrow sensors also list the special days in an `events` attribute and in `summary`. Both work with the built-in calendar card.

Plus **Last updated** (diagnostic). It is the time the server built the data. If someone asks why a change is missing, the answer is: the data refreshes every 5 minutes, wait for the next update.

## Service: `study_planner.get_schedule`

Returns data (use it in a script with `response_variable`, or as a tool for an Assist/LLM agent).

| Field | Meaning |
| --- | --- |
| `child` | Name or part of it. Empty means all children |
| `day` | `today`, `tomorrow` or a weekday in English or Spanish. Empty means today |
| `subject` | Part of a subject name, case-insensitive. Without `day` it finds the **next lesson of that subject** |

```yaml
action: study_planner.get_schedule
data:
  child: Alex
  day: wednesday
response_variable: answer
```

`answer.results[0].summary` is a short text like `Maths, PE, English`, ready to be spoken. With `subject: gym` and no day, `results[0].next_lesson` has the date, weekday and period of the next gym class.

## Alexa

This integration only provides the data. Alexa reaches it through a Home Assistant script or Assist pipeline that you expose to Alexa and that speaks the `summary`. See `docs/alexa.md`.

## Privacy

The integration reads only what the app's token endpoint returns: timetable, next exam, task titles, study minutes. The token is stored in Home Assistant's config entry. If you rotate or revoke the token in the app, Home Assistant asks you to paste a new code.

## Development

`python -m unittest discover tests` tests the parts that do not need Home Assistant.
