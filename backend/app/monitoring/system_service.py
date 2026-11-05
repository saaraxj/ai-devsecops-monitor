import asyncio
from uuid import uuid4

from sqlalchemy import select, update

from app.db.models import SystemMetricSample, SystemSession, utc_now
from app.monitoring.service import MonitoringService
from app.monitoring.system import SystemCollector
from app.schemas.system import StartSystemSession, SystemMetricInfo, SystemSessionInfo


class SystemMonitoringService(MonitoringService):
    session_model = SystemSession
    metric_model = SystemMetricSample
    session_schema = SystemSessionInfo
    metric_schema = SystemMetricInfo
    capture_on_stop = True
    analysis_mode = "system"

    async def start(self, request: StartSystemSession) -> SystemSessionInfo:
        async with self.lock:
            with self.database.session() as db:
                existing = db.scalar(select(SystemSession).where(SystemSession.state == "running"))
                if existing:
                    return SystemSessionInfo.model_validate(existing)
            started_at = utc_now()
            collector = await asyncio.to_thread(SystemCollector)
            with self.database.session.begin() as db:
                row = SystemSession(
                    id=str(uuid4()),
                    sample_interval_seconds=request.sample_interval_seconds,
                    started_at=started_at,
                    state="running",
                    baseline_counters=collector.baseline,
                    counter_totals=collector.totals,
                    counter_coverage=collector.coverage,
                )
                db.add(row)
                db.flush()
                result = SystemSessionInfo.model_validate(row)
            stop = asyncio.Event()
            self.tasks[result.id] = (
                asyncio.create_task(self._collect(result, collector, stop)),
                stop,
            )
            return result

    def read_sample(self, session, target):
        return target.sample()

    def persist_sample(self, session, target, sample):
        with self.database.session.begin() as db:
            db.add(SystemMetricSample(session_id=session.id, timestamp=utc_now(), **sample))
            db.execute(
                update(SystemSession)
                .where(SystemSession.id == session.id)
                .values(
                    counter_totals=target.totals,
                    counter_coverage=target.coverage,
                )
            )
