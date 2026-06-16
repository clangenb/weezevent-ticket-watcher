from __future__ import annotations

from typing import Any

from weezwatcher.parser import parse_tiers


def test_parses_all_tiers_from_sample(sample_payload: dict[str, Any]) -> None:
    tiers = parse_tiers(sample_payload)
    by_name = {t.name: t for t in tiers}

    # The festival group plus parking/transport are all flattened in.
    assert "Resale - Super Early Bird" in by_name
    assert "Resale - Phase 3" in by_name
    assert len(tiers) == 9


def test_sold_out_vs_available(sample_payload: dict[str, Any]) -> None:
    by_name = {t.name: t for t in parse_tiers(sample_payload)}

    super_early = by_name["Resale - Super Early Bird"]
    assert super_early.quantity_available == 0
    assert super_early.available is False
    assert super_early.price == 163.9
    assert super_early.currency == "CHF"

    phase3 = by_name["Resale - Phase 3"]
    assert phase3.quantity_available == 21
    assert phase3.available is True


def test_group_name_is_populated(sample_payload: dict[str, Any]) -> None:
    by_name = {t.name: t for t in parse_tiers(sample_payload)}
    assert "Festival Ticket" in by_name["Resale - Phase 1"].group


def test_missing_structure_returns_empty() -> None:
    assert parse_tiers({}) == []
    assert parse_tiers({"first_step": {"data": {}}}) == []
    assert parse_tiers({"first_step": {"data": {"other": {}}}}) == []


def test_locates_container_under_varying_key() -> None:
    # The rates container is found by structure, not by a hardcoded key name.
    payload = {
        "first_step": {
            "data": {
                "some-other-step-name": {
                    "event": {"currency": "EUR"},
                    "rates_with_group": [
                        {
                            "name": "G",
                            "rates": [{"name": "T", "price": 10, "quantity_available": 2}],
                        }
                    ],
                }
            }
        }
    }
    tiers = parse_tiers(payload)
    assert len(tiers) == 1
    assert tiers[0].name == "T"
    assert tiers[0].currency == "EUR"
    assert tiers[0].available is True
