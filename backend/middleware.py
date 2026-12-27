from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi.responses import JSONResponse

from config import settings
from services.telemetry import telemetry_tracker


MAX_TRACKED_KEYS = 10_000
PRUNE_EVERY_N_REQUESTS = 250


class InMemoryRateLimitMiddleware:
    """Sliding-window rate limiter with stale-key eviction & telemetry recording.

    Production multi-worker deployments can also enforce limits at an API gateway
    or Redis. This middleware prevents unbounded key growth and only trusts
    X-Forwarded-For when TRUST_PROXY_HEADERS=true is explicitly enabled.
    """

    def __init__(self, app):
        self.app = app
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._request_counter = 0

    def _prune_stale_keys(self, cutoff: float) -> None:
        stale = [key for key, events in self._events.items() if not events or events[-1] <= cutoff]
        for key in stale:
            self._events.pop(key, None)
        if len(self._events) > MAX_TRACKED_KEYS:
            # Drop oldest active buckets first to keep memory strictly bounded.
            ordered = sorted(self._events.items(), key=lambda item: item[1][-1] if item[1] else 0.0)
            for key, _ in ordered[: len(self._events) - MAX_TRACKED_KEYS]:
                self._events.pop(key, None)

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status_holder = {"code": 500}

        async def send_with_telemetry(message):
            if message.get("type") == "http.response.start":
                status_holder["code"] = int(message.get("status", 200))
            await send(message)

        path = scope.get("path", "")
        if path in {"/", "/health", "/metrics", "/docs", "/redoc", "/openapi.json", "/api/v1/openapi.json"} or path.endswith("/openapi.json"):
            try:
                await self.app(scope, receive, send_with_telemetry)
            finally:
                telemetry_tracker.record_request((time.perf_counter() - started) * 1000.0, status_holder["code"])
            return

        client = scope.get("client")
        client_host = client[0] if client else "unknown"
        if settings.TRUST_PROXY_HEADERS:
            headers = dict(scope.get("headers") or [])
            forwarded = headers.get(b"x-forwarded-for", b"").decode("utf-8", errors="ignore").split(",")[0].strip()
            if forwarded:
                client_host = forwarded

        key = f"{client_host}:{path}"
        now = time.monotonic()
        cutoff = now - settings.RATE_LIMIT_WINDOW_SECONDS

        with self._lock:
            self._request_counter += 1
            if self._request_counter % PRUNE_EVERY_N_REQUESTS == 0 or len(self._events) > MAX_TRACKED_KEYS:
                self._prune_stale_keys(cutoff)
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            allowed = len(events) < settings.RATE_LIMIT_REQUESTS
            if allowed:
                events.append(now)

        if not allowed:
            status_holder["code"] = 429
            response = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry later."},
                headers={"Retry-After": str(settings.RATE_LIMIT_WINDOW_SECONDS)},
            )
            await response(scope, receive, send)
            telemetry_tracker.record_request((time.perf_counter() - started) * 1000.0, 429)
            return

        try:
            await self.app(scope, receive, send_with_telemetry)
        finally:
            telemetry_tracker.record_request((time.perf_counter() - started) * 1000.0, status_holder["code"])
