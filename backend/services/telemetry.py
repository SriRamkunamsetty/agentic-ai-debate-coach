"""Lightweight thread-safe in-process telemetry tracker for Admin dashboard & ops."""

from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Any, Dict


class TelemetryTracker:
    def __init__(self, max_samples: int = 500) -> None:
        self._lock = Lock()
        self._started_at = time.time()
        self._started_monotonic = time.monotonic()
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self._total_requests = 0
        self._error_5xx_count = 0

    def record_request(self, duration_ms: float, status_code: int) -> None:
        with self._lock:
            self._total_requests += 1
            if status_code >= 500:
                self._error_5xx_count += 1
            self._latencies_ms.append(max(0.0, float(duration_ms)))

    def get_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            uptime_seconds = round(max(0.0, time.monotonic() - self._started_monotonic), 1)
            total = self._total_requests
            errors = self._error_5xx_count
            samples = list(self._latencies_ms)

        uptime_percentage = round(((total - errors) / total) * 100.0, 2) if total > 0 else 100.0
        avg_latency = round(sum(samples) / len(samples), 2) if samples else 0.0
        p95_latency = 0.0
        if samples:
            ordered = sorted(samples)
            idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
            p95_latency = round(ordered[idx], 2)

        return {
            "started_at": self._started_at,
            "uptime_seconds": uptime_seconds,
            "uptime_percentage": uptime_percentage,
            "total_requests": total,
            "error_5xx_count": errors,
            "avg_latency_ms": avg_latency,
            "p95_latency_ms": p95_latency,
        }


telemetry_tracker = TelemetryTracker()
