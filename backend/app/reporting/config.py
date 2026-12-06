import os

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ReportConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    automatic: bool = True
    use_ai: bool = True
    analysis_wait_seconds: float = Field(60, ge=0.1, le=180)
    investigation_wait_seconds: float = Field(60, ge=0, le=180)
    configuration_error: str | None = None

    @classmethod
    def from_env(cls):
        try:
            return cls(
                automatic=os.getenv("REPORTS_AUTOMATIC", "true"),
                use_ai=os.getenv("REPORTS_USE_AI", "true"),
                analysis_wait_seconds=os.getenv("REPORTS_ANALYSIS_WAIT_SECONDS", "60"),
                investigation_wait_seconds=os.getenv("REPORTS_AI_WAIT_SECONDS", "60"),
            )
        except ValidationError:
            return cls(
                automatic=False,
                use_ai=False,
                configuration_error=(
                    "Invalid report settings; automatic reports and report AI disabled"
                ),
            )
