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
from .state import (
    load_state,
    merge_state,
    newly_available,
    newly_unavailable,
    save_state,
)

log = logging.getLogger("weezwatcher")

# Jitter the cadence by +/-15% so we don't hammer the endpoint on a fixed beat.
JITTER_FRACTION = 0.15


def fetch_tiers(config: Config) -> list[Tier] | None:
    """Fetch + parse all tiers. Returns None on network/HTTP/JSON-shape failure."""
    try:
        payload = fetch_payload(
            config.poll_url, referer=config.target_url, user_agent=config.user_agent
        )
    except Exception as exc:  # noqa: BLE001 -- callers must survive any fetch error
        log.warning("fetch_failed", extra={"error": str(exc)})
        return None
    tiers = parse_tiers(payload)
    if not tiers:
        log.warning("no_tiers_parsed", extra={"hint": "payload shape may have changed"})
        return None
    return tiers


def format_available(tier: Tier, target_url: str) -> tuple[str, str]:
    """(title, message) for a tier that just became available."""
    title = f"🎟 Available: {tier.name}"
    message = (
        f"{tier.name} ({tier.group})\n"
        f"Price: {tier.price:g} {tier.currency}\n"
        f"Quantity available: {tier.quantity_available}\n"
        f"Buy now: {target_url}"
    )
    return title, message


def format_sold_out(tier: Tier) -> tuple[str, str]:
    """(title, message) for a tier that just sold out again."""
    title = f"❌ Sold out again: {tier.name}"
    message = (
        f"{tier.name} ({tier.group}) is no longer available (was {tier.price:g} {tier.currency})."
    )
    return title, message


def summarize_tiers(tiers: list[Tier]) -> str:
    """Human-readable grouped availability summary (for --status and digests)."""
    lines: list[str] = []
    last_group: str | None = None
    for tier in tiers:
        if tier.group != last_group:
            lines.append(f"\n{tier.group}:")
            last_group = tier.group
        status = f"available ({tier.quantity_available} left)" if tier.available else "sold out"
        lines.append(f"  {tier.name} — {tier.price:g} {tier.currency} — {status}")
    return "\n".join(lines).strip()


def format_digest(tiers: list[Tier]) -> tuple[str, str]:
    """(title, message) for a periodic full-availability digest."""
    available = sum(1 for t in tiers if t.available)
    title = f"📋 Availability digest ({available}/{len(tiers)} available)"
    return title, summarize_tiers(tiers)


def jittered_interval(base_seconds: int) -> float:
    """Apply +/-15% jitter, never dropping below the hard minimum."""
    delta = base_seconds * JITTER_FRACTION
    return max(MIN_INTERVAL_SECONDS, base_seconds + random.uniform(-delta, delta))


def _try_send(notifier: Notifier, title: str, message: str, tier: Tier) -> bool:
    """Send one alert; log and report failure rather than raising."""
    try:
        notifier.send(title, message)
        log.info("alert_sent", extra={"tier": tier.name, "available": tier.available})
        return True
    except Exception as exc:  # noqa: BLE001 -- a failed send must not crash the loop
        log.error("alert_send_failed", extra={"tier": tier.name, "error": str(exc)})
        return False


def poll_once(config: Config, notifier: Notifier) -> list[Tier] | None:
    """Run one poll cycle: detect transitions and notify.

    Returns all parsed tiers (for the digest), or None on fetch/parse failure.
    Never raises for expected runtime conditions; those are logged and swallowed.
    """
    tiers = fetch_tiers(config)
    if tiers is None:
        return None

    watched = [t for t in tiers if t.matches(config.watch_tiers)]
    if not watched:
        log.info(
            "no_watched_tiers_yet",
            extra={"watch": config.watch_tiers, "seen": [t.name for t in tiers]},
        )
        return tiers

    prev = load_state(config.state_file)
    became_available = newly_available(prev, watched)
    became_unavailable = newly_unavailable(prev, watched) if config.notify_on_unavailable else []

    failed: set[str] = set()
    sent_available: list[str] = []
    sent_gone: list[str] = []
    for tier in became_available:
        title, message = format_available(tier, config.target_url)
        if _try_send(notifier, title, message, tier):
            sent_available.append(tier.name)
        else:
            failed.add(tier.name)
    for tier in became_unavailable:
        title, message = format_sold_out(tier)
        if _try_send(notifier, title, message, tier):
            sent_gone.append(tier.name)
        else:
            failed.add(tier.name)

    # Persist availability for watched tiers whose notification didn't fail;
    # failed ones keep their previous state so the next cycle retries.
    to_persist = [t for t in watched if t.name not in failed]
    save_state(config.state_file, merge_state(prev, to_persist))

    log.info(
        "poll_complete",
        extra={
            "watched": {t.name: t.available for t in watched},
            "became_available": sent_available,
            "became_unavailable": sent_gone,
        },
    )
    return tiers


def run_loop(config: Config, notifier: Notifier) -> None:
    """Poll forever. Any unexpected error is logged; the loop never dies."""
    log.info(
        "watcher_started",
        extra={
            "poll_url": config.poll_url,
            "interval": config.poll_interval_seconds,
            "watch": config.watch_tiers,
            "backend": config.notify_backend,
            "notify_on_unavailable": config.notify_on_unavailable,
            "digest_interval_seconds": config.digest_interval_seconds,
        },
    )
    # Start the digest clock now so the first digest fires one interval after
    # startup (avoids a digest on every daemon restart).
    last_digest = time.monotonic()
    while True:
        try:
            tiers = poll_once(config, notifier)
            if (
                config.digest_interval_seconds
                and tiers is not None
                and time.monotonic() - last_digest >= config.digest_interval_seconds
            ):
                title, message = format_digest(tiers)
                try:
                    notifier.send(title, message)
                    last_digest = time.monotonic()
                    log.info("digest_sent", extra={"tiers": len(tiers)})
                except Exception as exc:  # noqa: BLE001 -- digest failure must not crash the loop
                    log.error("digest_send_failed", extra={"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 -- last-resort guard
            log.exception("poll_crashed", extra={"error": str(exc)})
        time.sleep(jittered_interval(config.poll_interval_seconds))
