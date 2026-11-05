from datetime import UTC, datetime

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class Base(DeclarativeBase):
    pass


class MonitoredProcess(Base):
    __tablename__ = "monitored_processes"
    __table_args__ = (UniqueConstraint("pid", "create_time"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    pid: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String)
    create_time: Mapped[float] = mapped_column(Float)


class MonitoringSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    pid: Mapped[int] = mapped_column(Integer)
    process_name: Mapped[str] = mapped_column(String)
    process_create_time: Mapped[float] = mapped_column(Float)
    sample_interval_seconds: Mapped[float] = mapped_column(Float)
    started_at: Mapped[str] = mapped_column(String)
    stopped_at: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="running")
    error: Mapped[str | None] = mapped_column(String, nullable=True)


class MetricSample(Base):
    __tablename__ = "metric_samples"
    __table_args__ = (Index("ix_samples_session_id_id", "session_id", "id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    timestamp: Mapped[str] = mapped_column(String)
    cpu_percent: Mapped[float] = mapped_column(Float)
    rss_bytes: Mapped[int] = mapped_column(Integer)
    threads: Mapped[int] = mapped_column(Integer)
    process_status: Mapped[str] = mapped_column(String)


class SystemSession(Base):
    __tablename__ = "system_sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    sample_interval_seconds: Mapped[float] = mapped_column(Float)
    started_at: Mapped[str] = mapped_column(String)
    stopped_at: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="running")
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    baseline_counters: Mapped[dict] = mapped_column(JSON)
    counter_totals: Mapped[dict] = mapped_column(JSON)
    counter_coverage: Mapped[list] = mapped_column(JSON)


class SystemMetricSample(Base):
    __tablename__ = "system_metric_samples"
    __table_args__ = (Index("ix_system_samples_session_id_id", "session_id", "id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("system_sessions.id"))
    timestamp: Mapped[str] = mapped_column(String)
    elapsed_seconds: Mapped[float | None] = mapped_column(Float)
    cpu_percent: Mapped[float | None] = mapped_column(Float)
    per_core_percent: Mapped[list] = mapped_column(JSON)
    ram_total_bytes: Mapped[int | None] = mapped_column(Integer)
    ram_used_bytes: Mapped[int | None] = mapped_column(Integer)
    ram_available_bytes: Mapped[int | None] = mapped_column(Integer)
    ram_percent: Mapped[float | None] = mapped_column(Float)
    network_bytes_sent: Mapped[int | None] = mapped_column(Integer)
    network_bytes_recv: Mapped[int | None] = mapped_column(Integer)
    network_packets_sent: Mapped[int | None] = mapped_column(Integer)
    network_packets_recv: Mapped[int | None] = mapped_column(Integer)
    network_errin: Mapped[int | None] = mapped_column(Integer)
    network_errout: Mapped[int | None] = mapped_column(Integer)
    network_dropin: Mapped[int | None] = mapped_column(Integer)
    network_dropout: Mapped[int | None] = mapped_column(Integer)
    upload_bytes_per_second: Mapped[float | None] = mapped_column(Float)
    download_bytes_per_second: Mapped[float | None] = mapped_column(Float)
    disk_read_bytes: Mapped[int | None] = mapped_column(Integer)
    disk_write_bytes: Mapped[int | None] = mapped_column(Integer)
    disk_read_count: Mapped[int | None] = mapped_column(Integer)
    disk_write_count: Mapped[int | None] = mapped_column(Integer)
    disk_read_bytes_per_second: Mapped[float | None] = mapped_column(Float)
    disk_write_bytes_per_second: Mapped[float | None] = mapped_column(Float)
    disk_busy_percent: Mapped[float | None] = mapped_column(Float)
    network_interfaces: Mapped[dict] = mapped_column(JSON)
    disk_devices: Mapped[dict] = mapped_column(JSON)
    storage: Mapped[list] = mapped_column(JSON)
    session_deltas: Mapped[dict] = mapped_column(JSON)
    warnings: Mapped[list] = mapped_column(JSON)
