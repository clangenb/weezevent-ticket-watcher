"""Turn a Weezevent widget JSON payload into a flat list of tiers.

The widget endpoint returns one big object; the ticket rates live at::

    first_step.data["ticket-market-rates"].rates_with_group[].rates[]

The exact ``data`` sub-key can differ between widget step types (resale vs.
standard sale), so we locate the rates container by structure (the dict that
holds ``rates_with_group``) rather than hardcoding the key. The per-rate field
names (``name``, ``price``, ``quantity_available``, ...) are stable across
step types.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .models import Tier


def _find_rates_container(data: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """Return the sub-object that carries ``rates_with_group``, if any."""
    if "rates_with_group" in data:
        return data
    for value in data.values():
        if isinstance(value, Mapping) and "rates_with_group" in value:
            return value
    return None


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _as_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def parse_tiers(payload: Mapping[str, Any]) -> list[Tier]:
    """Extract every ticket rate from a widget payload.

    Returns an empty list (rather than raising) when the expected structure is
    missing, so the polling loop can log a shape change and carry on.
    """
    first_step = payload.get("first_step")
    if not isinstance(first_step, Mapping):
        return []
    data = first_step.get("data")
    if not isinstance(data, Mapping):
        return []
    container = _find_rates_container(data)
    if container is None:
        return []

    event = container.get("event")
    event_currency = event.get("currency") if isinstance(event, Mapping) else None

    tiers: list[Tier] = []
    for group in container.get("rates_with_group", []):
        if not isinstance(group, Mapping):
            continue
        group_name = str(group.get("name", ""))
        for rate in group.get("rates", []):
            if not isinstance(rate, Mapping):
                continue
            name = rate.get("name")
            if not name:
                continue
            price = rate.get("price")
            if price is None:
                price = rate.get("min_price")
            currency = rate.get("currency") or event_currency or "?"
            tiers.append(
                Tier(
                    name=str(name),
                    group=str(rate.get("group_name") or group_name),
                    price=_as_float(price),
                    currency=str(currency),
                    quantity_available=_as_int(rate.get("quantity_available")),
                )
            )
    return tiers
