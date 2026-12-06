from fastapi import APIRouter, Query, Request, Response
from pydantic import Field

from app.agents.schemas import Mode, StrictModel

router = APIRouter()


class GenerateReport(StrictModel):
    mode: Mode
    session_id: str = Field(min_length=1, max_length=64)
    regenerate: bool = False
    use_ai: bool = True


@router.get("/api/reports/status")
def availability(request: Request):
    return request.app.state.reports.availability()


@router.post("/api/reports")
async def generate(body: GenerateReport, request: Request):
    return request.app.state.reports.schedule(
        body.mode, body.session_id, body.regenerate, body.use_ai
    )


@router.get("/api/reports")
def history(
    request: Request,
    mode: Mode = "process",
    session_id: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
):
    return request.app.state.reports.history(mode, session_id, offset, limit)


@router.get("/api/reports/{identifier}")
def status(identifier: str, request: Request):
    return request.app.state.reports.get(identifier)


@router.get("/api/reports/{identifier}/preview")
def preview(identifier: str, request: Request):
    return request.app.state.reports.preview(identifier)


def download(request, identifier, kind, name):
    content, media_type = request.app.state.reports.artifact(identifier, kind, name)
    disposition = "inline" if kind == "figure" else "attachment"
    filename = f"appmonitor-{identifier}-{name}.{kind if kind != 'figure' else 'png'}"
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=0",
        },
    )


@router.get("/api/reports/{identifier}/pdf")
def pdf(identifier: str, request: Request):
    return download(request, identifier, "pdf", "report")


@router.get("/api/reports/{identifier}/csv")
def csv(identifier: str, request: Request):
    return download(request, identifier, "csv", "metrics")


@router.get("/api/reports/{identifier}/figures/{name}")
def figure(identifier: str, name: str, request: Request):
    return download(request, identifier, "figure", name)
