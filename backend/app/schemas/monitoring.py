from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StartSession(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    pid: int = Field(gt=0, le=2**32 - 1)
    process_create_time: float | None = Field(default=None, gt=0)
    sample_interval_seconds: float = Field(default=1.0, ge=0.2, le=60)


class ProcessInfo(BaseModel):
    pid: int
    name: str
    create_time: float
    username: str | None = None


class SessionInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    pid: int
    process_name: str
    process_create_time: float
    sample_interval_seconds: float
    started_at: str
    stopped_at: str | None
    state: Literal["running", "stopped", "terminated", "error", "interrupted"]
    error: str | None


class MetricInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    timestamp: str
    cpu_percent: float
    rss_bytes: int
    threads: int
    process_status: str
    io_read_bytes: int | None = None
    io_write_bytes: int | None = None
    io_read_count: int | None = None
    io_write_count: int | None = None


class SessionPage(BaseModel):
    items: list[SessionInfo]
    total: int
    offset: int
    limit: int


class MetricPage(BaseModel):
    items: list[MetricInfo]
    next_after_id: int
    limit: int
