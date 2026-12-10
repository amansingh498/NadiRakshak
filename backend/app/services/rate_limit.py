import threading
import time


class LoginRateLimiter:
    """In-memory login failure tracker with exponential backoff."""

    def __init__(
        self,
        max_free_attempts: int = 5,
        base_backoff_seconds: int = 5,
        max_backoff_seconds: int = 300,
    ) -> None:
        self._max_free_attempts = max_free_attempts
        self._base_backoff_seconds = base_backoff_seconds
        self._max_backoff_seconds = max_backoff_seconds
        self._lock = threading.Lock()
        # key -> (failures, blocked_until_monotonic)
        self._state: dict[str, tuple[int, float]] = {}

    def check_allowed(self, key: str) -> int:
        """Return 0 if allowed, or remaining retry-after seconds if rate-limited."""
        now = time.monotonic()
        with self._lock:
            failures, blocked_until = self._state.get(key, (0, 0.0))
            if blocked_until > now:
                return max(1, int(blocked_until - now))
            return 0

    def record_failure(self, key: str) -> int:
        """Record a failed login attempt and return backoff seconds (0 if still within free attempts)."""
        now = time.monotonic()
        with self._lock:
            failures, _ = self._state.get(key, (0, 0.0))
            failures += 1
            if failures >= self._max_free_attempts:
                exponent = failures - self._max_free_attempts
                backoff = int(
                    min(self._max_backoff_seconds, self._base_backoff_seconds * (2**exponent))
                )
                self._state[key] = (failures, now + backoff)
                return backoff
            self._state[key] = (failures, 0.0)
            return 0

    def reset(self, key: str) -> None:
        """Clear failure count on successful login."""
        with self._lock:
            self._state.pop(key, None)


login_rate_limiter = LoginRateLimiter()


class SlidingWindowRateLimiter:
    """In-memory sliding-window rate limiter for public and write endpoints."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            timestamps = [t for t in self._hits.get(key, []) if t > cutoff]
            if len(timestamps) >= self._max_requests:
                retry_after = max(1, int(self._window_seconds - (now - timestamps[0])))
                self._hits[key] = timestamps
                return False, retry_after
            timestamps.append(now)
            self._hits[key] = timestamps
            return True, 0

    def reset_all(self) -> None:
        with self._lock:
            self._hits.clear()


public_rate_limiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)
write_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
