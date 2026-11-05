from math import isfinite

import psutil
from pydantic import ValidationError

from app.schemas.monitoring import ProcessInfo


def list_processes() -> list[ProcessInfo]:
    result = []
    for process in psutil.process_iter(["pid", "name", "create_time", "username"], ad_value=None):
        try:
            # Windows system/protected processes can expose partial metadata.
            # Validate required fields and identity without requiring a username.
            info = ProcessInfo.model_validate(process.info)
            if (
                info.pid > 0
                and info.name.strip()
                and isfinite(info.create_time)
                and info.create_time > 0
            ):
                result.append(info)
        except (psutil.NoSuchProcess, psutil.AccessDenied, ValidationError):
            continue
    return sorted(result, key=lambda p: (p.name.casefold(), p.pid))


def open_process(pid: int, expected_create_time: float | None = None) -> psutil.Process:
    process = psutil.Process(pid)
    if expected_create_time is not None and process.create_time() != expected_create_time:
        raise ProcessLookupError("PID has been reused; refresh the process list")
    if not process.is_running() or process.status() == psutil.STATUS_ZOMBIE:
        raise psutil.NoSuchProcess(pid)
    # The initial value is intentionally discarded. The first emitted CPU sample
    # covers the first full configured interval, using this same Process instance.
    process.cpu_percent(interval=None)
    process.memory_info()
    process.num_threads()
    return process


def read_sample(process: psutil.Process, create_time: float) -> dict:
    # A fresh instance avoids psutil's cached creation-time value for PID reuse.
    if psutil.Process(process.pid).create_time() != create_time or not process.is_running():
        raise psutil.NoSuchProcess(process.pid)
    with process.oneshot():
        status = process.status()
        if status == psutil.STATUS_ZOMBIE:
            raise psutil.NoSuchProcess(process.pid)
        try:
            io = process.io_counters()
        except (psutil.Error, OSError, NotImplementedError):
            io = None
        return {
            "cpu_percent": process.cpu_percent(interval=None),
            "rss_bytes": process.memory_info().rss,
            "threads": process.num_threads(),
            "process_status": status,
            **{
                f"io_{field}": getattr(io, field, None)
                for field in ("read_bytes", "write_bytes", "read_count", "write_count")
            },
        }
