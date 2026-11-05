"""Real host measurements; missing sources never become synthetic zero samples."""

import time
from math import isfinite
from pathlib import Path

import psutil

NETWORK_FIELDS = (
    "bytes_sent",
    "bytes_recv",
    "packets_sent",
    "packets_recv",
    "errin",
    "errout",
    "dropin",
    "dropout",
)
DISK_FIELDS = ("read_bytes", "write_bytes", "read_count", "write_count")
SOURCE_ERRORS = (OSError, psutil.Error, NotImplementedError)


class CounterTracker:
    """Accumulate known intervals. Reset/wrap/topology gaps require a new baseline."""

    def __init__(self, name: str, fields: tuple[str, ...]):
        self.name, self.fields = name, fields
        self.previous = None
        self.at = None
        self.totals = dict.fromkeys(fields)
        self.coverage: list[str] = []

    def update(self, counters: dict | None, now: float):
        previous, at = self.previous, self.at
        self.previous, self.at = counters, now
        raw = {field: None for field in self.fields}
        reason = None
        if not counters or any(
            not isinstance(device.get(field), int) or device[field] < 0
            for device in counters.values()
            for field in self.fields
        ):
            self.previous = None
            reason = f"{self.name} counters unavailable"
        else:
            raw = {
                field: sum(device[field] for device in counters.values()) for field in self.fields
            }
            if previous is None:
                for field in self.fields:
                    if self.totals[field] is None:
                        self.totals[field] = 0
            elif not isfinite(now - at) or now <= at:
                reason = f"{self.name} elapsed interval invalid; rebaselined"
            elif counters.keys() != previous.keys():
                reason = f"{self.name} devices changed; rebaselined"
            elif any(
                counters[name][field] < previous[name][field]
                for name in counters
                for field in self.fields
            ):
                reason = f"{self.name} counter reset or wrap; rebaselined"
            else:
                delta = {
                    field: sum(counters[name][field] - previous[name][field] for name in counters)
                    for field in self.fields
                }
                for field, value in delta.items():
                    self.totals[field] += value
                return raw, delta, now - at, None
        if reason and reason not in self.coverage:
            self.coverage.append(reason)
        return raw, None, None, reason


def storage_info(warnings: list[str]) -> list[dict]:
    try:
        partitions = psutil.disk_partitions(all=False)
    except SOURCE_ERRORS:
        warnings.append("Storage partitions unavailable")
        partitions = []
    mounts = {part.mountpoint for part in partitions if part.fstype and "cdrom" not in part.opts}
    if not mounts:
        mounts = {Path.cwd().anchor}
    result = []
    for mount in sorted(mounts):
        try:
            usage = psutil.disk_usage(mount)
            result.append(
                {
                    "mountpoint": mount,
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                    "used_percent": usage.percent,
                }
            )
        except SOURCE_ERRORS:
            warnings.append(f"Storage unavailable: {mount}")
            result.append(
                {
                    "mountpoint": mount,
                    "total_bytes": None,
                    "used_bytes": None,
                    "free_bytes": None,
                    "used_percent": None,
                }
            )
    return result


def system_info() -> dict:
    warnings = []
    try:
        interfaces = [
            {"name": name, "is_up": stats.isup, "speed_mbps": stats.speed}
            for name, stats in sorted(psutil.net_if_stats().items())
        ]
    except SOURCE_ERRORS:
        interfaces = []
        warnings.append("Network interface information unavailable")
    return {
        "scope": "system-wide",
        "interfaces": interfaces,
        "storage": storage_info(warnings),
        "warnings": warnings,
    }


