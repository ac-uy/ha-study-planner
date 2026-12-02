"""Calls the Study Planner summary endpoint."""
from __future__ import annotations

from typing import Any

import aiohttp


class CannotConnect(Exception):
    """The service could not be reached or answered with an error."""


class InvalidAuth(Exception):
    """The token is unknown, so it was rotated or revoked."""


async def fetch_summary(session: aiohttp.ClientSession, base_url: str, token: str, lang: str) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/api/ha/{token}/summary"
    try:
        async with session.get(url, params={"lang": lang}, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            if resp.status == 404:
                raise InvalidAuth
            if resp.status != 200:
                raise CannotConnect(f"HTTP {resp.status}")
            data = await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise CannotConnect(str(err)) from err
    if not isinstance(data, dict) or "account" not in data:
        raise CannotConnect("unexpected answer")
    return data
