import asyncio
import logging
from uuid import uuid4

import psutil
from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.db.database import Database
from app.db.models import MetricSample, MonitoredProcess, MonitoringSession, utc_now
from app.monitoring.processes import open_process, read_sample
from app.schemas.monitoring import MetricInfo, SessionInfo, StartSession

logger = logging.getLogger(__name__)


class MonitoringService:
    session_model = MonitoringSession
    metric_model = MetricSample
    session_schema = SessionInfo
    metric_schema = MetricInfo
    capture_on_stop = False
    analysis_mode = "process"

    def __init__(self, database: Database):
        self.database = database
        self.tasks: dict[str, tuple[asyncio.Task, asyncio.Event]] = {}
        self.lock = asyncio.Lock()
        self.analytics = None
        self.reports = None

    def recover(self):
        with self.database.session.begin() as db:
            db.execute(
                update(self.session_model)
                .where(self.session_model.state == "running")
                .values(
                    state="interrupted",
                    stopped_at=utc_now(),
                    error="Backend restarted before this session was stopped",
                )
            )

    def get(self, session_id: str) -> SessionInfo:
        with self.database.session() as db:
            session = db.get(self.session_model, session_id)
            if session is None:
                raise HTTPException(404, "Session not found")
            return self.session_schema.model_validate(session)

    def history(self, offset: int, limit: int) -> dict:
        with self.database.session() as db:
            rows = db.scalars(
                select(self.session_model)
                .order_by(self.session_model.started_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
            return {
                "items": [self.session_schema.model_validate(row) for row in rows],
                "total": db.scalar(select(func.count()).select_from(self.session_model)),
                "offset": offset,
                "limit": limit,
            }

    def metrics(self, session_id: str, after_id: int, limit: int) -> dict:
        self.get(session_id)
        with self.database.session() as db:
            rows = db.scalars(
                select(self.metric_model)
                .where(
                    self.metric_model.session_id == session_id,
                    self.metric_model.id > after_id,
                )
                .order_by(self.metric_model.id)
                .limit(limit)
            ).all()
            return {
                "items": [self.metric_schema.model_validate(row) for row in rows],
                "next_after_id": rows[-1].id if rows else after_id,
                "limit": limit,
            }

    async def start(self, request: StartSession) -> SessionInfo:
        async with self.lock:
            try:
                process = await asyncio.to_thread(
                    open_process,
                    request.pid,
                    request.process_create_time,
                )
                name, create_time = process.name(), process.create_time()
            except psutil.AccessDenied as exc:
                raise HTTPException(403, "Permission denied for this process") from exc
            except psutil.NoSuchProcess as exc:
                raise HTTPException(404, "Process has exited or does not exist") from exc
            except ProcessLookupError as exc:
                raise HTTPException(409, str(exc)) from exc
            except OverflowError as exc:
                raise HTTPException(422, "PID is outside this platform's supported range") from exc
            with self.database.session.begin() as db:
                existing = db.scalar(
                    select(MonitoringSession).where(
                        MonitoringSession.pid == request.pid,
                        MonitoringSession.process_create_time == create_time,
                        MonitoringSession.state == "running",
                    )
                )
                if existing:
                    return SessionInfo.model_validate(existing)
                if len(self.tasks) >= 8:
                    raise HTTPException(409, "At most 8 simultaneous sessions are supported")
                identity = db.scalar(
                    select(MonitoredProcess).where(
                        MonitoredProcess.pid == request.pid,
                        MonitoredProcess.create_time == create_time,
                    )
                )
                if identity is None:
                    db.add(MonitoredProcess(pid=request.pid, name=name, create_time=create_time))
                session = MonitoringSession(
                    id=str(uuid4()),
                    pid=request.pid,
                    process_name=name,
                    process_create_time=create_time,
                    sample_interval_seconds=request.sample_interval_seconds,
                    started_at=utc_now(),
                    state="running",
                )
                db.add(session)
                db.flush()
                result = SessionInfo.model_validate(session)
            stop_event = asyncio.Event()
            task = asyncio.create_task(self._collect(result, process, stop_event))
            self.tasks[result.id] = (task, stop_event)
            return result

    def read_sample(self, session, target):
        return read_sample(target, session.process_create_time)

    def persist_sample(self, session, target, sample):
        with self.database.session.begin() as db:
            db.add(self.metric_model(session_id=session.id, timestamp=utc_now(), **sample))

    async def _collect(self, session, process, stop: asyncio.Event):
        state, error = "stopped", None
        try:
            while not stop.is_set():
                try:
                    await asyncio.wait_for(stop.wait(), timeout=session.sample_interval_seconds)
                    break
                except TimeoutError:
                    pass
                sample = await asyncio.to_thread(self.read_sample, session, process)
                self.persist_sample(session, process, sample)
            if self.capture_on_stop:
                sample = await asyncio.to_thread(self.read_sample, session, process)
                self.persist_sample(session, process, sample)
        except psutil.NoSuchProcess:
            state, error = "terminated", "Target process exited or its PID was reused"
        except psutil.AccessDenied:
            state, error = "error", "Permission denied while sampling the target process"
        except Exception:
            logger.exception("Sampling failed for session %s", session.id)
            state, error = "error", "Sampling failed; check backend logs"
        finally:
            try:
                with self.database.session.begin() as db:
                    db.execute(
                        update(self.session_model)
                        .where(
                            self.session_model.id == session.id,
                        )
                        .values(state=state, error=error, stopped_at=utc_now())
                    )
            finally:
                self.tasks.pop(session.id, None)
            if self.analytics:
                try:
                    self.analytics.schedule(self.analysis_mode, session.id)
                except Exception:
                    logger.exception("Unable to schedule analysis for %s", session.id)
            if self.reports and self.reports.config.automatic:
                try:
                    self.reports.schedule(self.analysis_mode, session.id, automatic=True)
                except Exception:
                    logger.warning("Unable to queue automatic report for %s", session.id)

    async def stop(self, session_id: str) -> SessionInfo:
        self.get(session_id)
        entry = self.tasks.get(session_id)
        if entry:
            task, stop_event = entry
            stop_event.set()
            await asyncio.shield(task)
        return self.get(session_id)

    async def shutdown(self):
        entries = list(self.tasks.values())
        for _, stop_event in entries:
            stop_event.set()
        await asyncio.gather(*(task for task, _ in entries))
