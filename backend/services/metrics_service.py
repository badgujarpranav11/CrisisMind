"""CrisisMind 3.0 - Operational Metrics & Diagnostics Collector (Phase 7).

Maintains thread-safe in-memory metrics on API volume, latency distributions,
error rates, and dependency states.
"""

from collections import deque
from datetime import datetime, timezone
import threading
import time
from typing import Any


class MetricsCollector:
    """Thread-safe operational telemetry collector for CrisisMind backend."""

    def __init__(self, latency_window_size: int = 500) -> None:
        self._lock = threading.Lock()
        self.start_time = time.time()
        self.total_requests = 0
        self.total_errors = 0
        self.status_counts: dict[int, int] = {}
        self.path_counts: dict[str, int] = {}
        self.recent_latencies: deque[float] = deque(maxlen=latency_window_size)
        self.last_request_time: float | None = None

    def record_request(self, method: str, path: str, status_code: int, duration_ms: float) -> None:
        """Record telemetry for a single HTTP transaction."""
        with self._lock:
            self.total_requests += 1
            if status_code >= 400:
                self.total_errors += 1

            self.status_counts[status_code] = self.status_counts.get(status_code, 0) + 1
            # Normalize path to prevent cardinal explosion on dynamic paths
            normalized_path = self._normalize_path(path)
            self.path_counts[normalized_path] = self.path_counts.get(normalized_path, 0) + 1

            self.recent_latencies.append(duration_ms)
            self.last_request_time = time.time()

    def get_summary(self) -> dict[str, Any]:
        """Return operational snapshot with latency statistics and error rates."""
        with self._lock:
            uptime = round(time.time() - self.start_time, 2)
            latencies = list(self.recent_latencies)
            sample_count = len(latencies)

            avg_latency = round(sum(latencies) / sample_count, 2) if sample_count > 0 else 0.0
            sorted_lat = sorted(latencies)
            p50_latency = round(sorted_lat[int(sample_count * 0.50)], 2) if sample_count > 0 else 0.0
            p95_latency = round(sorted_lat[int(sample_count * 0.95)], 2) if sample_count > 0 else 0.0
            max_latency = round(max(latencies), 2) if sample_count > 0 else 0.0

            error_rate = (
                round((self.total_errors / self.total_requests) * 100, 2)
                if self.total_requests > 0
                else 0.0
            )

            last_req_iso = (
                datetime.fromtimestamp(self.last_request_time, tz=timezone.utc).isoformat()
                if self.last_request_time
                else None
            )

            return {
                "uptime_seconds": uptime,
                "total_requests": self.total_requests,
                "total_errors": self.total_errors,
                "error_rate_pct": error_rate,
                "latency_stats_ms": {
                    "sample_count": sample_count,
                    "avg": avg_latency,
                    "p50": p50_latency,
                    "p95": p95_latency,
                    "max": max_latency,
                },
                "status_counts": dict(self.status_counts),
                "top_paths": dict(sorted(self.path_counts.items(), key=lambda x: x[1], reverse=True)[:10]),
                "last_request_time": last_req_iso,
            }

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Strip individual IDs from paths to aggregate counts cleanly."""
        parts = path.strip("/").split("/")
        clean_parts = []
        for part in parts:
            if part.isdigit():
                clean_parts.append("{id}")
            elif part.startswith("cm-") or len(part) > 30:
                clean_parts.append("{token}")
            else:
                clean_parts.append(part)
        return "/" + "/".join(clean_parts) if clean_parts else "/"


# Global singleton collector
global_metrics = MetricsCollector()
