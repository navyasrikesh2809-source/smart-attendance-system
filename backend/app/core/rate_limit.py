"""Small process-local token bucket for sensitive endpoints."""

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowLimiter:
    """Limit calls from a client within a rolling time window."""

    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        """Create a limiter with a maximum event count per time window."""
        self.limit = limit
        self.window_seconds = window_seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Record a call and report whether it is within the configured limit."""
        current = time.monotonic() if now is None else now
        with self._lock:
            events = self.events[key]
            while events and current - events[0] >= self.window_seconds:
                events.popleft()
            if len(events) >= self.limit:
                return False
            events.append(current)
            return True
