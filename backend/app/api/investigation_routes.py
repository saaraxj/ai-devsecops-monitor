from fastapi import APIRouter, Query, Request

from app.agents.schemas import ApprovalDecision, InvestigationRequest, Mode

router = APIRouter()


@router.get("/api/investigations/status")
def availability(request: Request):
    result = request.app.state.investigations.availability()
    if (
        getattr(request.app.state, "desktop", None)
        and not result["configured"]
        and not request.app.state.investigations.config.configuration_error
    ):
        result["reason"] = "AI investigation unavailable: configure Gemini in the AppMonitor window"
    return result


@router.post("/api/investigations")
async def start(body: InvestigationRequest, request: Request):
    return request.app.state.investigations.start(body)


@router.get("/api/investigations")
def history(
    request: Request,
    mode: Mode = "process",
    session_id: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
):
    return request.app.state.investigations.history(mode, session_id, offset, limit)


@router.get("/api/investigations/{identifier}")
def investigation(identifier: str, request: Request):
    return request.app.state.investigations.get(identifier)


@router.get("/api/investigations/{identifier}/tools")
def tools(
    identifier: str,
    request: Request,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
):
    return request.app.state.investigations.calls(identifier, offset, limit)


@router.post("/api/approvals/{approval_id}/decision")
async def decide(approval_id: str, body: ApprovalDecision, request: Request):
    return await request.app.state.investigations.decide(approval_id, body.decision)
