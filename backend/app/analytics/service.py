import asyncio
import hashlib
import logging
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update

from app.analytics.data import load_session, validate_analysis_size
from app.analytics.ml import BaselineValidationError, ModelManager
from app.analytics.rules import RuleConfig, detect
from app.analytics.statistics import prepare, summarize
from app.db.models import Anomaly, ModelTraining, SessionAnalysis, utc_now

logger = logging.getLogger(__name__)


class AnalyticsService:
    def __init__(self, database):
        self.database = database
        self.models = ModelManager(database)
        self.tasks = {}
        self.workers = asyncio.Semaphore(2)

    def recover(self):
        with self.database.session.begin() as db:
            db.execute(
                update(SessionAnalysis)
                .where(SessionAnalysis.status == "running")
                .values(status="error", error="Backend restarted during analysis; rerun analysis")
            )
            db.execute(
                update(ModelTraining)
                .where(ModelTraining.status == "running")
                .values(
                    status="error", ended_at=utc_now(), error="Backend restarted during training"
                )
            )

    def schedule(self, mode, session_id, config=None):
        key = f"{mode}:{session_id}"
        if key in self.tasks:
            return self.get(mode, session_id)
        config = config or RuleConfig()
        # Validate completion and enforce resource bounds before scheduling work.
        validate_analysis_size(self.database, mode, session_id)
        with self.database.session.begin() as db:
            row = db.get(SessionAnalysis, key)
            if row is None:
                row = SessionAnalysis(
                    key=key,
                    process_session_id=session_id if mode == "process" else None,
                    system_session_id=session_id if mode == "system" else None,
                    summary={},
                    ml_status={},
                    config=config.model_dump(),
                )
                db.add(row)
            row.status, row.error = "running", None
        self.tasks[key] = asyncio.create_task(
            self._run(key, self.analyze, mode, session_id, config)
        )
        return self.get(mode, session_id)

    async def _run(self, key, function, *args):
        try:
            async with self.workers:
                await asyncio.to_thread(function, *args)
        except Exception as exc:
            logger.error("Analytics job failed: key=%s type=%s", key, type(exc).__name__)
            error = (
                str(exc.detail)
                if isinstance(exc, HTTPException)
                else str(exc)
                if isinstance(exc, BaselineValidationError)
                else "Analytics failed; check backend diagnostics and rerun"
            )
            with self.database.session.begin() as db:
                if key.startswith("training:"):
                    row = db.get(ModelTraining, key.removeprefix("training:"))
                    row.status, row.error, row.ended_at = (
                        "error",
                        error,
                        utc_now(),
                    )
                else:
                    row = db.get(SessionAnalysis, key)
                    row.status, row.error = "error", error
        finally:
            self.tasks.pop(key, None)

    def analyze(self, mode, session_id, config):
        session, records = load_session(self.database, mode, session_id)
        rows = prepare(records, mode, session["sample_interval_seconds"] * 3)
        summary = summarize(rows, mode, session, config.baseline_window_seconds)
        findings = detect(rows, mode, session["sample_interval_seconds"], config)
        learned, ml_status = self.models.infer(mode, session, rows)
        key = f"{mode}:{session_id}"
        with self.database.session.begin() as db:
            # Atomically replace this session's current result; repeated runs do
            # not multiply events, and failed work leaves the previous result.
            db.execute(delete(Anomaly).where(Anomaly.analysis_key == key))
            unique = {}
            for finding in findings + learned:
                identity = str(
                    (
                        key,
                        finding["method"],
                        finding["kind"],
                        finding["metrics"],
                        finding["timestamp"],
                        finding["ended_at"],
                    )
                )
                fingerprint = hashlib.sha256(identity.encode()).hexdigest()
                unique[fingerprint] = Anomaly(id=fingerprint, analysis_key=key, **finding)
            db.add_all(unique.values())
            row = db.get(SessionAnalysis, key)
            row.status, row.summary, row.ml_status = "complete", summary, ml_status
            row.config = config.model_dump()
            row.error, row.generated_at = None, utc_now()

    def get(self, mode, session_id):
        # Namespace validation also prevents process/system IDs being confused.
        load_session(self.database, mode, session_id, include_metrics=False)
        with self.database.session() as db:
            row = db.get(SessionAnalysis, f"{mode}:{session_id}")
            if row is None:
                return {
                    "status": "not_analyzed",
                    "mode": mode,
                    "session_id": session_id,
                    "summary": {},
                    "ml_status": {},
                    "config": RuleConfig().model_dump(),
                    "error": None,
                    "generated_at": None,
                }
            return {
                "mode": mode,
                "session_id": session_id,
                **{
                    column.name: getattr(row, column.name)
                    for column in SessionAnalysis.__table__.columns
                    if column.name not in ("process_session_id", "system_session_id", "key")
                },
            }

    def anomalies(self, mode, session_id, offset, limit):
        load_session(self.database, mode, session_id, include_metrics=False)
        key = f"{mode}:{session_id}"
        with self.database.session() as db:
            rows = db.scalars(
                select(Anomaly)
                .where(Anomaly.analysis_key == key)
                .order_by(Anomaly.timestamp, Anomaly.id)
                .offset(offset)
                .limit(limit)
            ).all()
            return {
                "items": [
                    {column.name: getattr(row, column.name) for column in Anomaly.__table__.columns}
                    for row in rows
                ],
                "offset": offset,
                "limit": limit,
                "total": db.scalar(
                    select(func.count()).select_from(Anomaly).where(Anomaly.analysis_key == key)
                ),
            }

    def train(self, mode, request):
        # Jobs are tracked by UUID; inspect the persisted current mode status.
        if (self.model_status(mode).get("training") or {}).get("status") == "running":
            raise HTTPException(409, "A training job is already running for this mode")
        for session_id in request.session_ids:
            load_session(self.database, mode, session_id, include_metrics=False)
        job_id = str(uuid4())
        with self.database.session.begin() as db:
            db.add(ModelTraining(id=job_id, mode=mode, created_at=utc_now(), status="running"))
        self.tasks[f"training:{job_id}"] = asyncio.create_task(
            self._run(f"training:{job_id}", self._train, job_id, mode, request)
        )
        return self.model_status(mode)

    def _train(self, job_id, mode, request):
        model_id = self.models.train(mode, request.session_ids, request.contamination, request.seed)
        with self.database.session.begin() as db:
            row = db.get(ModelTraining, job_id)
            row.status, row.model_id, row.ended_at = "complete", model_id, utc_now()

    def model_status(self, mode):
        with self.database.session() as db:
            job = db.scalar(
                select(ModelTraining)
                .where(ModelTraining.mode == mode)
                .order_by(ModelTraining.created_at.desc())
                .limit(1)
            )
            training = (
                {
                    column.name: getattr(job, column.name)
                    for column in ModelTraining.__table__.columns
                }
                if job
                else None
            )
        return {**self.models.status(mode), "training": training}

    async def shutdown(self):
        await asyncio.gather(*list(self.tasks.values()))
