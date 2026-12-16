from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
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
    io_read_bytes: Mapped[int | None] = mapped_column(Integer)
    io_write_bytes: Mapped[int | None] = mapped_column(Integer)
    io_read_count: Mapped[int | None] = mapped_column(Integer)
    io_write_count: Mapped[int | None] = mapped_column(Integer)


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


class SessionAnalysis(Base):
    __tablename__ = "session_analyses"
    __table_args__ = (
        CheckConstraint(
            "(process_session_id IS NOT NULL AND system_session_id IS NULL) OR "
            "(process_session_id IS NULL AND system_session_id IS NOT NULL)"
        ),
    )
    key: Mapped[str] = mapped_column(String, primary_key=True)
    process_session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id"))
    system_session_id: Mapped[str | None] = mapped_column(ForeignKey("system_sessions.id"))
    status: Mapped[str] = mapped_column(String)
    generated_at: Mapped[str | None] = mapped_column(String)
    config: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)
    ml_status: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String)


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (Index("ix_anomaly_analysis_time", "analysis_key", "timestamp"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    analysis_key: Mapped[str] = mapped_column(ForeignKey("session_analyses.key"))
    timestamp: Mapped[str] = mapped_column(String)
    ended_at: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    metrics: Mapped[list] = mapped_column(JSON)
    method: Mapped[str] = mapped_column(String)
    severity: Mapped[str] = mapped_column(String)
    explanation: Mapped[str] = mapped_column(String)
    evidence: Mapped[dict] = mapped_column(JSON)
    ml_score: Mapped[float | None] = mapped_column(Float)


class BaselineModel(Base):
    __tablename__ = "baseline_models"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    mode: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[str] = mapped_column(String)
    metadata_json: Mapped[dict] = mapped_column(JSON)
    payload: Mapped[bytes] = mapped_column(LargeBinary)


class ModelTraining(Base):
    __tablename__ = "model_training_jobs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    mode: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[str] = mapped_column(String)
    ended_at: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)
    error: Mapped[str | None] = mapped_column(String)
    model_id: Mapped[str | None] = mapped_column(ForeignKey("baseline_models.id"))


class Investigation(Base):
    __tablename__ = "investigations"
    __table_args__ = (
        CheckConstraint(
            "(process_session_id IS NOT NULL AND system_session_id IS NULL) OR "
            "(process_session_id IS NULL AND system_session_id IS NOT NULL)"
        ),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True)
    mode: Mapped[str] = mapped_column(String)
    process_session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id"))
    system_session_id: Mapped[str | None] = mapped_column(ForeignKey("system_sessions.id"))
    anomaly_id: Mapped[str | None] = mapped_column(ForeignKey("anomalies.id", ondelete="SET NULL"))
    anomaly_snapshot: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[str] = mapped_column(String)
    ended_at: Mapped[str | None] = mapped_column(String)
    model: Mapped[str] = mapped_column(String)
    conclusion: Mapped[dict] = mapped_column(JSON)
    verification: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String)


class AgentToolCall(Base):
    __tablename__ = "agent_tool_calls"
    __table_args__ = (UniqueConstraint("investigation_id", "ordinal"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String)
    arguments: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String)
    started_at: Mapped[str] = mapped_column(String)
    ended_at: Mapped[str | None] = mapped_column(String)


class InvestigationEvent(Base):
    __tablename__ = "investigation_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    timestamp: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    summary: Mapped[str] = mapped_column(String)


class AgentApproval(Base):
    __tablename__ = "agent_approvals"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), unique=True)
    proposal: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String)
    expires_at: Mapped[str] = mapped_column(String)
    decision: Mapped[str | None] = mapped_column(String)
    decided_at: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)
    result: Mapped[dict] = mapped_column(JSON)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "(process_session_id IS NOT NULL AND system_session_id IS NULL) OR "
            "(process_session_id IS NULL AND system_session_id IS NOT NULL)"
        ),
        UniqueConstraint("scope_key", "version"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope_key: Mapped[str] = mapped_column(String, index=True)
    active_key: Mapped[str | None] = mapped_column(String, unique=True)
    mode: Mapped[str] = mapped_column(String)
    process_session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id"))
    system_session_id: Mapped[str | None] = mapped_column(ForeignKey("system_sessions.id"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[str] = mapped_column(String)
    completed_at: Mapped[str | None] = mapped_column(String)
    use_ai: Mapped[bool] = mapped_column()
    automatic: Mapped[bool] = mapped_column()
    investigation_id: Mapped[str | None] = mapped_column(ForeignKey("investigations.id"))
    snapshot: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String)


class ReportArtifact(Base):
    __tablename__ = "report_artifacts"
    __table_args__ = (UniqueConstraint("report_id", "kind", "name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    kind: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    media_type: Mapped[str] = mapped_column(String)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String)


class SecurityAudit(Base):
    __tablename__ = "security_audits"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    project: Mapped[str] = mapped_column(String, index=True)
    root_digest: Mapped[str] = mapped_column(String)
    active_key: Mapped[str | None] = mapped_column(String, unique=True)
    status: Mapped[str] = mapped_column(String, index=True)
    threshold: Mapped[str] = mapped_column(String)
    started_at: Mapped[str] = mapped_column(String)
    completed_at: Mapped[str | None] = mapped_column(String)
    previous_id: Mapped[str | None] = mapped_column(ForeignKey("security_audits.id"))
    use_ai: Mapped[bool] = mapped_column()
    coverage: Mapped[dict] = mapped_column(JSON)
    scanners: Mapped[list] = mapped_column(JSON)
    findings: Mapped[list] = mapped_column(JSON)
    gate: Mapped[dict] = mapped_column(JSON)
    ai: Mapped[dict] = mapped_column(JSON)
    comparison: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String)
