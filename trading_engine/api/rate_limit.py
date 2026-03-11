"""Lightweight in-memory rate limiter middleware for FastAPI."""

import time
from collections import defaultdict

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token-bucket rate limiter keyed by client IP.

    Args:
        app: ASGI application.
        requests_per_minute: Max requests per minute per IP (default 120).
        burst: Extra burst capacity above the per-minute rate (default 20).
    """

    def __init__(self, app, requests_per_minute: int = 120, burst: int = 20) -> None:
        super().__init__(app)
        self.rate = requests_per_minute / 60.0  # tokens per second
        self.burst = burst
        self.max_tokens = requests_per_minute + burst
        self._buckets: dict[str, tuple[float, float]] = {}  # ip -> (tokens, last_time)

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _consume(self, ip: str) -> bool:
        """Try to consume one token. Returns True if allowed."""
        now = time.monotonic()
        tokens, last = self._buckets.get(ip, (self.max_tokens, now))

        # Refill tokens since last request
        elapsed = now - last
        tokens = min(self.max_tokens, tokens + elapsed * self.rate)

        if tokens >= 1.0:
            self._buckets[ip] = (tokens - 1.0, now)
            return True

        self._buckets[ip] = (tokens, now)
        return False

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip rate limiting for health checks and WebSocket upgrades
        if request.url.path in ("/health", "/ws"):
            return await call_next(request)

        ip = self._get_client_ip(request)
        if not self._consume(ip):
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too Many Requests",
                    "detail": "Rate limit exceeded. Please slow down.",
                    "code": "RATE_LIMITED",
                },
                headers={"Retry-After": "5"},
            )

        response = await call_next(request)
        return response
