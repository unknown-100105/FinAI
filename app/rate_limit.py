"""Small, dependency-free rate limiting for FinAI's local API.

The limiter is process-local and intended as a safety guard for the single-user
loopback demo. It is not a distributed or proxy-aware production limiter.
"""
from __future__ import annotations

import math
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


DEFAULT_REQUESTS_PER_MINUTE = 120
DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_CLIENTS = 2048
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def configured_requests_per_minute() -> int:
    """Read the limit; zero disables it, invalid/negative values use the default."""
    raw = os.getenv("FINAI_RATE_LIMIT_PER_MINUTE")
    if raw is None:
        return DEFAULT_REQUESTS_PER_MINUTE
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return DEFAULT_REQUESTS_PER_MINUTE
    return value if value >= 0 else DEFAULT_REQUESTS_PER_MINUTE


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after: int = 0


class SlidingWindowLimiter:
    """Per-key sliding-window limiter with a bounded client-key cache."""

    def __init__(
        self,
        limit: int = DEFAULT_REQUESTS_PER_MINUTE,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_clients: int = DEFAULT_MAX_CLIENTS,
    ) -> None:
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if max_clients <= 0:
            raise ValueError("max_clients must be positive")
        if limit < 0:
            raise ValueError("limit cannot be negative")
        self.limit = limit
        self.window_seconds = float(window_seconds)
        self.max_clients = max_clients
        self._buckets: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> RateLimitDecision:
        if self.limit == 0:
            return RateLimitDecision(True, 0, 0)
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        client_key = str(key or "unknown")

        with self._lock:
            bucket = self._buckets.get(client_key)
            if bucket is None:
                if len(self._buckets) >= self.max_clients:
                    # Prune stale clients before deciding whether to fail closed.
                    stale = [
                        candidate for candidate, timestamps in self._buckets.items()
                        if not timestamps or timestamps[-1] <= cutoff
                    ]
                    for candidate in stale:
                        self._buckets.pop(candidate, None)
                if len(self._buckets) >= self.max_clients:
                    return RateLimitDecision(False, 0, max(1, math.ceil(self.window_seconds)))
                bucket = deque()
                self._buckets[client_key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.limit:
                retry_after = max(1, math.ceil(self.window_seconds - (current - bucket[0])))
                return RateLimitDecision(False, 0, retry_after)

            bucket.append(current)
            return RateLimitDecision(True, self.limit - len(bucket), 0)


class LocalRateLimitMiddleware(BaseHTTPMiddleware):
    """Limit mutating /api requests by the direct peer IP (never X-Forwarded-For)."""

    def __init__(
        self,
        app,
        limit: int = DEFAULT_REQUESTS_PER_MINUTE,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_clients: int = DEFAULT_MAX_CLIENTS,
    ) -> None:
        super().__init__(app)
        self.limiter = SlidingWindowLimiter(limit, window_seconds, max_clients)

    async def dispatch(self, request, call_next):
        is_api_write = (
            request.url.path.startswith("/api/")
            and request.method.upper() in MUTATING_METHODS
        )
        if not is_api_write or self.limiter.limit == 0:
            return await call_next(request)

        # Avoid trusting spoofable forwarding headers. For the documented local
        # loopback launcher, the direct peer is the only useful client identity.
        peer = request.client.host if request.client else "unknown"
        decision = self.limiter.check(peer)
        if not decision.allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Request rate limit exceeded. Try again shortly.",
                    "code": "RATE_LIMITED",
                    "retry_after_seconds": decision.retry_after,
                },
                headers={
                    "Retry-After": str(decision.retry_after),
                    "RateLimit-Limit": str(self.limiter.limit),
                    "RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["RateLimit-Limit"] = str(self.limiter.limit)
        response.headers["RateLimit-Remaining"] = str(decision.remaining)
        return response
