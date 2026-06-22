"""Domain types shared across the watcher."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Tier:
    """A single ticket rate (one row in the widget)."""

    name: str
    group: str
    price: float
    currency: str
    quantity_available: int

    @property
    def available(self) -> bool:
        """Weezevent exposes no boolean sold-out flag; derive it from stock."""
        return self.quantity_available > 0

    def matches(self, needles: list[str]) -> bool:
        """True if any watch substring (already lowercased) is in the name."""
        name = self.name.lower()
        return any(needle in name for needle in needles)
