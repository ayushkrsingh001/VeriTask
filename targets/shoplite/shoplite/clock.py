"""Deterministic injectable clock for ShopLite."""

from __future__ import annotations

from datetime import datetime, timedelta


class Clock:
    """Injectable deterministic clock."""

    def __init__(self, now: datetime | None = None) -> None:
        """Initialize the clock at the given datetime or 2025-01-01T00:00:00."""
        self._now = now if now is not None else datetime(2025, 1, 1, 0, 0, 0)

    def now(self) -> datetime:
        """Return the current deterministic timestamp."""
        return self._now

    def advance(self, **kwargs: int) -> None:
        """Advance the clock by timedelta keyword arguments."""
        self._now = self._now + timedelta(**kwargs)
