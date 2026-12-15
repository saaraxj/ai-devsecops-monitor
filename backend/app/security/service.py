import asyncio
import hashlib
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from langsmith import tracing_context
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.agents.files import checked_path
from app.agents.redaction import Redactor
from app.db.models import SecurityAudit, utc_now
from app.security.ai import SecurityGeminiProvider, SecurityRegistry, build_security_workflow
from app.security.normalize import deterministic_advice
from app.security.policy import LEVELS, SCANNERS, security_gate
from app.security.runner import AuditRunner, available, snapshot_project


def compare_audits(previous, current):
    before = {f["comparison_key"] for f in previous.findings}
    after = {f["comparison_key"] for f in current["findings"]}
    complete = {s["scanner"] for s in current["scanners"] if s["status"] == "completed"}
    complete &= {s["scanner"] for s in previous.scanners if s["status"] == "completed"}
    return {
        "baseline_id": previous.id,
        "not_observed": [
            f["id"]
            for f in previous.findings
            if f["comparison_key"] not in after and f["scanner"] in complete
        ],
        "remaining": [f["id"] for f in current["findings"] if f["comparison_key"] in before],
        "new": [f["id"] for f in current["findings"] if f["comparison_key"] not in before],
        "unverified": [f["id"] for f in previous.findings if f["scanner"] not in complete],
        "limitation": (
            "Not observed in comparable completed scanner results; not proof "
            "that all vulnerabilities or behavior defects are fixed."
        ),
    }


