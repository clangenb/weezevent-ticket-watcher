"""The polling loop: fetch -> parse -> detect transitions -> notify."""

from __future__ import annotations

import logging
import random
import time

from .client import fetch_payload
from .config import MIN_INTERVAL_SECONDS, Config
from .models import Tier
from .notify import Notifier
from .parser import parse_tiers
from .state import load_state, merge_state, newly_available, save_state

log = logging.getLogger("weezwatcher")

# Jitter the cadence by +/-15% so we don't hammer the endpoint on a fixed beat.
JITTER_FRACTION = 0.15


def format_alert(tier: Tier, target_url: str) -> tuple[str, str]:
    """Build (title, message) for a tier that just became available."""
    title = f"🎟 Available: {tier.name}"
    message = (
        f"{tier.name} ({tier.group})\n"
        f"Price: {tier.price:g} {tier.currency}\n"
        f"Quantity available: {tier.quantity_available}\n"
        f"Buy now: {target_url}"
    )
    return title, message


def jittered_interval(base_seconds: int) -> float:
    """Apply +/-15% jitter, never dropping below the hard minimum."""
    delta = base_seconds * JITTER_FRACTION
    return max(MIN_INTERVAL_SECONDS, base_seconds + random.uniform(-delta, delta))


def poll_once(config: Config, notifier: Notifier) -> list[Tier] | None:
    """Run one poll cycle. Returns the tiers alerted on, or None if it failed.

    Never raises for expected runtime conditions (network, HTTP, JSON shape);
    those are logged and swallowed so the loop keeps running.
    """
    try:
        payload = fetch_payload(
            config.poll_url, referer=config.target_url, user_agent=config.user_agent
        )
    except Exception as exc:  # noqa: BLE001 -- loop must survive any fetch error
        log.warning("fetch_failed", extra={"error": str(exc)})
        return None

    tiers = parse_tiers(payload)
    if not tiers:
        log.warning("no_tiers_parsed", extra={"hint": "payload shape may have changed"})
        return None

    watched = [t for t in tiers if t.matches(config.watch_tiers)]
    if not watched:
        log.info(
            "no_watched_tiers_yet",
            extra={"watch": config.watch_tiers, "seen": [t.name for t in tiers]},
        )
        return []

    prev = load_state(config.state_file)
    fired = newly_available(prev, watched)

    sent: list[Tier] = []
    for tier in fired:
        title, message = format_alert(tier, config.target_url)
        try:
            notifier.send(title, message)
            sent.append(tier)
            log.info(
                "alert_sent",
                extra={"tier": tier.name, "price": tier.price, "qty": tier.quantity_available},
            )
        except Exception as exc:  # noqa: BLE001 -- a failed send must not crash the loop
            log.error("alert_send_failed", extra={"tier": tier.name, "error": str(exc)})

    # Persist current availability for every watched tier whose alert did not
    # fail. Tiers with a failed send keep their previous state so the next
    # cycle re-detects the transition and retries the notification.
    failed = {t.name for t in fired if t not in sent}
    to_persist = [t for t in watched if t.name not in failed]
    save_state(config.state_file, merge_state(prev, to_persist))

    log.info(
        "poll_complete",
        extra={
            "watched": {t.name: t.available for t in watched},
            "fired": [t.name for t in sent],
        },
    )
    return sent


def run_loop(config: Config, notifier: Notifier) -> None:
    """Poll forever. Any unexpected error is logged; the loop never dies."""
    log.info(
        "watcher_started",
        extra={
            "poll_url": config.poll_url,
            "interval": config.poll_interval_seconds,
            "watch": config.watch_tiers,
            "backend": config.notify_backend,
        },
    )
    while True:
        try:
            poll_once(config, notifier)
        except Exception as exc:  # noqa: BLE001 -- last-resort guard
            log.exception("poll_crashed", extra={"error": str(exc)})
        time.sleep(jittered_interval(config.poll_interval_seconds))
