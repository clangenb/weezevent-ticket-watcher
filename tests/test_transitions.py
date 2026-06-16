from __future__ import annotations

from weezwatcher.models import Tier
from weezwatcher.state import merge_state, newly_available


def tier(name: str, qty: int) -> Tier:
    return Tier(name=name, group="G", price=10.0, currency="CHF", quantity_available=qty)


def test_first_ever_sighting_available_fires() -> None:
    # Unseen tier that is available now -> notify once.
    fired = newly_available({}, [tier("Early Bird", 3)])
    assert [t.name for t in fired] == ["Early Bird"]


def test_sold_out_to_available_fires() -> None:
    fired = newly_available({"Early Bird": False}, [tier("Early Bird", 3)])
    assert [t.name for t in fired] == ["Early Bird"]


def test_already_available_does_not_refire() -> None:
    assert newly_available({"Early Bird": True}, [tier("Early Bird", 3)]) == []


def test_unavailable_never_fires() -> None:
    assert newly_available({}, [tier("Early Bird", 0)]) == []
    assert newly_available({"Early Bird": True}, [tier("Early Bird", 0)]) == []


def test_merge_state_records_current_availability() -> None:
    prev = {"Early Bird": False, "Other": True}
    state = merge_state(prev, [tier("Early Bird", 5)])
    assert state == {"Early Bird": True, "Other": True}


def test_merge_state_preserves_untouched_tiers() -> None:
    prev = {"Phase 1": True}
    # A tier not in this poll keeps its prior value (not treated as sold out).
    state = merge_state(prev, [tier("Phase 2", 0)])
    assert state == {"Phase 1": True, "Phase 2": False}


def test_match_is_case_insensitive_substring() -> None:
    t = tier("Resale - Super Early Bird", 0)
    assert t.matches(["early bird"]) is True
    assert t.matches(["phase 1"]) is False
    assert t.matches(["super early bird", "phase 2"]) is True
