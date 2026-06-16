"""Persisted per-tier availability state and transition detection.

State is a flat JSON map of ``tier name -> last-seen available (bool)``. We use
it to fire a notification only when a watched tier crosses *into* availability,
never every cycle while it stays available.
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import Tier

# tier name -> last-seen availability
State = dict[str, bool]


def load_state(path: Path) -> State:
    """Load prior state; treat a missing or corrupt file as empty."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): bool(v) for k, v in raw.items()}


def save_state(path: Path, state: State) -> None:
    """Atomically write state (write to a temp file, then replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def newly_available(prev: State, watched: list[Tier]) -> list[Tier]:
    """Watched tiers that just became available.

    Fires when a tier is available now and was previously either unseen
    (first-ever sighting) or explicitly sold out. A tier already recorded as
    available does not fire again until it sells out and reappears.
    """
    fired: list[Tier] = []
    for tier in watched:
        if tier.available and prev.get(tier.name) is not True:
            fired.append(tier)
    return fired


def newly_unavailable(prev: State, watched: list[Tier]) -> list[Tier]:
    """Watched tiers that just sold out (were recorded available, now are not).

    Only fires for tiers previously seen as available, so a tier that was always
    sold out never produces a "gone" alert.
    """
    return [tier for tier in watched if not tier.available and prev.get(tier.name) is True]


def merge_state(prev: State, watched: list[Tier]) -> State:
    """Return prev updated with the current availability of watched tiers.

    Tiers not present in this poll keep their previous value, so a temporarily
    missing tier is not treated as a sell-out.
    """
    updated = dict(prev)
    for tier in watched:
        updated[tier.name] = tier.available
    return updated
