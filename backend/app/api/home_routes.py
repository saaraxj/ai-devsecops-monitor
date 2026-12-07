from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from app.db.models import MonitoringSession, SystemSession
from app.schemas.home import HomeSnapshot
from app.schemas.monitoring import SessionInfo
from app.schemas.system import SystemSessionInfo

router = APIRouter()


@router.get("/api/home/snapshot", response_model=HomeSnapshot)
def snapshot(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    measured = request.app.state.home_snapshot.sample()
    # Query all active rows directly: a long-running capture may predate recent history.
    with request.app.state.monitor.database.session() as db:
        process = db.scalars(
            select(MonitoringSession)
            .where(MonitoringSession.state == "running")
            .order_by(MonitoringSession.started_at.desc())
            .limit(8)
        ).all()
        system = db.scalars(
            select(SystemSession).where(SystemSession.state == "running").limit(1)
        ).all()
        return {
            **measured,
            "active_process_sessions": [SessionInfo.model_validate(row) for row in process],
            "active_system_sessions": [SystemSessionInfo.model_validate(row) for row in system],
        }
