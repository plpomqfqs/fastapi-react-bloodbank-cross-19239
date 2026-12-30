"""Service clock anchored at the synthetic fixture epoch.

Expiry and hold behaviour must reproduce on any machine, so the service
does not read the wall clock directly. The clock starts at the fixture
epoch and advances with real elapsed time, which keeps a running stack
moving forward while every fresh process begins from the same instant.
Automated checks may pin the clock to a fixed moment with set().
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from seed_bloodbank import FIXTURE_EPOCH


class Clock:
    """Fixture epoch clock that advances with real elapsed time."""

    def __init__(self, epoch: datetime = FIXTURE_EPOCH):
        self._epoch = epoch
        self._started = time.monotonic()
        self._pinned: datetime | None = None

    def now(self) -> datetime:
        if self._pinned is not None:
            return self._pinned
        return self._epoch + timedelta(seconds=time.monotonic() - self._started)

    def set(self, moment: datetime) -> None:
        """Pin the clock, treating naive values as UTC."""
        self._pinned = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)

    def clear(self) -> None:
        """Release a pinned clock back to elapsed time tracking."""
        self._pinned = None

    @property
    def pinned(self) -> bool:
        return self._pinned is not None

    def describe(self) -> dict:
        return {"now": isoformat(self.now()), "pinned": self.pinned}


def isoformat(moment: datetime) -> str:
    """Render an aware datetime in the wire format used across the API."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat()


def parse_iso(value: str) -> datetime:
    """Parse an ISO timestamp, accepting a trailing Z designator."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
