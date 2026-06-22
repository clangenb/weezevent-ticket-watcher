from __future__ import annotations

from typing import Any

import pytest

from weezwatcher.config import Config, load_config
from weezwatcher.notify import NtfyNotifier, TelegramNotifier, build_notifier


class FakeResponse:
    def raise_for_status(self) -> None:
        return None


def make_config(**overrides: str) -> Config:
    env = {"TARGET_URL": "https://widget.weezevent.com/ticket/demo?locale=en-us"}
    env.update(overrides)
    return load_config(env)


def test_telegram_posts_to_bot_api(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, Any] = {}

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls["url"] = url
        calls["json"] = kwargs.get("json")
        return FakeResponse()

    monkeypatch.setattr("weezwatcher.notify.httpx.post", fake_post)
    TelegramNotifier("tok", "123").send("Title", "Body")

    assert calls["url"] == "https://api.telegram.org/bottok/sendMessage"
    assert calls["json"]["chat_id"] == "123"
    assert "Title" in calls["json"]["text"]
    assert "Body" in calls["json"]["text"]


def test_ntfy_posts_to_topic(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, Any] = {}

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls["url"] = url
        calls["content"] = kwargs.get("content")
        calls["headers"] = kwargs.get("headers")
        return FakeResponse()

    monkeypatch.setattr("weezwatcher.notify.httpx.post", fake_post)
    NtfyNotifier("https://ntfy.sh", "my-topic").send("Title", "Body")

    assert calls["url"] == "https://ntfy.sh/my-topic"
    assert calls["headers"]["Title"] == "Title"
    assert calls["content"] == b"Body"


def test_build_notifier_telegram_requires_creds() -> None:
    with pytest.raises(ValueError):
        build_notifier(make_config(NOTIFY_BACKEND="telegram"))


def test_build_notifier_ntfy_requires_topic() -> None:
    with pytest.raises(ValueError):
        build_notifier(make_config(NOTIFY_BACKEND="ntfy"))


def test_build_notifier_returns_configured_backend() -> None:
    telegram = build_notifier(make_config(TELEGRAM_BOT_TOKEN="t", TELEGRAM_CHAT_ID="1"))
    assert isinstance(telegram, TelegramNotifier)

    ntfy = build_notifier(make_config(NOTIFY_BACKEND="ntfy", NTFY_TOPIC="x"))
    assert isinstance(ntfy, NtfyNotifier)
