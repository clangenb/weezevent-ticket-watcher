from __future__ import annotations

from typing import Any

from weezwatcher.parser import parse_tiers
from weezwatcher.watcher import format_digest, summarize_tiers


def test_summary_groups_and_marks_availability(sample_payload: dict[str, Any]) -> None:
    tiers = parse_tiers(sample_payload)
    text = summarize_tiers(tiers)

    # Group headers and both availability states appear.
    assert "Parking & Transport:" in text
    assert "Resale - Super Early Bird — 163.9 CHF — sold out" in text
    assert "Resale - Phase 3 — 297.23 CHF — available (21 left)" in text


def test_digest_title_counts_available(sample_payload: dict[str, Any]) -> None:
    tiers = parse_tiers(sample_payload)
    title, message = format_digest(tiers)

    available = sum(1 for t in tiers if t.available)
    assert title == f"📋 Availability digest ({available}/{len(tiers)} available)"
    assert message == summarize_tiers(tiers)
