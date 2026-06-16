"""Environment-driven configuration. Nothing is hardcoded except defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

# Never poll faster than this regardless of config -- be a good citizen.
MIN_INTERVAL_SECONDS = 60
DEFAULT_INTERVAL_SECONDS = 120
DEFAULT_WATCH_TIERS = "super early bird,early bird,phase 1,phase 2"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
DEFAULT_API_BASE = "https://api.weezevent.com"
DEFAULT_NTFY_SERVER = "https://ntfy.sh"


class ConfigError(ValueError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True, slots=True)
class Config:
    target_url: str
    poll_url: str
    poll_interval_seconds: int
    watch_tiers: list[str]
    state_file: Path
    user_agent: str
    notify_backend: str
    telegram_bot_token: str | None
    telegram_chat_id: str | None
    ntfy_server: str
    ntfy_topic: str | None
    notify_on_unavailable: bool
    digest_interval_seconds: int


def _slug_from_target(target_url: str) -> str:
    """Extract the widget slug from a .../ticket/<slug> widget URL."""
    parts = [p for p in urlsplit(target_url).path.split("/") if p]
    if len(parts) < 2 or parts[-2] != "ticket":
        raise ConfigError(f"TARGET_URL path must look like '/ticket/<slug>', got: {target_url!r}")
    return parts[-1]


def _poll_url(target_url: str, api_base: str) -> str:
    slug = _slug_from_target(target_url)
    return f"{api_base.rstrip('/')}/ticket/widgets/{slug}"


def _split_csv(value: str) -> list[str]:
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def _as_bool(value: str | None, *, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_config(env: dict[str, str] | None = None) -> Config:
    """Build a Config from environment variables (loading .env first)."""
    if env is None:
        load_dotenv()
        env = dict(os.environ)

    target_url = env.get("TARGET_URL", "").strip()
    if not target_url:
        raise ConfigError("TARGET_URL is required")

    api_base = env.get("WEEZ_API_BASE", DEFAULT_API_BASE).strip() or DEFAULT_API_BASE

    try:
        interval = int(env.get("POLL_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS))
    except ValueError as exc:
        raise ConfigError("POLL_INTERVAL_SECONDS must be an integer") from exc
    interval = max(interval, MIN_INTERVAL_SECONDS)

    watch_tiers = _split_csv(env.get("WATCH_TIERS", DEFAULT_WATCH_TIERS))
    if not watch_tiers:
        raise ConfigError("WATCH_TIERS must contain at least one tier substring")

    backend = env.get("NOTIFY_BACKEND", "telegram").strip().lower()
    if backend not in {"telegram", "ntfy"}:
        raise ConfigError(f"NOTIFY_BACKEND must be 'telegram' or 'ntfy', got {backend!r}")

    try:
        digest_hours = float(env.get("DIGEST_INTERVAL_HOURS", "0") or "0")
    except ValueError as exc:
        raise ConfigError("DIGEST_INTERVAL_HOURS must be a number") from exc

    return Config(
        target_url=target_url,
        poll_url=_poll_url(target_url, api_base),
        poll_interval_seconds=interval,
        watch_tiers=watch_tiers,
        state_file=Path(env.get("STATE_FILE", "state.json")).expanduser(),
        user_agent=env.get("USER_AGENT", DEFAULT_USER_AGENT).strip() or DEFAULT_USER_AGENT,
        notify_backend=backend,
        telegram_bot_token=env.get("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_id=env.get("TELEGRAM_CHAT_ID") or None,
        ntfy_server=env.get("NTFY_SERVER", DEFAULT_NTFY_SERVER).strip() or DEFAULT_NTFY_SERVER,
        ntfy_topic=env.get("NTFY_TOPIC") or None,
        notify_on_unavailable=_as_bool(env.get("NOTIFY_ON_UNAVAILABLE")),
        digest_interval_seconds=max(0, int(digest_hours * 3600)),
    )
