from __future__ import annotations

import pytest

from weezwatcher.config import ConfigError, load_config

BASE = {
    "TARGET_URL": "https://widget.weezevent.com/ticket/burning-mountain-festival-2026?locale=en-us",
    "TELEGRAM_BOT_TOKEN": "tok",
    "TELEGRAM_CHAT_ID": "123",
}


def test_derives_poll_url_from_slug() -> None:
    cfg = load_config(BASE)
    assert cfg.poll_url == (
        "https://api.weezevent.com/ticket/widgets/burning-mountain-festival-2026"
    )


def test_interval_floored_to_minimum() -> None:
    cfg = load_config({**BASE, "POLL_INTERVAL_SECONDS": "5"})
    assert cfg.poll_interval_seconds == 60


def test_watch_tiers_split_and_lowered() -> None:
    cfg = load_config({**BASE, "WATCH_TIERS": "Early Bird, Phase 1 "})
    assert cfg.watch_tiers == ["early bird", "phase 1"]


def test_missing_target_url_raises() -> None:
    with pytest.raises(ConfigError):
        load_config({})


def test_bad_target_path_raises() -> None:
    with pytest.raises(ConfigError):
        load_config({**BASE, "TARGET_URL": "https://example.com/not-a-widget"})


def test_invalid_backend_raises() -> None:
    with pytest.raises(ConfigError):
        load_config({**BASE, "NOTIFY_BACKEND": "carrier-pigeon"})


def test_notify_on_unavailable_defaults_off_and_parses() -> None:
    assert load_config(BASE).notify_on_unavailable is False
    assert load_config({**BASE, "NOTIFY_ON_UNAVAILABLE": "true"}).notify_on_unavailable is True
    assert load_config({**BASE, "NOTIFY_ON_UNAVAILABLE": "0"}).notify_on_unavailable is False


def test_digest_hours_convert_to_seconds() -> None:
    assert load_config(BASE).digest_interval_seconds == 0
    assert load_config({**BASE, "DIGEST_INTERVAL_HOURS": "24"}).digest_interval_seconds == 86400
    assert load_config({**BASE, "DIGEST_INTERVAL_HOURS": "0.5"}).digest_interval_seconds == 1800


def test_digest_hours_invalid_raises() -> None:
    with pytest.raises(ConfigError):
        load_config({**BASE, "DIGEST_INTERVAL_HOURS": "soon"})