class SystemCollector:
    def __init__(self):
        self.network = CounterTracker("Network", NETWORK_FIELDS)
        self.disk = CounterTracker("Disk", DISK_FIELDS)
        self.cpu_previous = None
        self.at = None
        self.disk_previous = None
        # Prime all sources on Start, before a sample is emitted.
        initial = self.sample()
        self.baseline = {"network": initial["network_interfaces"], "disk": initial["disk_devices"]}

    @property
    def totals(self):
        return {"network": dict(self.network.totals), "disk": dict(self.disk.totals)}

    @property
    def coverage(self):
        return list(self.network.coverage + self.disk.coverage)

    def _cpu(self, warnings):
        try:
            current = psutil.cpu_times(percpu=True)
        except SOURCE_ERRORS:
            current = None
            warnings.append("CPU counters unavailable")
        previous, self.cpu_previous = self.cpu_previous, current
        if not current or not previous or len(current) != len(previous):
            if previous and current:
                warnings.append("CPU topology changed; rebaselined")
            return None, [None] * len(current or [])
        cores, busy_sum, total_sum = [], 0.0, 0.0
        for before, after in zip(previous, current, strict=True):
            # Linux guest time is already included in user/nice; iowait is idle.
            fields = [field for field in after._fields if field not in ("guest", "guest_nice")]
            changes = {field: getattr(after, field) - getattr(before, field) for field in fields}
            total = sum(changes.values())
            if total <= 0 or any(value < 0 for value in changes.values()):
                cores.append(None)
                continue
            busy = total - changes.get("idle", 0) - changes.get("iowait", 0)
            cores.append(max(0.0, min(100.0, 100 * busy / total)))
            busy_sum += busy
            total_sum += total
        if any(value is None for value in cores):
            warnings.append("CPU interval unavailable; rebaselined")
            return None, cores
        return (max(0.0, min(100.0, 100 * busy_sum / total_sum)) if total_sum else None), cores

    def _counters(self, source, fields, warnings, name):
        try:
            values = source()
            if values:
                return {
                    key: {field: getattr(value, field, None) for field in fields}
                    for key, value in values.items()
                }
        except SOURCE_ERRORS:
            pass
        warnings.append(f"{name} counters unavailable")
        return None

    def sample(self) -> dict:
        warnings = []
        now = time.monotonic()
        elapsed = now - self.at if self.at is not None and now > self.at else None
        self.at = now
        cpu, cores = self._cpu(warnings)
        try:
            memory = psutil.virtual_memory()
        except SOURCE_ERRORS:
            memory = None
            warnings.append("RAM metrics unavailable")
        network = self._counters(
            lambda: psutil.net_io_counters(pernic=True, nowrap=False),
            NETWORK_FIELDS,
            warnings,
            "Network",
        )
        disks = self._counters(
            lambda: psutil.disk_io_counters(perdisk=True, nowrap=False),
            (*DISK_FIELDS, "busy_time"),
            warnings,
            "Disk",
        )
        net_raw, net_delta, net_elapsed, net_warning = self.network.update(network, now)
        disk_raw, disk_delta, disk_elapsed, disk_warning = self.disk.update(disks, now)
        warnings.extend(
            warning
            for warning in (net_warning, disk_warning)
            if warning and warning not in warnings
        )
        busy = None
        previous, self.disk_previous = self.disk_previous, disks
        if disks and previous and disk_delta and disks.keys() == previous.keys():
            changes = [
                disks[name]["busy_time"] - previous[name]["busy_time"]
                for name in disks
                if disks[name]["busy_time"] is not None and previous[name]["busy_time"] is not None
            ]
            if len(changes) == len(disks) and all(value >= 0 for value in changes):
                busy = min(100.0, 100 * sum(changes) / len(changes) / (disk_elapsed * 1000))
        if busy is None:
            warnings.append("Disk busy percentage unavailable")
        return {
            "elapsed_seconds": elapsed,
            "cpu_percent": cpu,
            "per_core_percent": cores,
            **{
                f"ram_{key}": getattr(memory, attr, None)
                for key, attr in (
                    ("total_bytes", "total"),
                    ("used_bytes", "used"),
                    ("available_bytes", "available"),
                    ("percent", "percent"),
                )
            },
            **{f"network_{field}": value for field, value in net_raw.items()},
            "upload_bytes_per_second": net_delta["bytes_sent"] / net_elapsed if net_delta else None,
            "download_bytes_per_second": net_delta["bytes_recv"] / net_elapsed
            if net_delta
            else None,
            **{f"disk_{field}": value for field, value in disk_raw.items()},
            "disk_read_bytes_per_second": disk_delta["read_bytes"] / disk_elapsed
            if disk_delta
            else None,
            "disk_write_bytes_per_second": disk_delta["write_bytes"] / disk_elapsed
            if disk_delta
            else None,
            "disk_busy_percent": busy,
            "network_interfaces": network or {},
            "disk_devices": disks or {},
            "storage": storage_info(warnings),
            "session_deltas": self.totals,
            "warnings": list(dict.fromkeys(warnings)),
        }
