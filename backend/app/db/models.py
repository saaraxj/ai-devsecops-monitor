from datetime import UTC, datetime

from sqlalchemy import Float, ForeignKey, Index, Integer, String, UniqueConstraint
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
