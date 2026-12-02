"""Setup: paste the connection code from the Integrations page of the app."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CannotConnect, InvalidAuth, fetch_summary
from .connection_code import decode_code
from .const import CONF_CODE, CONF_TOKEN, CONF_URL, DOMAIN

SCHEMA = vol.Schema({vol.Required(CONF_CODE): str})


class StudyPlannerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check(self, code: str) -> tuple[dict[str, str] | None, dict[str, Any] | None, str | None]:
        """Returns (entry data, summary, error key)."""
        try:
            url, token = decode_code(code)
        except ValueError:
            return None, None, "invalid_code"
        lang = "es" if self.hass.config.language.startswith("es") else "en"
        try:
            summary = await fetch_summary(async_get_clientsession(self.hass), url, token, lang)
        except InvalidAuth:
            return None, None, "invalid_auth"
        except CannotConnect:
            return None, None, "cannot_connect"
        return {CONF_URL: url, CONF_TOKEN: token}, summary, None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data, summary, error = await self._check(user_input[CONF_CODE])
            if error or data is None or summary is None:
                errors["base"] = error or "cannot_connect"
            else:
                await self.async_set_unique_id(hashlib.sha256(data[CONF_TOKEN].encode()).hexdigest()[:16])
                self._abort_if_unique_id_configured()
                name = (summary.get("account") or {}).get("name") or "Study Planner"
                return self.async_create_entry(title=f"Study Planner ({name})", data=data)
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data, _summary, error = await self._check(user_input[CONF_CODE])
            if error or data is None:
                errors["base"] = error or "cannot_connect"
            else:
                return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates=data)
        return self.async_show_form(step_id="reauth_confirm", data_schema=SCHEMA, errors=errors)
