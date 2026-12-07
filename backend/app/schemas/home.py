from pydantic import BaseModel, ConfigDict

from app.schemas.monitoring import SessionInfo
from app.schemas.system import SystemSessionInfo


class HomeSnapshot(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    scope: str = "system-wide"
    timestamp: str
    storage_timestamp: str
    interval_seconds: float | None
    cpu_percent: float | None
    ram_percent: float | None
    ram_used_bytes: int | None
    ram_total_bytes: int | None
    upload_bytes_per_second: float | None
    download_bytes_per_second: float | None
    storage: list[dict]
    warnings: list[str]
    active_process_sessions: list[SessionInfo]
    active_system_sessions: list[SystemSessionInfo]
