"""Pluggable notification backends.

A backend just needs a ``send(title, message)`` method, so adding another
channel (email, Slack, ...) is a small class plus one line in ``build_notifier``.
"""

from __future__ import annotations

from typing import Protocol

import httpx

from .config import Config


class Notifier(Protocol):
    def send(self, title: str, message: str) -> None: ...


class TelegramNotifier:
    """Send via the Telegram Bot API (sendMessage)."""

    def __init__(self, bot_token: str, chat_id: str, timeout: float = 15.0) -> None:
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self._chat_id = chat_id
        self._timeout = timeout

    def send(self, title: str, message: str) -> None:
        response = httpx.post(
            self._url,
            json={
                "chat_id": self._chat_id,
                "text": f"{title}\n\n{message}",
                "disable_web_page_preview": False,
            },
            timeout=self._timeout,
        )
        response.raise_for_status()


class NtfyNotifier:
    """Send via ntfy.sh (or a self-hosted ntfy server): POST to a topic URL."""

    def __init__(self, server: str, topic: str, timeout: float = 15.0) -> None:
        self._url = f"{server.rstrip('/')}/{topic}"
        self._timeout = timeout

    def send(self, title: str, message: str) -> None:
        response = httpx.post(
            self._url,
            content=message.encode("utf-8"),
            headers={"Title": title},
            timeout=self._timeout,
        )
        response.raise_for_status()


def build_notifier(config: Config) -> Notifier:
    """Construct the configured backend, validating its required credentials."""
    if config.notify_backend == "telegram":
        if not (config.telegram_bot_token and config.telegram_chat_id):
            raise ValueError("Telegram backend needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
        return TelegramNotifier(config.telegram_bot_token, config.telegram_chat_id)
    if config.notify_backend == "ntfy":
        if not config.ntfy_topic:
            raise ValueError("ntfy backend needs NTFY_TOPIC")
        return NtfyNotifier(config.ntfy_server, config.ntfy_topic)
    raise ValueError(f"Unknown NOTIFY_BACKEND: {config.notify_backend!r}")
