from fastapi import HTTPException
from sqlalchemy import select

from app.db.models import MetricSample, MonitoringSession, SystemMetricSample, SystemSession

MAX_SAMPLES = 100000


def load_session(database, mode, session_id, include_metrics=True):
    session_model, metric_model = (
        (MonitoringSession, MetricSample)
        if mode == "process"
        else (SystemSession, SystemMetricSample)
    )
    with database.session() as db:
        session = db.get(session_model, session_id)
        if session is None:
            raise HTTPException(404, "Session not found in this monitoring mode")
        if session.state == "running":
            raise HTTPException(409, "Stop capture before analyzing or training")
        rows = (
            db.scalars(
                select(metric_model)
                .where(metric_model.session_id == session_id)
                .order_by(metric_model.timestamp, metric_model.id)
                .limit(MAX_SAMPLES + 1)
            ).all()
            if include_metrics
            else []
        )
        if len(rows) > MAX_SAMPLES:
            raise HTTPException(422, f"Analysis supports at most {MAX_SAMPLES} samples per session")
        metadata = {
            column.name: getattr(session, column.name) for column in session_model.__table__.columns
        }
        records = [
            {column.name: getattr(row, column.name) for column in metric_model.__table__.columns}
            for row in rows
        ]
        return metadata, records
