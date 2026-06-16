from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURE = Path(__file__).parent.parent / "discovery" / "sample_widget_response.json"


@pytest.fixture
def sample_payload() -> dict[str, Any]:
    """The real widget response captured during discovery (no network)."""
    data: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return data
