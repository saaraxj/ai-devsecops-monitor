from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StartSystemSession(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sample_interval_seconds: float = Field(default=1.0, ge=0.2, le=60)


class SystemSessionInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    mode: Literal["system"] = "system"
    sample_interval_seconds: float
    started_at: str
    stopped_at: str | None
    state: Literal["running", "stopped", "terminated", "error", "interrupted"]
    error: str | None
    baseline_counters: dict
    counter_totals: dict
    counter_coverage: list[str]


class SystemMetricInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    timestamp: str
    elapsed_seconds: float | None
    cpu_percent: float | None
    per_core_percent: list[float | None]
    ram_total_bytes: int | None
    ram_used_bytes: int | None
    ram_available_bytes: int | None
    ram_percent: float | None
    network_bytes_sent: int | None
    network_bytes_recv: int | None
    network_packets_sent: int | None
    network_packets_recv: int | None
    network_errin: int | None
    network_errout: int | None
    network_dropin: int | None
    network_dropout: int | None
    upload_bytes_per_second: float | None
    download_bytes_per_second: float | None
    disk_read_bytes: int | None
    disk_write_bytes: int | None
    disk_read_count: int | None
    disk_write_count: int | None
    disk_read_bytes_per_second: float | None
    disk_write_bytes_per_second: float | None
    disk_busy_percent: float | None
    network_interfaces: dict
    disk_devices: dict
    storage: list[dict]
    session_deltas: dict
    warnings: list[str]


class SystemSessionPage(BaseModel):
    items: list[SystemSessionInfo]
    total: int
    offset: int
    limit: int


class SystemMetricPage(BaseModel):
    items: list[SystemMetricInfo]
    next_after_id: int
    limit: int
