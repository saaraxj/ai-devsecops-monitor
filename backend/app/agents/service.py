import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app.agents.diagnostics import failure_for, log_failure, sdk_versions
from app.agents.intelligence import assess, validate_claims
from app.agents.provider import GeminiProvider
from app.agents.redaction import Redactor
from app.agents.schemas import ActionProposal, Conclusion
from app.agents.tools import ToolRegistry, bounded_result, compact_system_sample
from app.agents.workflow import build_workflow
from app.analytics.data import load_session
from app.db.models import (
    AgentApproval,
    AgentToolCall,
    Anomaly,
    Investigation,
    InvestigationEvent,
    utc_now,
)
from app.monitoring.processes import open_process, read_sample
from app.monitoring.system import SystemCollector

ACTIVE = (
    "queued",
    "collecting_evidence",
    "selecting_tools",
    "executing_tools",
    "analyzing",
    "verifying",
)


def fields(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


class InvestigationRuntime:
    def __init__(self, service, investigation_id, context, provider):
        self.service, self.id, self.context, self.provider = (
            service,
            investigation_id,
            context,
            provider,
        )
        self.calls = 0
        self.stage = "collecting_evidence"

    def transition(self, state, summary):
        self.stage = state
        self.service.transition(self.id, state, summary)

    def note(self, summary):
        self.service.note(self.id, summary)

    def remaining(self):
        return self.service.config.max_tool_calls - self.calls

    async def tool(self, name, arguments):
        if self.remaining() <= 0:
            return {"status": "denied", "error": "tool_budget_exhausted"}
        self.calls += 1
        identifier = str(uuid4())
        with self.service.database.session.begin() as db:
            db.add(
                AgentToolCall(
                    id=identifier,
                    investigation_id=self.id,
                    ordinal=self.calls,
                    name=str(name)[:100],
                    arguments=self.service.redactor.clean(arguments),
                    result={},
                    status="running",
                    started_at=utc_now(),
                )
            )
        try:
            async with asyncio.timeout(self.service.config.tool_timeout_seconds + 8):
                result = await asyncio.to_thread(
                    self.service.tools.execute, name, arguments, self.context
                )
        except ValidationError:
            result = {"status": "denied", "error": "invalid_tool_arguments"}
        except PermissionError:
            result = {"status": "denied", "error": "source_permission_or_boundary_denied"}
        except (FileNotFoundError, NotImplementedError):
            result = {"status": "unavailable", "error": "source_unavailable"}
        except TimeoutError:
            result = {"status": "error", "error": "tool_timeout"}
        except (OSError, ValueError):
            result = {"status": "unavailable", "error": "source_unavailable_or_limit_exceeded"}
        except asyncio.CancelledError:
            self._finish_tool(identifier, {"status": "error", "error": "investigation_interrupted"})
            raise
        except Exception:
            result = {"status": "error", "error": "tool_failed"}
        return self._finish_tool(identifier, result)

    def _finish_tool(self, identifier, result):
        if (
            result.get("status") == "completed"
            and result.get("scope") == "live selected process, after original capture"
        ):
            result["facts"] = [
                {
                    "id": f"live:{identifier}:{field}",
                    "value": result[field],
                    "unit": "bytes" if field == "rss_bytes" else "count",
                    "text": f"Live process {field}: {result[field]}; measured after "
                    "the original capture, not proof of its historical state.",
                }
                for field in ("rss_bytes", "threads")
            ]
        result = bounded_result(result, self.service.redactor)
        with self.service.database.session.begin() as db:
            call = db.get(AgentToolCall, identifier)
            call.status, call.result, call.ended_at = result["status"], result, utc_now()
        return {"evidence_id": f"tool:{identifier}", "tool": call.name, **result}

    async def select(self, state):
        self.stage = "native_function_call"
        async with asyncio.timeout(self.service.config.ai_timeout_seconds):
            decision = await self.provider.select(self.service.redactor.clean(state))
        self.stage = "tool_selection_validation"
        if not isinstance(decision, dict) or not isinstance(decision.get("calls"), list):
            raise ValueError("Malformed tool selection")
        if len(decision["calls"]) > 12:
            raise ValueError("Too many tool requests")
        for call in decision["calls"]:
            if (
                not isinstance(call, dict)
                or not isinstance(call.get("name"), str)
                or not isinstance(call.get("args"), dict)
            ):
                raise ValueError("Malformed tool request")
            if len(call["name"]) > 100 or len(json.dumps(call["args"])) > 4096:
                raise ValueError("Tool request exceeds size limit")
        decision["summary"] = str(decision.get("summary", "Tool selection returned"))[:1000]
        return decision

    def tool_response(self, call, result):
        if record := getattr(self.provider, "record_tool_result", None):
            record(call, result)

    async def conclude(self, state):
        self.stage = "structured_output"
        state = {**state, "intelligence": self.assessment(state["evidence"])}
        async with asyncio.timeout(self.service.config.ai_timeout_seconds):
            response = await self.provider.conclude(self.service.redactor.clean(state))
        self.stage = "structured_output_parse"
        value = response.model_dump() if isinstance(response, Conclusion) else response
        return Conclusion.model_validate(self.service.redactor.clean(value))

    def assessment(self, evidence):
        profile = next(
            (
                e["intelligence"]
                for e in evidence
                if e.get("tool") == "get_session_metrics"
                and e.get("status") == "completed"
                and "intelligence" in e
            ),
            {},
        )
        return assess(profile, evidence, self.context)

    def save_conclusion(self, conclusion, evidence):
        self.stage = "evidence_validation"
        checks = validate_claims(conclusion, evidence)
        intelligence = self.assessment(evidence)
        intelligence["evidence_facts"] = [
            f for e in evidence if e.get("status") == "completed" for f in e.get("facts", [])
        ]
        intelligence["withheld_claims"] = []
        accepted_checks = []
        conclusion = conclusion.model_copy(deep=True)
        for section in ("observations", "hypotheses", "recommendations"):
            accepted = []
            for check in (c for c in checks if c["section"] == section):
                claim = getattr(conclusion, section)[check["index"]]
                if check["status"] == "withheld":
                    intelligence["withheld_claims"].append({**check, "text": claim.text})
                else:
                    accepted_checks.append({**check, "index": len(accepted)})
                    accepted.append(claim)
            setattr(conclusion, section, accepted)
        intelligence["claim_validation"] = accepted_checks
        ranking = []
        for index, hypothesis in enumerate(conclusion.hypotheses):
            ranking.append(
                {
                    "index": index,
                    "supporting_fact_ids": list(dict.fromkeys(hypothesis.fact_ids)),
                    "contradictory_fact_ids": list(
                        dict.fromkeys(hypothesis.contradictory_fact_ids)
                    ),
                    "support_balance": len(set(hypothesis.fact_ids))
                    - len(set(hypothesis.contradictory_fact_ids)),
                }
            )
        intelligence["hypothesis_ranking"] = sorted(ranking, key=lambda r: -r["support_balance"])
        intelligence["ranking_method"] = (
            "Distinct cited supporting facts minus contradictory facts; "
            "ties retain provider order. Ranking is not a causal probability."
        )
        with self.service.database.session.begin() as db:
            row = db.get(Investigation, self.id)
            row.conclusion = {**conclusion.model_dump(), "intelligence": intelligence}
            if conclusion.proposal:
                db.add(
                    AgentApproval(
                        id=str(uuid4()),
                        investigation_id=self.id,
                        proposal=conclusion.proposal.model_dump(),
                        created_at=utc_now(),
                        expires_at=(datetime.now(UTC) + timedelta(hours=1)).isoformat(),
                        status="pending",
                        result={},
                    )
                )
        if conclusion.proposal:
            self.transition(
                "awaiting_approval",
                "Additional read-only capture requires an explicit approval decision",
            )
        return bool(conclusion.proposal)

    def complete(self, evidence):
        with self.service.database.session.begin() as db:
            db.get(Investigation, self.id).verification = evidence
        self.service.finish(self.id, "completed", None)


class InvestigationService:
    def __init__(self, database, config, provider_factory=None):
        self.database, self.config = database, config
        self.tools = ToolRegistry(database, config)
        self.redactor = Redactor([config.api_key.get_secret_value()])
        self.provider_factory = provider_factory or GeminiProvider
        self.tasks = {}
        self.workers = asyncio.Semaphore(2)
        self.decision_lock = asyncio.Lock()

    def availability(self):
        configured = (
            bool(self.config.api_key.get_secret_value()) and not self.config.configuration_error
        )
        return self.redactor.clean(
            {
                "configured": configured,
                "model": self.config.model,
                "reason": self.config.configuration_error
                or (
                    None
                    if configured
                    else "AI investigation unavailable: configure GEMINI_API_KEY in backend .env"
                ),
                "capabilities": self.tools.capabilities(),
                "live_connection_verified": False,
                "sdk_versions": sdk_versions(),
                "limits": {
                    "rounds": self.config.max_rounds,
                    "tool_calls": self.config.max_tool_calls,
                    "seconds": self.config.investigation_timeout_seconds,
                },
            }
        )

    def recover(self):
        with self.database.session.begin() as db:
            db.execute(
                update(Investigation)
                .where(Investigation.status.in_(ACTIVE))
                .values(
                    status="interrupted",
                    ended_at=utc_now(),
                    error="Backend restarted; start a new investigation",
                )
            )
            db.execute(
                update(AgentToolCall)
                .where(AgentToolCall.status == "running")
                .values(status="error", ended_at=utc_now(), result={"error": "backend_restarted"})
            )
            db.execute(
                update(AgentApproval)
                .where(AgentApproval.status == "executing")
                .values(
                    status="error",
                    result={
                        "error": "Backend restarted; approved action is not automatically replayed"
                    },
                )
            )

    def context(self, row):
        session_id = row.process_session_id or row.system_session_id
        session, _ = load_session(self.database, row.mode, session_id, include_metrics=False)
        return {
            "mode": row.mode,
            "session_id": session_id,
            "session": session,
            "anomaly_snapshot": row.anomaly_snapshot,
            "workload_context": row.conclusion.get("workload_context", ""),
        }

    def start(self, request):
        load_session(self.database, request.mode, request.session_id, include_metrics=False)
        if len(self.tasks) >= 8:
            raise HTTPException(409, "Investigation queue is full")
        snapshot = {}
        with self.database.session.begin() as db:
            if request.anomaly_id:
                anomaly = db.get(Anomaly, request.anomaly_id)
                if (
                    anomaly is None
                    or anomaly.analysis_key != f"{request.mode}:{request.session_id}"
                ):
                    raise HTTPException(404, "Anomaly not found in this session/mode")
                snapshot = self.redactor.clean(fields(anomaly))
            identifier = str(uuid4())
            status = "queued" if self.availability()["configured"] else "unavailable"
            row = Investigation(
                id=identifier,
                mode=request.mode,
                process_session_id=request.session_id if request.mode == "process" else None,
                system_session_id=request.session_id if request.mode == "system" else None,
                anomaly_id=request.anomaly_id,
                anomaly_snapshot=snapshot,
                status=status,
                created_at=utc_now(),
                model=self.config.model,
                conclusion={"workload_context": self.redactor.text(request.workload_context)}
                if request.workload_context
                else {},
                verification={},
                error=None if status == "queued" else self.availability()["reason"],
                ended_at=None if status == "queued" else utc_now(),
            )
            db.add(row)
        self.note(identifier, "Investigation requested" if status == "queued" else row.error)
        if status == "queued":
            self.tasks[identifier] = asyncio.create_task(self._investigate(identifier))
        return self.get(identifier)

    def transition(self, identifier, state, summary):
        with self.database.session.begin() as db:
            db.get(Investigation, identifier).status = state
            db.add(
                InvestigationEvent(
                    investigation_id=identifier,
                    timestamp=utc_now(),
                    state=state,
                    summary=self.redactor.text(summary)[:1000],
                )
            )

    def note(self, identifier, summary):
        with self.database.session.begin() as db:
            row = db.get(Investigation, identifier)
            db.add(
                InvestigationEvent(
                    investigation_id=identifier,
                    timestamp=utc_now(),
                    state=row.status,
                    summary=self.redactor.text(str(summary))[:1000],
                )
            )

    def finish(self, identifier, state, error):
        self.transition(
            identifier,
            state,
            error or "Investigation finished; review evidence and qualified AI findings",
        )
        with self.database.session.begin() as db:
            row = db.get(Investigation, identifier)
            row.error, row.ended_at = error, utc_now()

    async def _investigate(self, identifier):
        runtime = None
        try:
            async with self.workers, asyncio.timeout(self.config.investigation_timeout_seconds):
                with self.database.session() as db:
                    context = self.context(db.get(Investigation, identifier))
                provider = self.provider_factory(self.config, self.tools)
                runtime = InvestigationRuntime(self, identifier, context, provider)
                graph = build_workflow(runtime)
                with tracing_context(enabled=False):
                    await graph.ainvoke(
                        {
                            "context": context,
                            "capabilities": self.tools.capabilities(),
                            "evidence": [],
                            "calls": [],
                            "round": 0,
                            "conclusion": {},
                            "awaiting_approval": False,
                            "limits": {
                                "rounds": self.config.max_rounds,
                                "tool_calls": self.config.max_tool_calls,
                            },
                        },
                        config={"recursion_limit": self.config.max_rounds * 2 + 8},
                    )
        except asyncio.CancelledError:
            self.finish(
                identifier, "interrupted", "Investigation cancelled during backend shutdown"
            )
        except Exception as exc:
            failure = failure_for(
                exc,
                runtime.stage if runtime else "initialization",
                self.config.model,
                self.redactor,
            )
            log_failure(failure, identifier)
            self.finish(identifier, "failed", failure.public_message)
        finally:
            self.tasks.pop(identifier, None)

    def get(self, identifier):
        with self.database.session() as db:
            row = db.get(Investigation, identifier)
            if row is None:
                raise HTTPException(404, "Investigation not found")
            result = fields(row)
            result["session_id"] = row.process_session_id or row.system_session_id
            result["events"] = [
                fields(event)
                for event in db.scalars(
                    select(InvestigationEvent)
                    .where(InvestigationEvent.investigation_id == identifier)
                    .order_by(InvestigationEvent.id)
                ).all()
            ]
            approval = db.scalar(
                select(AgentApproval).where(AgentApproval.investigation_id == identifier)
            )
            result["approval"] = fields(approval) if approval else None
        return self.redactor.clean(result)

    def history(self, mode, session_id, offset, limit):
        filters = [Investigation.mode == mode]
        if session_id:
            filters.append(
                (
                    Investigation.process_session_id
                    if mode == "process"
                    else Investigation.system_session_id
                )
                == session_id
            )
        with self.database.session() as db:
            rows = db.scalars(
                select(Investigation)
                .where(*filters)
                .order_by(Investigation.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
            return self.redactor.clean(
                {
                    "items": [fields(row) for row in rows],
                    "offset": offset,
                    "limit": limit,
                    "total": db.scalar(
                        select(func.count()).select_from(Investigation).where(*filters)
                    ),
                }
            )

    def calls(self, identifier, offset, limit):
        self.get(identifier)
        with self.database.session() as db:
            rows = db.scalars(
                select(AgentToolCall)
                .where(AgentToolCall.investigation_id == identifier)
                .order_by(AgentToolCall.ordinal)
                .offset(offset)
                .limit(limit)
            ).all()
            return self.redactor.clean(
                {
                    "items": [fields(row) for row in rows],
                    "offset": offset,
                    "limit": limit,
                    "total": db.scalar(
                        select(func.count())
                        .select_from(AgentToolCall)
                        .where(AgentToolCall.investigation_id == identifier)
                    ),
                }
            )

    async def decide(self, approval_id, decision):
        async with self.decision_lock:
            with self.database.session.begin() as db:
                approval = db.get(AgentApproval, approval_id)
                if approval is None:
                    raise HTTPException(404, "Approval not found")
                if approval.decision:
                    if approval.decision == decision:
                        return self.get(approval.investigation_id)
                    raise HTTPException(409, "Approval already decided")
                investigation = db.get(Investigation, approval.investigation_id)
                if investigation.status != "awaiting_approval" or approval.status != "pending":
                    raise HTTPException(409, "Investigation is not awaiting this approval")
                if datetime.now(UTC) >= datetime.fromisoformat(approval.expires_at):
                    raise HTTPException(409, "Approval expired; start another investigation")
                try:
                    ActionProposal.model_validate(approval.proposal)
                except ValidationError as exc:
                    raise HTTPException(409, "Stored action is not authorized") from exc
                approval.decision, approval.decided_at = decision, utc_now()
                approval.status = "executing" if decision == "approve" else "rejected"
                identifier = investigation.id
                if decision == "reject":
                    investigation.verification = {
                        "status": "skipped",
                        "reason": "User rejected follow-up; no action executed",
                    }
            if decision == "reject":
                self.finish(identifier, "rejected", None)
            else:
                self.transition(
                    identifier, "verifying", "Explicitly approved read-only follow-up queued"
                )
                self.tasks[f"approval:{approval_id}"] = asyncio.create_task(
                    self._followup(approval_id)
                )
            return self.get(identifier)

    async def _followup(self, approval_id):
        identifier = None
        try:
            async with self.workers, asyncio.timeout(15):
                with self.database.session() as db:
                    approval = db.get(AgentApproval, approval_id)
                    identifier = approval.investigation_id
                    if approval.decision != "approve" or approval.status != "executing":
                        raise PermissionError("Action has no current approval")
                    if datetime.now(UTC) >= datetime.fromisoformat(approval.expires_at):
                        raise PermissionError("Approval expired before execution")
                    proposal = ActionProposal.model_validate(approval.proposal)
                    context = self.context(db.get(Investigation, identifier))
                    ordinal = (
                        db.scalar(
                            select(func.count())
                            .select_from(AgentToolCall)
                            .where(AgentToolCall.investigation_id == identifier)
                        )
                        + 1
                    )
                call_id = str(uuid4())
                with self.database.session.begin() as db:
                    db.add(
                        AgentToolCall(
                            id=call_id,
                            investigation_id=identifier,
                            ordinal=ordinal,
                            name="approved_capture_followup",
                            arguments=proposal.arguments.model_dump(),
                            status="running",
                            result={},
                            started_at=utc_now(),
                        )
                    )

                async def capture_step(state):
                    self.note(
                        identifier, "Approved action parameters and authorization revalidated"
                    )
                    return {"result": await self._capture(context, proposal.arguments)}

                def record_step(state):
                    result = bounded_result(state["result"], self.redactor)
                    with self.database.session.begin() as db:
                        approval = db.get(AgentApproval, approval_id)
                        approval.result, approval.status = result, "completed"
                        call = db.get(AgentToolCall, call_id)
                        call.result, call.status, call.ended_at = (
                            result,
                            result["status"],
                            utc_now(),
                        )
                        db.get(Investigation, identifier).verification = {
                            "evidence_id": f"tool:{call_id}",
                            **result,
                        }
                    self.finish(identifier, "completed", None)
                    return {"result": result}

                continuation = StateGraph(dict)
                continuation.add_node("approved_capture", capture_step)
                continuation.add_node("record_verification", record_step)
                continuation.add_edge(START, "approved_capture")
                continuation.add_edge("approved_capture", "record_verification")
                continuation.add_edge("record_verification", END)
                with tracing_context(enabled=False):
                    await continuation.compile().ainvoke({}, config={"recursion_limit": 5})
        except (Exception, asyncio.CancelledError):
            with self.database.session.begin() as db:
                approval = db.get(AgentApproval, approval_id)
                approval.status, approval.result = (
                    "error",
                    {"error": "Follow-up unavailable, interrupted, expired or identity changed"},
                )
                identifier = approval.investigation_id
                db.execute(
                    update(AgentToolCall)
                    .where(
                        AgentToolCall.investigation_id == identifier,
                        AgentToolCall.status == "running",
                    )
                    .values(status="error", ended_at=utc_now(), result=approval.result)
                )
            self.finish(
                identifier,
                "failed",
                "Approved follow-up could not be verified; no remediation was performed",
            )
        finally:
            self.tasks.pop(f"approval:{approval_id}", None)

    @staticmethod
    async def _capture(context, arguments):
        if context["mode"] == "process":
            target = await asyncio.to_thread(
                open_process, context["session"]["pid"], context["session"]["process_create_time"]
            )
        else:
            target = await asyncio.to_thread(SystemCollector)
        samples = []
        started = time.monotonic()
        for _ in range(arguments.samples):
            await asyncio.sleep(arguments.interval_seconds)
            data = (
                await asyncio.to_thread(
                    read_sample, target, context["session"]["process_create_time"]
                )
                if context["mode"] == "process"
                else await asyncio.to_thread(target.sample)
            )
            if context["mode"] == "system":
                data = compact_system_sample(data)
            samples.append({"timestamp": utc_now(), **data})
        return {
            "status": "completed",
            "kind": "approved_read_only_followup",
            "samples": samples,
            "elapsed_seconds": time.monotonic() - started,
            "limitations": "Follow-up data, not the original capture or remediation proof.",
        }

    async def shutdown(self):
        for task in list(self.tasks.values()):
            task.cancel()
        await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)
