"""Constants for the Study Planner integration."""
from datetime import timedelta

DOMAIN = "study_planner"
CONF_URL = "url"
CONF_TOKEN = "token"
CONF_CODE = "code"
SCAN_INTERVAL = timedelta(minutes=5)
SERVICE_GET_SCHEDULE = "get_schedule"