class SecurityAuditService:
    def __init__(self, database, config, provider_factory=None):
        self.database, self.config = database, config
        self.provider_factory = provider_factory or SecurityGeminiProvider
        self.redactor = Redactor([config.api_key.get_secret_value()])
        self.tasks = {}

    def availability(self):
        return {
            "projects": sorted(self.config.scan_roots),
            "scanners": available(self.config),
            "threshold": self.config.security_threshold,
            "ai_configured": bool(self.config.api_key.get_secret_value())
            and not self.config.configuration_error,
            "configuration_error": self.config.configuration_error,
            "limits": {
                "source_files": 512,
                "snapshot_bytes": 8 * 1024**2,
                "scanner_seconds": self.config.tool_timeout_seconds,
                "audit_scanner_seconds": self.config.investigation_timeout_seconds,
            },
            "scope": (
                "Production scope excludes nested tests/fixtures, generated output "
                "and virtual environments; select a fixture directory directly to scan it. "
                "Bounded source and locked dependency inventories. Dependency "
                "inventories are sent to PyPI/npm; AI is optional."
            ),
        }

    def recover(self):
        with self.database.session.begin() as db:
            db.execute(
                update(SecurityAudit)
                .where(SecurityAudit.status.in_(["queued", "running"]))
                .values(
                    status="interrupted",
                    active_key=None,
                    completed_at=utc_now(),
                    gate={"status": "incomplete"},
                    ai={"status": "unavailable", "error": "Audit interrupted before final review"},
                    error=(
                        "Audit interrupted before completion; run an explicitly authorized re-scan"
                    ),
                )
            )

    def serialize(self, row, detail=True):
        fields = (
            "id",
            "project",
            "status",
            "threshold",
            "started_at",
            "completed_at",
            "previous_id",
            "use_ai",
            "gate",
            "error",
        )
        result = {key: getattr(row, key) for key in fields}
        result["finding_count"] = len(row.findings)
        if detail:
            result.update(
                {
                    key: getattr(row, key)
                    for key in ("coverage", "scanners", "findings", "ai", "comparison")
                }
            )
        return result

    def start(self, body):
        if body.project not in self.config.scan_roots:
            raise HTTPException(403, "Project alias is not explicitly authorized")
        try:
            root = checked_path(self.config.scan_roots[body.project])
            if not root.is_dir():
                raise PermissionError("Not a directory")
        except (OSError, ValueError):
            raise HTTPException(
                403, "Authorized project is unavailable or crosses a filesystem boundary"
            ) from None
        digest = hashlib.sha256(str(root).encode()).hexdigest()
        previous = None
        with self.database.session() as db:
            if body.rescan_of:
                previous = db.get(SecurityAudit, body.rescan_of)
                if not previous:
                    raise HTTPException(404, "Baseline audit not found")
                if (
                    previous.project != body.project
                    or previous.root_digest != digest
                    or previous.status in {"queued", "running"}
                ):
                    raise HTTPException(
                        409,
                        "Re-scan requires the same authorized project/root and a finished baseline",
                    )
        identifier = str(uuid4())
        row = SecurityAudit(
            id=identifier,
            project=body.project,
            root_digest=digest,
            active_key="security",
            status="queued",
            threshold=body.threshold or self.config.security_threshold,
            started_at=utc_now(),
            completed_at=None,
            previous_id=body.rescan_of,
            use_ai=body.use_ai,
            coverage={},
            scanners=[],
            findings=[],
            gate={"status": "incomplete"},
            ai={"status": "pending" if body.use_ai else "disabled"},
            comparison={},
            error=None,
        )
        try:
            with self.database.session.begin() as db:
                db.add(row)
        except IntegrityError:
            raise HTTPException(409, "Another security audit is already running") from None
        task = asyncio.create_task(self.run(identifier, root))
        self.tasks[identifier] = task
        task.add_done_callback(lambda _: self.tasks.pop(identifier, None))
        return self.serialize(row)

    def save(self, identifier, **values):
        with self.database.session.begin() as db:
            row = db.get(SecurityAudit, identifier)
            for key, value in self.redactor.clean(values).items():
                setattr(row, key, value)

    async def run(self, identifier, root):
        try:
            self.save(identifier, status="running")
            with tempfile.TemporaryDirectory(prefix="appmonitor-security-") as directory:
                target = Path(directory)
                coverage = await asyncio.to_thread(snapshot_project, root, target)
                self.save(
                    identifier,
                    coverage={
                        "source_files": len(coverage["files"]),
                        "manifests": coverage["manifests"],
                        "bytes": coverage["bytes"],
                        "excluded": coverage["skipped"][:20],
                        "scope_exclusions": coverage.get("scope_exclusions", []),
                        "partial": bool(coverage["skipped"]),
                    },
                )
                runner = AuditRunner(target, coverage, self.config)
                row = self.get(identifier)
                ai = {
                    "status": "disabled",
                    "recommendations": [],
                    "selection": "deterministic applicability",
                }
                provider = None
                if row["use_ai"]:
                    ai["status"] = "unavailable"
                    ai["error"] = "Gemini is not configured; deterministic audit remains available"
                    if self.availability()["ai_configured"]:
                        try:
                            provider = self.provider_factory(self.config, SecurityRegistry())
                            ai.update(status="pending", error=None)
                        except Exception:
                            ai["error"] = "AI provider initialization unavailable"

                def progress(scanner, state, results):
                    statuses = {
                        s["scanner"]: {k: v for k, v in s.items() if k != "findings"}
                        for s in results
                    }
                    if scanner not in statuses:
                        statuses[scanner] = {"scanner": scanner, "status": state, "errors": []}
                    self.save(
                        identifier,
                        scanners=[
                            statuses.get(s, {"scanner": s, "status": "pending", "errors": []})
                            for s in SCANNERS
                        ],
                    )

                runtime = SimpleNamespace(
                    runner=runner,
                    config=self.config,
                    threshold=row["threshold"],
                    provider=provider,
                    ai=ai,
                    native_calls={},
                    progress=progress,
                )
                with tracing_context(enabled=False):
                    result = await build_security_workflow(runtime).ainvoke(
                        {
                            "project": row["project"],
                            "applicable": runner.applicable,
                            "availability": runner.availability,
                            "evidence": [],
                        }
                    )
                findings = sorted(
                    result["evidence"],
                    key=lambda f: (-LEVELS.get(f["severity"], 5), f["vulnerability_id"], f["id"]),
                )
                findings = [
                    {**f, "manual_recommendation": deterministic_advice(f)} for f in findings
                ]
                scanners = [
                    {k: v for k, v in s.items() if k != "findings"} for s in result["results"]
                ]
                gate = security_gate(findings, scanners, row["threshold"])
                comparison = {}
                if row["previous_id"]:
                    with self.database.session() as db:
                        comparison = compare_audits(
                            db.get(SecurityAudit, row["previous_id"]),
                            {"findings": findings, "scanners": scanners},
                        )
                self.save(
                    identifier,
                    status="completed",
                    completed_at=utc_now(),
                    active_key=None,
                    findings=findings,
                    scanners=scanners,
                    gate=gate,
                    ai=result["ai"],
                    comparison=comparison,
                )
        except Exception:
            self.save(
                identifier,
                status="error",
                completed_at=utc_now(),
                active_key=None,
                gate={"status": "incomplete"},
                error="Audit did not complete; no passing security claim is made",
            )

    def get(self, identifier):
        with self.database.session() as db:
            row = db.get(SecurityAudit, identifier)
            if not row:
                raise HTTPException(404, "Audit not found")
            return self.serialize(row)

    def history(self, offset, limit):
        with self.database.session() as db:
            rows = db.scalars(
                select(SecurityAudit)
                .order_by(SecurityAudit.started_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
            return {
                "items": [self.serialize(row, False) for row in rows],
                "total": db.scalar(select(func.count()).select_from(SecurityAudit)),
                "offset": offset,
                "limit": limit,
            }

    async def shutdown(self):
        # Scanner-owned subprocesses have hard deadlines; drain rather than deleting
        # their snapshots while a worker thread is still reading them.
        if self.tasks:
            await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)
