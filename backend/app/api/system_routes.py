from fastapi import APIRouter, Query, Request, WebSocket

from app.api.routes import stream_monitor
from app.monitoring.system import system_info
from app.schemas.system import (
    StartSystemSession,
    SystemMetricPage,
    SystemSessionInfo,
    SystemSessionPage,
)

router = APIRouter()


@router.get("/api/system/info")
def info():
    return system_info()


@router.post("/api/system/sessions", response_model=SystemSessionInfo)
async def start(body: StartSystemSession, request: Request):
    return await request.app.state.system_monitor.start(body)


@router.get("/api/system/sessions", response_model=SystemSessionPage)
def history(request: Request, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    return request.app.state.system_monitor.history(offset, limit)


@router.get("/api/system/sessions/{session_id}", response_model=SystemSessionInfo)
def session(session_id: str, request: Request):
    return request.app.state.system_monitor.get(session_id)


@router.post("/api/system/sessions/{session_id}/stop", response_model=SystemSessionInfo)
async def stop(session_id: str, request: Request):
    return await request.app.state.system_monitor.stop(session_id)


@router.get("/api/system/sessions/{session_id}/metrics", response_model=SystemMetricPage)
def metrics(
    session_id: str,
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
):
    return request.app.state.system_monitor.metrics(session_id, after_id, limit)


@router.websocket("/ws/system/sessions/{session_id}")
async def stream(websocket: WebSocket, session_id: str, after_id: int = Query(0, ge=0)):
    await stream_monitor(websocket, session_id, after_id, websocket.app.state.system_monitor)
