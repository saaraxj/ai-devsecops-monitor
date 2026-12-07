"""On-demand read-only host snapshots, independent of persistent capture collectors."""

import time
from threading import Lock

import psutil

from app.db.models import utc_now
from app.monitoring.system import NETWORK_FIELDS, SOURCE_ERRORS, CounterTracker, storage_info


class HomeSnapshotService:
    cache_seconds = 5
    storage_seconds = 30
    max_interval = 15

    def __init__(self):
        # No collection, background task or database access until a GET is received.
        self.lock = Lock()
        self.cached = None
        self.at = None
        self.cpu_previous = None
        self.network = CounterTracker("Network", NETWORK_FIELDS)
        self.storage = []
        self.storage_at = None
        self.storage_timestamp = ""
        self.storage_warnings = []

    def sample(self):
        with self.lock:
            now = time.monotonic()
            if self.cached is not None and 0 <= now - self.at < self.cache_seconds:
                return self.cached
            elapsed = now - self.at if self.at is not None else None
            if elapsed is None or not 0 < elapsed <= self.max_interval:
                self.cpu_previous = None
                self.network.previous = None
            captured_at = utc_now()
            warnings = []
            cpu = self._cpu(warnings)
            try:
                ram = psutil.virtual_memory()
            except SOURCE_ERRORS:
                ram = None
                warnings.append("RAM measurements unavailable")
            try:
                sources = psutil.net_io_counters(pernic=True, nowrap=False)
                network = {
                    name: {field: getattr(row, field, None) for field in NETWORK_FIELDS}
                    for name, row in (sources or {}).items()
                }
            except SOURCE_ERRORS:
                network = None
            _, delta, interval, warning = self.network.update(network, now)
            if warning:
                warnings.append(warning)
            if cpu is None or delta is None:
                warnings.append("CPU and network rates need two valid snapshots within 15 seconds")
            if self.storage_at is None or now - self.storage_at >= self.storage_seconds:
                self.storage_warnings = []
                self.storage = storage_info(self.storage_warnings)
                self.storage_at = now
                self.storage_timestamp = utc_now()
            warnings.extend(self.storage_warnings)
            self.at = now
            self.cached = {
                "timestamp": captured_at,
                "storage_timestamp": self.storage_timestamp,
                "interval_seconds": elapsed
                if elapsed and 0 < elapsed <= self.max_interval
                else None,
                "cpu_percent": cpu,
                "ram_percent": getattr(ram, "percent", None),
                "ram_used_bytes": getattr(ram, "used", None),
                "ram_total_bytes": getattr(ram, "total", None),
                "upload_bytes_per_second": delta["bytes_sent"] / interval if delta else None,
                "download_bytes_per_second": delta["bytes_recv"] / interval if delta else None,
                "storage": self.storage,
                "warnings": list(dict.fromkeys(warnings)),
            }
            return self.cached

    def _cpu(self, warnings):
        try:
            current = psutil.cpu_times()
        except SOURCE_ERRORS:
            self.cpu_previous = None
            warnings.append("CPU counters unavailable")
            return None
        previous, self.cpu_previous = self.cpu_previous, current
        if previous is None or current._fields != previous._fields:
            return None
        # Same semantics as M2: guest time is already in user/nice; iowait is idle.
        changes = {
            field: getattr(current, field) - getattr(previous, field)
            for field in current._fields
            if field not in ("guest", "guest_nice")
        }
        total = sum(changes.values())
        if total <= 0 or any(value < 0 for value in changes.values()):
            warnings.append("CPU counters reset or interval unavailable; rebaselined")
            return None
        busy = total - changes.get("idle", 0) - changes.get("iowait", 0)
        return max(0.0, min(100.0, 100 * busy / total))
