"""A small in-memory limit for failed logins.

One client address and email pair may fail MAX_FAILURES times inside
WINDOW_SECONDS. After that the pair is blocked for BLOCK_SECONDS.
The count lives in one process: a restart clears it, and a second worker
does not see it. That is enough for one small API.
"""

import math
import time
from collections.abc import Callable

MAX_FAILURES = 5
WINDOW_SECONDS = 5 * 60
BLOCK_SECONDS = 15 * 60
MAX_TRACKED_KEYS = 1000


def key_for(client_host: str | None, email: str) -> str:
    return f"{client_host or 'unknown'}|{email.strip().lower()}"


class LoginLimiter:
    def __init__(
        self,
        max_failures: int = MAX_FAILURES,
        window_seconds: float = WINDOW_SECONDS,
        block_seconds: float = BLOCK_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.block_seconds = block_seconds
        self.clock = clock
        self._failures: dict[str, list[float]] = {}
        self._blocked_until: dict[str, float] = {}

    def retry_after(self, key: str) -> int:
        """Seconds left in a block, or 0 when the key may try again."""
        until = self._blocked_until.get(key)
        if until is None:
            return 0
        left = until - self.clock()
        if left <= 0:
            del self._blocked_until[key]
            return 0
        return max(1, math.ceil(left))

    def register_failure(self, key: str) -> None:
        now = self.clock()
        times = [
            seen
            for seen in self._failures.get(key, [])
            if now - seen < self.window_seconds
        ]
        times.append(now)
        if len(times) >= self.max_failures:
            self._blocked_until[key] = now + self.block_seconds
            self._failures.pop(key, None)
        else:
            self._failures[key] = times
        self._prune(now)

    def reset(self, key: str) -> None:
        """A good password forgets the earlier failures of this key."""
        self._failures.pop(key, None)

    def reset_all(self) -> None:
        self._failures.clear()
        self._blocked_until.clear()

    def _prune(self, now: float) -> None:
        if len(self._failures) < MAX_TRACKED_KEYS:
            return
        self._failures = {
            key: [seen for seen in times if now - seen < self.window_seconds]
            for key, times in self._failures.items()
        }
        self._failures = {key: times for key, times in self._failures.items() if times}


limiter = LoginLimiter()
