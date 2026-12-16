import json
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator


class AgentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    model: str = Field(default="gemini-3.5-flash-lite", min_length=1, max_length=120)
    ai_timeout_seconds: float = Field(default=30, ge=0.1, le=120)
    ai_max_output_tokens: int = Field(default=8192, ge=256, le=32768)
    ai_retries: int = Field(default=1, ge=0, le=2)
    investigation_timeout_seconds: float = Field(default=150, ge=1, le=600)
    tool_timeout_seconds: float = Field(default=20, ge=1, le=60)
    max_rounds: int = Field(default=4, ge=1, le=6)
    max_tool_calls: int = Field(default=8, ge=4, le=12)
    log_sources: dict[str, Path] = Field(default_factory=dict)
    scan_roots: dict[str, Path] = Field(default_factory=dict)
    semgrep_executable: str | None = None
    security_threshold: Literal["low", "medium", "high", "critical"] = "high"
    security_pip_audit_executable: str | None = None
    configuration_error: str | None = None

    @field_validator("log_sources", "scan_roots")
    @classmethod
    def authorized_aliases(cls, values):
        if any(
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", alias) or not path.is_absolute()
            for alias, path in values.items()
        ):
            raise ValueError("Use simple aliases and absolute authorized paths")
        return values

    @classmethod
    def from_env(cls):
        try:
            return cls(
                api_key=SecretStr(os.getenv("GEMINI_API_KEY", "")),
                model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                ai_timeout_seconds=os.getenv("AGENT_AI_TIMEOUT_SECONDS", "30"),
                ai_max_output_tokens=os.getenv("AGENT_MAX_OUTPUT_TOKENS", "8192"),
                ai_retries=os.getenv("AGENT_AI_RETRIES", "1"),
                investigation_timeout_seconds=os.getenv("AGENT_TIMEOUT_SECONDS", "150"),
                tool_timeout_seconds=os.getenv("AGENT_TOOL_TIMEOUT_SECONDS", "20"),
                log_sources=json.loads(os.getenv("AGENT_LOG_SOURCES", "{}")),
                scan_roots=json.loads(os.getenv("AGENT_SCAN_ROOTS", "{}")),
                security_threshold=os.getenv("SECURITY_GATE_THRESHOLD", "high").lower(),
                security_pip_audit_executable=os.getenv("SECURITY_PIP_AUDIT_EXECUTABLE") or None,
                semgrep_executable=os.getenv("AGENT_SEMGREP_EXECUTABLE") or None,
            )
        except (ValueError, ValidationError):
            # Invalid optional agent configuration must not prevent monitoring.
            return cls(configuration_error="Invalid agent configuration; check backend settings")
