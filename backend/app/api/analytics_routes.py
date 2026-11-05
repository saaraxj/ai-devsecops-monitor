from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.analytics.rules import RuleConfig

router = APIRouter()
Mode = Literal["process", "system"]


class TrainingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    session_ids: list[str] = Field(min_length=1, max_length=20)
    confirm_normal: Literal[True]
    contamination: float = Field(0.05, ge=0.001, le=0.1)
    seed: int = Field(42, ge=0, le=2**32 - 1)


def routes_for(mode, prefix):
    @router.get(f"{prefix}/{{session_id}}/analytics", name=f"{mode}_analytics")
    def analytics(session_id: str, request: Request):
        return request.app.state.analytics.get(mode, session_id)

    @router.post(f"{prefix}/{{session_id}}/analyze", name=f"{mode}_analyze")
    async def analyze(session_id: str, request: Request, body: RuleConfig | None = None):
        return request.app.state.analytics.schedule(mode, session_id, body)

    @router.get(f"{prefix}/{{session_id}}/anomalies", name=f"{mode}_anomalies")
    def anomalies(
        session_id: str,
        request: Request,
        offset: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=1000),
    ):
        return request.app.state.analytics.anomalies(mode, session_id, offset, limit)


routes_for("process", "/api/sessions")
routes_for("system", "/api/system/sessions")


@router.get("/api/analytics/models/{mode}")
def model_status(mode: Mode, request: Request):
    return request.app.state.analytics.model_status(mode)


@router.post("/api/analytics/models/{mode}/train")
async def train(mode: Mode, body: TrainingRequest, request: Request):
    body.session_ids = list(dict.fromkeys(body.session_ids))
    return request.app.state.analytics.train(mode, body)
