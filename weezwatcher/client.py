"""Fetch the widget JSON from Weezevent's public endpoint.

Etiquette: we send a realistic User-Agent plus a Referer pointing at the widget
page (mirroring what a browser does), and request English labels. This is a
read-only GET of the same public data the widget itself loads; we never touch
the cart/hold/step endpoints. Polling cadence and jitter are enforced by the
caller -- see watcher.py.
"""

from __future__ import annotations

from typing import Any

import httpx


def fetch_payload(poll_url: str, *, referer: str, user_agent: str, timeout: float = 20.0) -> Any:
    """GET the widget payload and return parsed JSON. Raises on HTTP/JSON error."""
    headers = {
        "User-Agent": user_agent,
        "Accept": "application/json",
        "Accept-Language": "en-us",
        "Referer": referer,
    }
    response = httpx.get(poll_url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()
