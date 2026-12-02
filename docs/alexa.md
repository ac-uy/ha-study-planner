# Alexa

Alexa cannot ask Home Assistant a free question by itself. The reliable pattern: an Alexa routine runs a Home Assistant script, and the script speaks the answer on an Echo.

## What you need
- The Study Planner integration set up.
- The [Alexa Media Player](https://github.com/alandtse/alexa_media_player) integration (HACS), which gives `notify.alexa_media_<your_echo>`. Or Home Assistant Cloud / the Alexa smart-home skill to expose scripts.

## Script: today's classes

```yaml
script:
  study_classes_today:
    alias: "Classes today"
    sequence:
      - action: study_planner.get_schedule
        data:
          child: Alex          # leave out for all children
        response_variable: answer
      - action: notify.alexa_media_living_room
        data:
          message: >-
            {% for r in answer.results %}
              {{ r.child }} has {{ r.summary or 'no classes' }} today.
            {% endfor %}
          data:
            type: tts
```

Expose the script to Alexa, then create an Alexa routine "When I say: what classes today" that turns the script on.

## Script: next gym class

Same as above with `subject: gym` and no `day`, and the message:

```yaml
message: >-
  {% set n = answer.results[0].next_lesson %}
  {% if n %}The next gym class is on {{ n.weekday }}, period {{ n.lessons[0].period }}.
  {% else %}I could not find a gym class in the next two weeks.{% endif %}
```

## Asking for other days

Scripts can take fields. Alexa routines cannot pass free text, so for "on Wednesday" create one routine per day, or use a Home Assistant Assist voice satellite or an LLM agent: the `study_planner.get_schedule` service can be used as a tool, and the agent fills in `child`, `day` and `subject` from the question.

## When the data is old

The integration refreshes every 5 minutes. Say the **Last updated** sensor in your answer if you want the assistant to be honest about it.
