import asyncio
import hashlib
import logging
from time import monotonic
from traceback import walk_tb
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.agents.schemas import InvestigationRequest
from app.analytics.data import validate_analysis_size
from app.db.models import Report, ReportArtifact, utc_now
from app.reporting.data import snapshot
from app.reporting.presentation import build_presentation
from app.reporting.render import render

logger = logging.getLogger(__name__)
ACTIVE = {"queued", "waiting_for_analysis", "waiting_for_investigation", "generating"}


class ReportService:
    def __init__(self, database, analytics, investigations, config):
        self.database = database
        self.analytics = analytics
        self.investigations = investigations
        self.redactor = investigations.redactor
        self.config = config
        self.tasks = {}
        self.workers = asyncio.Semaphore(2)
        self.closing = False

    def recover(self):
        with self.database.session.begin() as db:
            db.execute(
                update(Report)
                .where(Report.status.in_(ACTIVE))
                .values(
                    status="interrupted",
                    active_key=None,
                    completed_at=utc_now(),
                    error="Backend restarted during generation; regenerate this report",
                )
            )

    def availability(self):
        return {
            "automatic": self.config.automatic,
            "new_ai_investigations": self.config.use_ai,
            "reason": self.config.configuration_error,
            "artifact_storage": "SQLite",
            "analysis_wait_seconds": self.config.analysis_wait_seconds,
            "investigation_wait_seconds": self.config.investigation_wait_seconds,
        }

    def schedule(self, mode, session_id, regenerate=False, use_ai=True, automatic=False):
        validate_analysis_size(self.database, mode, session_id)
        scope = f"{mode}:{session_id}"
        with self.database.session() as db:
            active = db.scalar(select(Report).where(Report.active_key == scope))
            latest = db.scalar(
                select(Report)
                .where(Report.scope_key == scope)
                .order_by(Report.version.desc())
                .limit(1)
            )
            existing = active or (latest if not regenerate else None)
            if existing:
                return self.get(existing.id)
        if self.closing:
            raise HTTPException(503, "Report service is shutting down")
        if len(self.tasks) >= 32:
            raise HTTPException(409, "Report queue is full; retry generation shortly")
        identifier = str(uuid4())
        try:
            with self.database.session.begin() as db:
                version = (
                    db.scalar(select(func.max(Report.version)).where(Report.scope_key == scope))
                    or 0
                ) + 1
                db.add(
                    Report(
                        id=identifier,
                        scope_key=scope,
                        active_key=scope,
                        mode=mode,
                        process_session_id=session_id if mode == "process" else None,
                        system_session_id=session_id if mode == "system" else None,
                        version=version,
                        status="queued",
                        created_at=utc_now(),
                        use_ai=use_ai and self.config.use_ai,
                        automatic=automatic,
                        snapshot={},
                    )
                )
        except IntegrityError as exc:
            with self.database.session() as db:
                existing = db.scalar(select(Report).where(Report.active_key == scope))
                if existing:
                    return self.get(existing.id)
            raise HTTPException(409, "Concurrent report generation; retry") from exc
        self.tasks[identifier] = asyncio.create_task(self._run(identifier))
        return self.get(identifier)

    def transition(self, identifier, status):
        with self.database.session.begin() as db:
            db.get(Report, identifier).status = status

    async def _analysis(self, mode, session_id):
        result = self.analytics.get(mode, session_id)
        if result["status"] == "not_analyzed":
            self.analytics.schedule(mode, session_id)
        task = self.analytics.tasks.get(f"{mode}:{session_id}")
        if task:
            try:
                await asyncio.wait_for(
                    asyncio.shield(task), timeout=self.config.analysis_wait_seconds
                )
            except TimeoutError:
                pass  # Report fallback uses the same deterministic summary functions.

    async def _investigation(self, identifier, mode, session_id, allow_new):
        history = self.investigations.history(mode, session_id, 0, 1)["items"]
        if history:
            investigation_id = history[0]["id"]
        elif not allow_new or not self.investigations.availability()["configured"]:
            return {
                "status": "unavailable",
                "reason": "No stored AI findings; report investigations disabled or unconfigured.",
            }
        else:
            try:
                result = self.investigations.start(
                    InvestigationRequest(mode=mode, session_id=session_id)
                )
                investigation_id = result["id"]
            except HTTPException:
                return {"status": "unavailable", "reason": "AI investigation could not be queued."}
        with self.database.session.begin() as db:
            db.get(Report, identifier).investigation_id = investigation_id
        deadline = monotonic() + self.config.investigation_wait_seconds
        while True:
            result = self.investigations.get(investigation_id)
            if (
                result["status"]
                not in {
                    "queued",
                    "collecting_evidence",
                    "selecting_tools",
                    "executing_tools",
                    "analyzing",
                    "verifying",
                }
                or monotonic() >= deadline
            ):
                break
            self.transition(identifier, "waiting_for_investigation")
            await asyncio.sleep(0.1)
        result.pop("events", None)
        result["tools"] = self.investigations.calls(investigation_id, 0, 100)["items"]
        if result["status"] in {
            "queued",
            "collecting_evidence",
            "selecting_tools",
            "executing_tools",
            "analyzing",
            "verifying",
        }:
            result["reason"] = (
                "AI is incomplete at the report's bounded wait limit. Regenerate later "
                "to include newer findings; the investigation continues independently."
            )
        elif result["status"] == "awaiting_approval":
            result["reason"] = "Human approval is pending; the report executes no action."
        elif result.get("error"):
            result["reason"] = result["error"]
        return self.redactor.clean(result)

    async def _run(self, identifier):
        stage = "queue"
        try:
            async with self.workers:
                with self.database.session() as db:
                    report = db.get(Report, identifier)
                    mode = report.mode
                    session_id = report.process_session_id or report.system_session_id
                    allow_new = report.use_ai
                stage = "analysis"
                self.transition(identifier, "waiting_for_analysis")
                try:
                    await self._analysis(mode, session_id)
                except Exception:
                    logger.warning("Report analytics unavailable; using measured summary fallback")
                stage = "investigation"
                try:
                    ai = await self._investigation(identifier, mode, session_id, allow_new)
                except Exception as exc:
                    logger.warning("Report AI unavailable: type=%s", type(exc).__name__)
                    ai = {
                        "status": "unavailable",
                        "reason": "AI findings could not be retrieved; "
                        "the report uses stored measurements. Retry investigation and regenerate.",
                    }
                self.transition(identifier, "generating")
                stage = "snapshot"
                data, records = await asyncio.to_thread(
                    snapshot, self.database, mode, session_id, ai, self.redactor
                )
                stage = "render"
                artifacts = await asyncio.to_thread(render, data, records)
                stage = "persist"
                with self.database.session.begin() as db:
                    report = db.get(Report, identifier)
                    for kind, name, media_type, content in artifacts:
                        db.add(
                            ReportArtifact(
                                id=str(uuid4()),
                                report_id=identifier,
                                kind=kind,
                                name=name,
                                media_type=media_type,
                                content=content,
                                sha256=hashlib.sha256(content).hexdigest(),
                            )
                        )
                    report.snapshot = data
                    report.status, report.active_key = "completed", None
                    report.completed_at = utc_now()
        except asyncio.CancelledError:
            self._fail(identifier, "interrupted", "Generation interrupted; regenerate the report")
        except Exception as exc:
            # Exception text may contain evidence or user paths. Only log a class name.
            frame, line = list(walk_tb(exc.__traceback__))[-1]
            logger.error(
                "Report generation failed: id=%s stage=%s type=%s at=%s:%s",
                identifier,
                stage,
                type(exc).__name__,
                frame.f_code.co_name,
                line,
            )
            self._fail(
                identifier, "error", "Report generation failed; retry or check backend diagnostics"
            )
        finally:
            self.tasks.pop(identifier, None)

    def _fail(self, identifier, status, error):
        with self.database.session.begin() as db:
            report = db.get(Report, identifier)
            report.status, report.error = status, error
            report.active_key, report.completed_at = None, utc_now()

    def get(self, identifier):
        with self.database.session() as db:
            columns = [
                column
                for column in Report.__table__.columns
                if column.name not in {"snapshot", "active_key"}
            ]
            row = db.execute(select(*columns).where(Report.id == identifier)).mappings().first()
            if row is None:
                raise HTTPException(404, "Report not found")
            result = dict(row)
            result["session_id"] = row["process_session_id"] or row["system_session_id"]
            result["artifacts"] = [
                dict(item._mapping)
                for item in db.execute(
                    select(
                        ReportArtifact.id,
                        ReportArtifact.kind,
                        ReportArtifact.name,
                        ReportArtifact.media_type,
                        func.length(ReportArtifact.content).label("bytes"),
                        ReportArtifact.sha256,
                    ).where(ReportArtifact.report_id == identifier)
                ).all()
            ]
        return self.redactor.clean(result)

    def history(self, mode, session_id, offset, limit):
        filters = [Report.mode == mode]
        if session_id:
            filters.append(Report.scope_key == f"{mode}:{session_id}")
        with self.database.session() as db:
            identifiers = db.scalars(
                select(Report.id)
                .where(*filters)
                .order_by(Report.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
            total = db.scalar(select(func.count()).select_from(Report).where(*filters))
        return {
            "items": [self.get(identifier) for identifier in identifiers],
            "total": total,
            "offset": offset,
            "limit": limit,
        }

    def preview(self, identifier):
        result = self.get(identifier)
        if result["status"] != "completed":
            raise HTTPException(409, "Report is not complete")
        with self.database.session() as db:
            data = db.get(Report, identifier).snapshot
        data = self.redactor.clean(data)
        return {
            "report": result,
            "snapshot": data,
            "presentation": data.get("presentation") or build_presentation(data),
            "legacy_layout": "presentation" not in data,
        }

    def artifact(self, identifier, kind, name):
        if self.get(identifier)["status"] != "completed":
            raise HTTPException(409, "Report is not complete")
        with self.database.session() as db:
            artifact = db.scalar(
                select(ReportArtifact).where(
                    ReportArtifact.report_id == identifier,
                    ReportArtifact.kind == kind,
                    ReportArtifact.name == name,
                )
            )
            if artifact is None:
                raise HTTPException(404, "Artifact unavailable; inspect report limitations")
            if hashlib.sha256(artifact.content).hexdigest() != artifact.sha256:
                raise HTTPException(409, "Artifact integrity check failed; regenerate the report")
            return artifact.content, artifact.media_type

    async def shutdown(self):
        self.closing = True
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
