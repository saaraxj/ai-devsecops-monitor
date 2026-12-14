from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter()


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    authorized: Literal[True]
    use_ai: bool = False
    threshold: Literal["low", "medium", "high", "critical"] | None = None
    rescan_of: str | None = Field(default=None, pattern=r"^[0-9a-f-]{36}$")


@router.get("/api/security/status")
def status(request: Request):
    return request.app.state.security.availability()


@router.post("/api/security/audits")
async def start(body: AuditRequest, request: Request):
    return request.app.state.security.start(body)


@router.get("/api/security/audits")
def history(request: Request, offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    return request.app.state.security.history(offset, limit)


@router.get("/api/security/audits/{identifier}")
def get(identifier: str, request: Request):
    return request.app.state.security.get(identifier)
