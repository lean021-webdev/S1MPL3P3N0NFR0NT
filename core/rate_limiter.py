from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

import config


class RateLimiter:
    def __init__(self, max_requests_per_minute: int | None = None):
        self.max_requests = max_requests_per_minute or config.MAX_REQUESTS_PER_MINUTE
        self.requests: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.RLock()

    def wait(self, domain: str) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                queue = self.requests[domain]

                while queue and now - queue[0] > 60:
                    queue.popleft()

                if len(queue) < self.max_requests:
                    queue.append(now)
                    return

                sleep_time = max(0.0, 60 - (now - queue[0]))

            if sleep_time > 0:
                time.sleep(min(sleep_time, 60.0))
