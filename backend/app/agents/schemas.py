from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["process", "system"]
Alias = str


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class InvestigationRequest(StrictModel):
    mode: Mode
    session_id: str = Field(min_length=1, max_length=64)
    anomaly_id: str | None = Field(default=None, min_length=1, max_length=64)


class EmptyArguments(StrictModel):
    pass


class LogArguments(StrictModel):
    source: Alias = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    lines: int = Field(default=80, ge=1, le=200)


class ScanArguments(StrictModel):
    project: Alias = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    scanner: Literal["bandit", "semgrep"]


class FollowupArguments(StrictModel):
    samples: int = Field(default=3, ge=1, le=5)
    interval_seconds: float = Field(default=0.5, ge=0.2, le=1)


class ActionProposal(StrictModel):
    action: Literal["capture_followup"]
    arguments: FollowupArguments = Field(default_factory=FollowupArguments)
    reason: str = Field(min_length=1, max_length=1000)
    expected_impact: str = Field(min_length=1, max_length=1000)
    risks: str = Field(min_length=1, max_length=1000)


class EvidenceClaim(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1, max_length=12)


class Hypothesis(EvidenceClaim):
    confidence: Literal["low", "medium", "high"]


class Conclusion(StrictModel):
    observations: list[EvidenceClaim] = Field(default_factory=list, max_length=12)
    hypotheses: list[Hypothesis] = Field(default_factory=list, max_length=12)
    recommendations: list[EvidenceClaim] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=12)
    proposal: ActionProposal | None = None


class ApprovalDecision(StrictModel):
    decision: Literal["approve", "reject"]
