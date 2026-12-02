"""Reads the connection code shown on the Integrations page of the app."""
from __future__ import annotations

import base64
import binascii
import json
import re

_TOKEN_RE = re.compile(r"^[0-9a-f]{64}$")


def decode_code(text: str) -> tuple[str, str]:
    """Return (api_url, token) from the code, or raise ValueError."""
    cleaned = "".join((text or "").split())
    if not cleaned:
        raise ValueError("empty")
    cleaned += "=" * (-len(cleaned) % 4)
    try:
        obj = json.loads(base64.b64decode(cleaned, altchars=b"-_"))
    except (binascii.Error, ValueError) as err:
        raise ValueError("not a connection code") from err
    if not isinstance(obj, dict):
        raise ValueError("not a connection code")
    url, token = obj.get("u"), obj.get("t")
    if not isinstance(url, str) or not url.startswith("https://") or not isinstance(token, str) or not _TOKEN_RE.match(token):
        raise ValueError("not a connection code")
    return url.rstrip("/"), token
