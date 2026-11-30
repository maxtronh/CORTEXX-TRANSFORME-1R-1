"""Injectable clock so time-dependent behavior is deterministic in tests."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    """Returns timezone-aware UTC timestamps."""

    def now(self) -> datetime: ...


class UTCClock:
    """Wall-clock UTC implementation."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class FixedClock:
    """Deterministic clock returning the same UTC instant every call."""

    def __init__(self, value: datetime) -> None:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        self._value = value

    def now(self) -> datetime:
        return self._value
