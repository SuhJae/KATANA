from __future__ import annotations

import asyncio
import time

from .exceptions import BithumbRateLimitError


class RateLimiter:
    """Simple async token bucket limiter for REST traffic."""

    def __init__(self, rate_per_second: float, capacity: int | None = None, max_wait: float = 5.0):
        self.rate = rate_per_second
        self.capacity = capacity or int(rate_per_second)
        self.tokens = float(self.capacity)
        self.updated_at = time.monotonic()
        self.lock = asyncio.Lock()
        self.max_wait = max_wait

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self.updated_at
        self.updated_at = now
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)

    async def acquire(self) -> None:
        deadline = time.monotonic() + self.max_wait
        while True:
            async with self.lock:
                self._refill()
                if self.tokens >= 1:
                    self.tokens -= 1
                    return
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BithumbRateLimitError("Rate limit wait time exceeded")
            await asyncio.sleep(0.01)
