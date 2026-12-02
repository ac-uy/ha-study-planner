"""Polls the summary every few minutes."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import CannotConnect, InvalidAuth, fetch_summary
from .const import CONF_TOKEN, CONF_URL, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def normalise(raw: dict[str, Any]) -> dict[str, Any]:
    """Same shape for a child and for a parent: {'updated_at', 'role', 'accounts': {key: {...}}}."""
    account = raw.get("account") or {}
    accounts: dict[str, dict[str, Any]] = {}
    if account.get("role") == "parent":
        for child in raw.get("children") or []:
            accounts[child.get("sub") or child.get("name", "child")] = child
    else:
        accounts["self"] = {**raw, "name": account.get("name", "")}
    return {
        "updated_at": dt_util.parse_datetime(raw.get("updatedAt", "")),
        "role": account.get("role"),
        "name": account.get("name", ""),
        "accounts": accounts,
    }


class StudyPlannerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=SCAN_INTERVAL)

    async def _async_update_data(self) -> dict[str, Any]:
        lang = "es" if self.hass.config.language.startswith("es") else "en"
        try:
            raw = await fetch_summary(
                async_get_clientsession(self.hass), self.config_entry.data[CONF_URL], self.config_entry.data[CONF_TOKEN], lang
            )
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed("The token was rotated or revoked") from err
        except CannotConnect as err:
            raise UpdateFailed(str(err)) from err
        return normalise(raw)
