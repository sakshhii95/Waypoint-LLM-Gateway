import time
from typing import Callable


class TokenBucketLimiter:
    def __init__(
        self,
        capacity: int = 5,
        refill_per_sec: float = 1.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.capacity = capacity              # max burst size
        self.refill_per_sec = refill_per_sec  # tokens added per second
        self.clock = clock                    # injectable so tests can fake time
        self._buckets: dict[str, tuple[float, float]] = {}  # key -> (tokens, last_time)

    def allow(self, key: str) -> tuple[bool, float]:
        """Return (allowed, seconds_to_wait_if_blocked)."""
        now = self.clock()
        tokens, last = self._buckets.get(key, (float(self.capacity), now))
        tokens = min(self.capacity, tokens + (now - last) * self.refill_per_sec)
        if tokens >= 1:
            self._buckets[key] = (tokens - 1, now)
            return True, 0.0
        self._buckets[key] = (tokens, now)
        return False, (1 - tokens) / self.refill_per_sec