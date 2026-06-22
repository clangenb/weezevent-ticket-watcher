from __future__ import annotations

import json
from pathlib import Path

import pytest

from weezwatcher import watcher
from weezwatcher.config import Config, load_config
from weezwatcher.models import Tier
from weezwatcher.state import load_state


def make_config(tmp_path: Path, **overrides: str) -> Config:
    env = {
        "TARGET_URL": "https://widget.weezevent.com/ticket/demo-event?locale=en-us",
        "TELEGRAM_BOT_TOKEN": "tok",
        "TELEGRAM_CHAT_ID": "1",
        "WATCH_TIERS": "early bird",
        "STATE_FILE": str(tmp_path / "state.json"),
    }
    env.update(overrides)
    return load_config(env)


class FakeNotifier:
    """Records sends; optionally fails to exercise the retry path."""

    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[tuple[str, str]] = []
        self.fail = fail

    def send(self, title: str, message: str) -> None:
        if self.fail:
            raise RuntimeError("send failed")
        self.sent.append((title, message))


def tier(name: str, qty: int) -> Tier:
    return Tier(name=name, group="G", price=10.0, currency="CHF", quantity_available=qty)


def patch_tiers(monkeypatch: pytest.MonkeyPatch, tiers: list[Tier] | None) -> None:
    monkeypatch.setattr(watcher, "fetch_tiers", lambda config: tiers)


def test_available_transition_sends_and_persists(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = make_config(tmp_path)
    patch_tiers(monkeypatch, [tier("Early Bird", 3)])
    notifier = FakeNotifier()

    result = watcher.poll_once(cfg, notifier)

    assert result is not None
    assert len(notifier.sent) == 1
    assert "Available" in notifier.sent[0][0]
    assert load_state(cfg.state_file) == {"Early Bird": True}


def test_failed_send_is_not_persisted_so_it_retries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = make_config(tmp_path)
    patch_tiers(monkeypatch, [tier("Early Bird", 3)])

    watcher.poll_once(cfg, FakeNotifier(fail=True))

    # Must NOT be recorded available, so the next cycle re-detects and retries.
    assert load_state(cfg.state_file).get("Early Bird") is not True


def test_no_watched_tiers_sends_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = make_config(tmp_path, WATCH_TIERS="nonexistent")
    patch_tiers(monkeypatch, [tier("Early Bird", 3)])
    notifier = FakeNotifier()

    result = watcher.poll_once(cfg, notifier)

    assert result is not None
    assert notifier.sent == []


def test_sold_out_again_fires_when_enabled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = make_config(tmp_path, NOTIFY_ON_UNAVAILABLE="true")
    cfg.state_file.write_text(json.dumps({"Early Bird": True}), encoding="utf-8")
    patch_tiers(monkeypatch, [tier("Early Bird", 0)])
    notifier = FakeNotifier()

    watcher.poll_once(cfg, notifier)

    assert len(notifier.sent) == 1
    assert "Sold out again" in notifier.sent[0][0]
    assert load_state(cfg.state_file) == {"Early Bird": False}


def test_sold_out_again_suppressed_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = make_config(tmp_path)  # NOTIFY_ON_UNAVAILABLE defaults off
    cfg.state_file.write_text(json.dumps({"Early Bird": True}), encoding="utf-8")
    patch_tiers(monkeypatch, [tier("Early Bird", 0)])
    notifier = FakeNotifier()

    watcher.poll_once(cfg, notifier)

    assert notifier.sent == []
    assert load_state(cfg.state_file) == {"Early Bird": False}


def test_fetch_failure_returns_none(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = make_config(tmp_path)
    patch_tiers(monkeypatch, None)
    notifier = FakeNotifier()

    assert watcher.poll_once(cfg, notifier) is None
    assert notifier.sent == []
