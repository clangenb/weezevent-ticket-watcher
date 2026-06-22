"""CLI entry point: ``python -m weezwatcher`` (or the ``weezwatcher`` script)."""

from __future__ import annotations

import argparse
import logging
import sys

from .config import ConfigError, load_config
from .logging_setup import configure_logging
from .notify import build_notifier
from .watcher import fetch_tiers, poll_once, run_loop, summarize_tiers

log = logging.getLogger("weezwatcher")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="weezwatcher",
        description="Alert-only watcher for Weezevent ticket availability.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--once",
        action="store_true",
        help="Run a single poll cycle and exit (useful for cron or testing).",
    )
    group.add_argument(
        "--test-notify",
        action="store_true",
        help="Send a test notification with the configured backend and exit.",
    )
    group.add_argument(
        "--status",
        action="store_true",
        help="Print current availability of all tiers and exit (no notification).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    configure_logging()

    try:
        config = load_config()
    except ConfigError as exc:
        log.error("config_error", extra={"error": str(exc)})
        return 2

    # --status is a read-only query and needs no notification credentials.
    if args.status:
        tiers = fetch_tiers(config)
        if tiers is None:
            return 1
        print(summarize_tiers(tiers))
        return 0

    try:
        notifier = build_notifier(config)
    except ValueError as exc:
        log.error("config_error", extra={"error": str(exc)})
        return 2

    if args.test_notify:
        notifier.send(
            "✅ weezwatcher test",
            f"Notifications are working. Watching: {', '.join(config.watch_tiers)}",
        )
        log.info("test_notify_sent", extra={"backend": config.notify_backend})
        return 0

    if args.once:
        result = poll_once(config, notifier)
        return 0 if result is not None else 1

    try:
        run_loop(config, notifier)
    except KeyboardInterrupt:
        log.info("watcher_stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
