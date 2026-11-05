import asyncio

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect

from app.monitoring.processes import list_processes
from app.schemas.monitoring import (
    MetricPage,
    ProcessInfo,
    SessionInfo,
    SessionPage,
    StartSession,
)

router = APIRouter()


@router.get("/api/health")
def health():
    return {"status": "ok", "service": "AppMonitor AI"}


@router.get("/api/processes", response_model=list[ProcessInfo])
def processes():
    return list_processes()


@router.post("/api/sessions", response_model=SessionInfo)
async def start_session(body: StartSession, request: Request):
    return await request.app.state.monitor.start(body)


@router.get("/api/sessions", response_model=SessionPage)
def sessions(request: Request, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    return request.app.state.monitor.history(offset, limit)


@router.get("/api/sessions/{session_id}", response_model=SessionInfo)
def session(session_id: str, request: Request):
    return request.app.state.monitor.get(session_id)


@router.post("/api/sessions/{session_id}/stop", response_model=SessionInfo)
async def stop_session(session_id: str, request: Request):
    return await request.app.state.monitor.stop(session_id)


@router.get("/api/sessions/{session_id}/metrics", response_model=MetricPage)
def metrics(
    session_id: str,
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
):
    return request.app.state.monitor.metrics(session_id, after_id, limit)


@router.websocket("/ws/sessions/{session_id}")
async def stream(websocket: WebSocket, session_id: str, after_id: int = Query(0, ge=0)):
    await stream_monitor(websocket, session_id, after_id, websocket.app.state.monitor)


async def stream_monitor(websocket: WebSocket, session_id: str, after_id: int, monitor):
    origin = websocket.headers.get("origin")
    if origin and origin not in websocket.app.state.settings.frontend_origins:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        try:
            current = monitor.get(session_id)
        except HTTPException:
            await websocket.send_json({"type": "error", "data": {"message": "Session not found"}})
            await websocket.close(code=1008)
            return
        previous = None
        while True:
            # Read state first: terminal state implies the sampler has committed
            # every sample, so the following query cannot miss a final sample.
            current = monitor.get(session_id)
            page = monitor.metrics(session_id, after_id, 200)
            for metric in page["items"]:
                await websocket.send_json({"type": "metric", "data": metric.model_dump()})
            after_id = page["next_after_id"]
            # Drain persisted samples before publishing the terminal state.
            if len(page["items"]) == 200:
                await asyncio.sleep(0)
                continue
            serialized = current.model_dump()
            if serialized != previous:
                await websocket.send_json({"type": "session_status", "data": serialized})
                previous = serialized
            if current.state != "running":
                await websocket.close(code=1000)
                return
            # Also observe peer disconnects when there are no new samples.
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.25)
            except TimeoutError:
                pass
    except WebSocketDisconnect:
        return
