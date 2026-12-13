"""Bounded per-process sliding windows for API clients."""
from collections import OrderedDict, deque
from time import monotonic


class RateLimiter:
    def __init__(self, limit: int, *, max_clients: int = 4096):
        self.limit = max(0, limit)
        self.max_clients = max_clients
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def allow(self, client: str) -> bool:
        # The middleware calls this synchronously before its first await.
        now = monotonic()
        cutoff = now - 60
        while self._buckets:
            oldest = next(iter(self._buckets.values()))
            if oldest[-1] > cutoff:
                break
            self._buckets.popitem(last=False)

        if self.limit == 0:
            return False
        bucket = self._buckets.get(client)
        if bucket is None:
            # Refuse new buckets at capacity instead of evicting active limits.
            if len(self._buckets) >= self.max_clients:
                return False
            bucket = self._buckets[client] = deque()
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(now)
        self._buckets.move_to_end(client)
        return True
