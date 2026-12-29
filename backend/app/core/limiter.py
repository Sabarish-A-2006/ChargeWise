from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 180, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int | None = None) -> tuple[bool, int]:
        cap = limit if limit is not None else self.max_requests
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= cap:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 180, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.limiter = SlidingWindowRateLimiter(max_requests=max_requests, window_seconds=window_seconds)
        self.auth_limit = max(25, min(60, max_requests // 3))

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/ws") or path in ("/api/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth_write = path.startswith("/api/auth/") and request.method == "POST"
        key = f"{client_ip}:{'auth' if is_auth_write else 'api'}"
        limit = self.auth_limit if is_auth_write else self.limiter.max_requests

        allowed, retry_after = self.limiter.allow(key, limit=limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down and try again."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
