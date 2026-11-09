import asyncio
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psutil
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete

from app.agents.config import AgentConfig
from app.agents.redaction import Redactor
from app.agents.scanners import run_scanner, scan_source, snapshot
from app.agents.tools import ToolRegistry, bounded_result
from app.db.models import (
    AgentApproval,
    Anomaly,
    MetricSample,
    MonitoringSession,
    SessionAnalysis,
    SystemMetricSample,
    SystemSession,
)
from app.main import create_app

KEY = "unit-test-secret-key"


def seed(database, mode="process", target=None):
    metadata = {
        "started_at": "2026-01-01T00:00:00Z",
        "stopped_at": "2026-01-01T00:00:03Z",
        "sample_interval_seconds": 1,
        "state": "stopped",
    }
    with database.session.begin() as db:
        if mode == "process":
            pid, created = (
                (target[0]["pid"], target[0]["process_create_time"]) if target else (2147483647, 1)
            )
            db.add(
                MonitoringSession(
                    id="capture",
                    pid=pid,
                    process_name="fixture.exe",
                    process_create_time=created,
                    **metadata,
                )
            )
        else:
            db.add(
                SystemSession(
                    id="capture",
                    baseline_counters={},
                    counter_totals={},
                    counter_coverage=[],
                    **metadata,
                )
            )
        db.flush()
        for index in range(3):
            values = {
                "session_id": "capture",
                "timestamp": f"2026-01-01T00:00:0{index}Z",
                "cpu_percent": 90,
            }
            if mode == "process":
                db.add(MetricSample(**values, rss_bytes=4096, threads=1, process_status="running"))
            else:
                db.add(
                    SystemMetricSample(
                        **values,
                        elapsed_seconds=1,
                        per_core_percent=[],
                        ram_total_bytes=10000,
                        ram_used_bytes=4000,
                        ram_percent=40,
                        network_interfaces={},
                        disk_devices={},
                        storage=[],
                        session_deltas={},
                        warnings=[],
                    )
                )
        db.add(
            SessionAnalysis(
                key=f"{mode}:capture",
                process_session_id="capture" if mode == "process" else None,
                system_session_id="capture" if mode == "system" else None,
                status="complete",
                config={},
                summary={"sample_count": 3},
                ml_status={},
            )
        )
        db.flush()
        db.add(
            Anomaly(
                id=f"anomaly-{mode}",
                analysis_key=f"{mode}:capture",
                timestamp=metadata["started_at"],
                ended_at=metadata["stopped_at"],
                kind="sustained_cpu",
                metrics=["cpu_percent"],
                method="Rule-Based",
                severity="High",
                explanation="Stored CPU evidence",
                evidence={"threshold": 85},
            )
        )


@pytest.fixture
def agent_config(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "unsafe.py").write_text("value = eval(input())\n", encoding="utf-8")
    log = tmp_path / "application.log"
    log.write_text(
        f"observed-event password=private-password GEMINI_API_KEY={KEY}\n", encoding="utf-8"
    )
    return AgentConfig(
        api_key=SecretStr(KEY), log_sources={"app": log}, scan_roots={"project": source}
    )


class ScriptedProvider:
    def __init__(self, config, registry):
        self.rounds = 0

    async def select(self, state):
        assert KEY not in json.dumps(state)
        assert "private-password" not in json.dumps(state)
        self.rounds += 1
        if self.rounds == 1:
            return {
                "calls": [{"name": "read_authorized_log", "args": {"source": "app"}}],
                "summary": "Inspect the explicitly authorized application log",
            }
        if self.rounds == 2:
            assert any("observed-event" in str(item) for item in state["evidence"])
            return {
                "calls": [
                    {
                        "name": "run_security_scan",
                        "args": {"project": "project", "scanner": "bandit"},
                    }
                ],
                "summary": "Use the returned log evidence to select a bounded static check",
            }
        return {"calls": [], "summary": "Available evidence collected"}

    async def conclude(self, state):
        reference = state["evidence"][0]["evidence_id"]
        return {
            "observations": [
                {"text": "Stored capture contains CPU samples.", "evidence_ids": [reference]}
            ],
            "hypotheses": [
                {
                    "text": "CPU work may explain utilization; source causation is unverified.",
                    "confidence": "low",
                    "evidence_ids": [reference],
                }
            ],
            "recommendations": [
                {"text": "Compare against another bounded capture.", "evidence_ids": [reference]}
            ],
            "uncertainties": ["A static finding does not establish performance causation."],
        }


def wait(
    client,
    identifier,
    statuses=("completed", "failed", "unavailable", "awaiting_approval", "rejected"),
):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        result = client.get(f"/api/investigations/{identifier}").json()
        if result["status"] in statuses:
            return result
        time.sleep(0.02)
    pytest.fail(f"Investigation did not finish: {result}")


@pytest.mark.parametrize("mode", ["process", "system"])
def test_langgraph_multistep_tools_evidence_redaction_and_persistence(settings, agent_config, mode):
    with TestClient(create_app(settings, agent_config, ScriptedProvider)) as client:
        database = client.app.state.investigations.database
        seed(database, mode)
        result = client.post(
            "/api/investigations",
            json={"mode": mode, "session_id": "capture", "anomaly_id": f"anomaly-{mode}"},
        )
        assert result.status_code == 200
        identifier = result.json()["id"]
        investigation = wait(client, identifier)
        assert investigation["status"] == "completed", investigation
        calls = client.get(f"/api/investigations/{identifier}/tools").json()
        assert [call["name"] for call in calls["items"]] == [
            "get_session_metrics",
            "get_session_anomalies",
            "read_authorized_log",
            "run_security_scan",
            "verify_session_integrity",
        ]
        assert all(call["status"] == "completed" for call in calls["items"])
        assert (
            calls["items"][3]["result"]["finding_count"] > 0
        )  # Actual Bandit execution, not a fabricated finding.
        assert "private-password" not in json.dumps(calls) and KEY not in json.dumps(investigation)
        states = [item["state"] for item in investigation["events"]]
        assert (
            states.count("selecting_tools") >= 3
            and "executing_tools" in states
            and "verifying" in states
        )
        assert investigation["conclusion"]["hypotheses"][0]["confidence"] == "low"
        assert investigation["verification"]["passed"]
        assert client.get(f"/api/investigations?mode={mode}&limit=1").json()["total"] == 1
        # M3 reruns may delete/recreate anomalies; an investigation retains its snapshot.
        with database.session.begin() as db:
            db.execute(delete(Anomaly).where(Anomaly.id == f"anomaly-{mode}"))
        assert (
            client.get(f"/api/investigations/{identifier}").json()["anomaly_snapshot"]["id"]
            == f"anomaly-{mode}"
        )
    with TestClient(create_app(settings, AgentConfig())) as client:
        assert client.get(f"/api/investigations/{identifier}").json()["status"] == "completed"


class FinalOnly(ScriptedProvider):
    async def select(self, state):
        return {"calls": [], "summary": "Use the real stored evidence already available"}


class ProposalProvider(FinalOnly):
    async def conclude(self, state):
        conclusion = await super().conclude(state)
        conclusion["proposal"] = {
            "action": "capture_followup",
            "arguments": {"samples": 1, "interval_seconds": 0.2},
            "reason": "Compare current measurements",
            "expected_impact": "One read-only sample",
            "risks": "Small sampling overhead and additional local telemetry",
        }
        return conclusion


@pytest.mark.parametrize("mode", ["process", "system"])
def test_explicit_approval_executes_only_bounded_followup(settings, agent_config, target, mode):
    with TestClient(create_app(settings, agent_config, ProposalProvider)) as client:
        seed(client.app.state.investigations.database, mode, target)
        identifier = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()["id"]
        pending = wait(client, identifier)
        assert (
            pending["status"] == "awaiting_approval" and pending["approval"]["status"] == "pending"
        )
        assert client.get(f"/api/investigations/{identifier}/tools").json()["total"] == 2
        approval = pending["approval"]["id"]
        assert (
            client.post(
                f"/api/approvals/{approval}/decision",
                json={"decision": "approve", "action": "terminate"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/approvals/{approval}/decision", json={"decision": "approve"}
            ).status_code
            == 200
        )
        completed = wait(client, identifier)
        assert completed["status"] == "completed", completed
        assert len(completed["verification"]["samples"]) == 1
        assert completed["verification"]["kind"] == "approved_read_only_followup"
        assert completed["approval"]["decision"] == "approve" and target[1].poll() is None
        assert (
            client.post(
                f"/api/approvals/{approval}/decision", json={"decision": "approve"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/approvals/{approval}/decision", json={"decision": "reject"}
            ).status_code
            == 409
        )
        assert client.get(f"/api/investigations/{identifier}/tools").json()["total"] == 3


def test_rejection_expiry_and_tampered_actions_cannot_execute(settings, agent_config, monkeypatch):
    calls = []

    async def forbidden(*args):
        calls.append(args)
        raise AssertionError("Action must not execute")

    with TestClient(create_app(settings, agent_config, ProposalProvider)) as client:
        service = client.app.state.investigations
        monkeypatch.setattr(service, "_capture", forbidden)
        seed(service.database)

        def proposed():
            identifier = client.post(
                "/api/investigations", json={"mode": "process", "session_id": "capture"}
            ).json()["id"]
            return wait(client, identifier)

        rejected = proposed()
        aid = rejected["approval"]["id"]
        assert (
            client.post(f"/api/approvals/{aid}/decision", json={"decision": "reject"}).json()[
                "status"
            ]
            == "rejected"
        )
        expired = proposed()
        aid = expired["approval"]["id"]
        with service.database.session.begin() as db:
            db.get(AgentApproval, aid).expires_at = (
                datetime.now(UTC) - timedelta(seconds=1)
            ).isoformat()
        assert (
            client.post(f"/api/approvals/{aid}/decision", json={"decision": "approve"}).status_code
            == 409
        )
        changed = proposed()
        aid = changed["approval"]["id"]
        with service.database.session.begin() as db:
            row = db.get(AgentApproval, aid)
            row.proposal = {**row.proposal, "action": "terminate_process"}
        assert (
            client.post(f"/api/approvals/{aid}/decision", json={"decision": "approve"}).status_code
            == 409
        )
        assert calls == []


def test_pending_approval_survives_restart_without_rerunning_gemini(settings, agent_config):
    with TestClient(create_app(settings, agent_config, ProposalProvider)) as client:
        seed(client.app.state.investigations.database, "system")
        identifier = client.post(
            "/api/investigations", json={"mode": "system", "session_id": "capture"}
        ).json()["id"]
        aid = wait(client, identifier)["approval"]["id"]
    with TestClient(create_app(settings, AgentConfig())) as client:
        assert (
            client.post(f"/api/approvals/{aid}/decision", json={"decision": "approve"}).status_code
            == 200
        )
        assert wait(client, identifier)["status"] == "completed"


@pytest.mark.parametrize(
    "failure", ["provider", "malformed", "fake_reference", "dangerous_proposal", "timeout"]
)
def test_provider_failures_are_explicit_and_do_not_expose_keys(settings, agent_config, failure):
    class Broken(FinalOnly):
        async def select(self, state):
            if failure == "provider":
                raise RuntimeError(f"API key: {KEY}")
            if failure == "malformed":
                return {"calls": "invalid"}
            if failure == "timeout":
                await asyncio.sleep(1)
            return await super().select(state)

        async def conclude(self, state):
            result = await super().conclude(state)
            if failure == "fake_reference":
                result["observations"][0]["evidence_ids"] = ["tool:invented"]
            if failure == "dangerous_proposal":
                result["proposal"] = {"action": "shell", "command": "evil"}
            return result

    config = agent_config.model_copy(update={"ai_timeout_seconds": 0.1})
    with TestClient(create_app(settings, config, Broken)) as client:
        seed(client.app.state.investigations.database)
        identifier = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()["id"]
        result = wait(client, identifier)
        assert result["status"] == "failed" and result["error"]
        assert KEY not in json.dumps(result) and result["conclusion"] == {}
        assert client.get("/api/health").json()["status"] == "ok"


def test_tool_budget_prevents_infinite_selection(settings, agent_config):
    class Repeater(FinalOnly):
        async def select(self, state):
            return {"calls": [{"name": "verify_session_integrity", "args": {}}]}

    config = agent_config.model_copy(update={"max_rounds": 6, "max_tool_calls": 5})
    with TestClient(create_app(settings, config, Repeater)) as client:
        seed(client.app.state.investigations.database)
        identifier = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()["id"]
        assert wait(client, identifier)["status"] == "completed"
        assert client.get(f"/api/investigations/{identifier}/tools").json()["total"] == 5


def test_unavailable_gemini_api_validation_and_origin_restrictions(settings):
    with TestClient(create_app(settings, AgentConfig())) as client:
        seed(client.app.state.investigations.database)
        assert not client.get("/api/investigations/status").json()["configured"]
        result = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()
        assert result["status"] == "unavailable" and "GEMINI_API_KEY" in result["error"]
        assert client.get(f"/api/investigations/{result['id']}/tools").json()["total"] == 0
        assert (
            client.post(
                "/api/investigations", json={"mode": "system", "session_id": "capture"}
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/api/investigations",
                json={"mode": "process", "session_id": "capture", "anomaly_id": "missing"},
            ).status_code
            == 404
        )
        assert client.get("/api/investigations/missing").status_code == 404
        assert (
            client.post("/api/approvals/missing/decision", json={"decision": "approve"}).status_code
            == 404
        )
        assert (
            client.post(
                "/api/investigations",
                headers={"Origin": "https://evil.invalid"},
                json={"mode": "process", "session_id": "capture"},
            ).status_code
            == 403
        )


@pytest.mark.parametrize(
    "name,arguments",
    [
        ("shell", {"command": "evil"}),
        ("terminate_process", {"pid": 1}),
        ("inspect_process", {"pid": 1}),
        ("read_authorized_log", {"source": "../secret"}),
        ("read_authorized_log", {"source": "app", "path": "/etc/passwd"}),
        ("run_security_scan", {"project": "project", "scanner": "bandit", "command": "evil"}),
    ],
)
def test_unauthorized_model_tool_requests_are_audited_and_never_executed(
    settings, agent_config, name, arguments
):
    class Unauthorized(FinalOnly):
        async def select(self, state):
            return (
                {"calls": [{"name": name, "args": arguments}]}
                if state["round"] == 0
                else {"calls": []}
            )

    with TestClient(create_app(settings, agent_config, Unauthorized)) as client:
        seed(client.app.state.investigations.database)
        identifier = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()["id"]
        assert wait(client, identifier)["status"] == "completed"
        calls = client.get(f"/api/investigations/{identifier}/tools").json()["items"]
        assert calls[2]["status"] == "denied"


def test_process_inspection_checks_exit_permissions_and_pid_reuse(agent_config, monkeypatch):
    registry = ToolRegistry(None, agent_config)
    context = {"mode": "process", "session": {"pid": 10, "process_create_time": 100}}

    class Reused:
        def create_time(self):
            return 200

    monkeypatch.setattr(psutil, "Process", lambda pid: Reused())
    assert registry.inspect_process(context)["error"] == "pid_reused"
    for exception, expected in [
        (psutil.NoSuchProcess(10), "process_exited"),
        (psutil.AccessDenied(10), "process_permission_denied"),
    ]:

        def unavailable(pid, error=exception):
            raise error

        monkeypatch.setattr(psutil, "Process", unavailable)
        assert registry.inspect_process(context)["error"] == expected
    assert registry.inspect_process({"mode": "system"})["status"] == "unavailable"


def test_log_scan_authorization_missing_scanner_and_semgrep_parsing(agent_config, monkeypatch):
    registry = ToolRegistry(None, agent_config)
    assert registry.read_authorized_log({}, "unknown", 10)["status"] == "denied"
    assert registry.run_security_scan({}, "unknown", "bandit")["status"] == "denied"
    monkeypatch.setattr("app.agents.scanners.scanner_available", lambda scanner, config: False)
    assert (
        scan_source(agent_config.scan_roots["project"], "semgrep", agent_config)["error"]
        == "semgrep_not_installed"
    )
    monkeypatch.setattr("app.agents.scanners.scanner_available", lambda scanner, config: True)
    monkeypatch.setattr(
        "app.agents.scanners.run_scanner",
        lambda argv, timeout: {
            "status": "completed",
            "returncode": 0,
            "output": json.dumps(
                {
                    "results": [
                        {
                            "path": str(Path(argv[-1]) / "unsafe.py"),
                            "check_id": "python-eval",
                            "start": {"line": 1},
                            "extra": {"severity": "WARNING", "message": "Review eval"},
                        }
                    ]
                }
            ),
        },
    )
    result = scan_source(agent_config.scan_roots["project"], "semgrep", agent_config)
    assert result["findings"][0]["file"] == "unsafe.py" and result["finding_count"] == 1


def test_file_symlinks_cannot_escape_authorized_sources(tmp_path, agent_config):
    outside = tmp_path / "private.py"
    outside.write_text("private-marker")
    link = agent_config.scan_roots["project"] / "link.py"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Host does not permit symlink creation")
    destination = tmp_path / "snapshot"
    destination.mkdir()
    coverage = snapshot(agent_config.scan_roots["project"], destination)
    assert coverage["skipped"] == 1 and not (destination / "link.py").exists()
    config = agent_config.model_copy(update={"log_sources": {"bad": link}})
    with pytest.raises(PermissionError):
        ToolRegistry(None, config).read_authorized_log({}, "bad", 20)


def test_redactor_covers_credentials_and_quoted_passwords():
    cleaned = Redactor([KEY]).clean(
        {
            "text": f"{KEY} password='two word secret' Authorization: Bearer abc.def.ghi",
            "api_key": "another",
        }
    )
    assert (
        KEY not in str(cleaned)
        and "two word secret" not in str(cleaned)
        and "abc.def.ghi" not in str(cleaned)
    )
    assert cleaned["api_key"] == "[REDACTED]"


def test_system_inventory_cannot_crowd_out_aggregate_evidence(settings, agent_config):
    with TestClient(create_app(settings, AgentConfig())) as client:
        service = client.app.state.investigations
        seed(service.database, "system")
        with service.database.session.begin() as db:
            session = db.get(SystemSession, "capture")
            session.baseline_counters = {
                "disk": {f"disk-{i}": {"read_bytes": i} for i in range(500)}
            }
            for sample in db.query(SystemMetricSample).all():
                sample.disk_devices = {f"disk-{i}": {"read_bytes": i} for i in range(500)}
                sample.per_core_percent = list(range(256))
                sample.upload_bytes_per_second = 1234
        context = {
            "mode": "system",
            "session_id": "capture",
            "session": {"baseline_counters": session.baseline_counters, "counter_coverage": []},
        }
        result = bounded_result(service.tools.get_session_metrics(context), service.redactor)
        assert not result.get("truncated")
        assert result["sample_count"] == 3
        sample = result["latest_samples"][0]
        assert sample["cpu_percent"] == 90 and sample["upload_bytes_per_second"] == 1234
        assert sample["omitted_detail_counts"]["disk_devices"] == 500
        assert sample["omitted_detail_counts"]["per_core_percent"] == 240


def test_owned_scanner_timeout_output_limit_and_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    result = run_scanner(
        [sys.executable, "-c", "import os; print(os.getenv('GEMINI_API_KEY','not-inherited'))"], 5
    )
    assert result["status"] == "completed" and result["output"].strip() == "not-inherited"
    result = run_scanner(
        [
            sys.executable,
            "-c",
            "import sys; print('progress',file=sys.stderr); print('{\"results\":[]}')",
        ],
        5,
    )
    assert json.loads(result["output"]) == {"results": []}
    result = run_scanner([sys.executable, "-c", "import time; time.sleep(30)"], 0.1)
    assert result == {"status": "error", "error": "scanner_timeout"}
    result = run_scanner([sys.executable, "-c", "print('x'*3000000)"], 5)
    assert result == {"status": "error", "error": "scanner_output_limit"}


def test_invalid_optional_config_does_not_disable_monitoring(settings, monkeypatch):
    monkeypatch.setenv("AGENT_LOG_SOURCES", '{"app":"relative.log"}')
    config = AgentConfig.from_env()
    assert config.configuration_error
    with TestClient(create_app(settings, config)) as client:
        assert client.get("/api/health").status_code == 200
        assert not client.get("/api/investigations/status").json()["configured"]


def test_credential_files_and_large_source_files_are_excluded(agent_config, tmp_path):
    secret = tmp_path / ".env"
    secret.write_text("GEMINI_API_KEY=not-for-tools")
    config = agent_config.model_copy(update={"log_sources": {"bad": secret}})
    assert ToolRegistry(None, config).read_authorized_log({}, "bad", 10)["status"] == "denied"
    (agent_config.scan_roots["project"] / "large.py").write_bytes(b"x" * 70000)
    output = tmp_path / "bounded-source"
    output.mkdir()
    coverage = snapshot(agent_config.scan_roots["project"], output)
    assert coverage["skipped"] == 1 and not (output / "large.py").exists()


def test_gemini_adapter_constructs_native_tools_and_uses_only_evidence(agent_config):
    from app.agents.provider import GeminiProvider

    provider = GeminiProvider(agent_config, ToolRegistry(None, agent_config))
    assert provider.selector is not None and provider.writer is not None
    messages = provider.messages(
        {
            "context": {
                "mode": "process",
                "session_id": "capture",
                "session": {"private": "not-sent"},
            },
            "capabilities": {},
            "evidence": [{"evidence_id": "tool:actual", "status": "unavailable"}],
            "round": 1,
            "limits": {},
        }
    )
    assert KEY not in str(messages) and "not-sent" not in str(messages)
    assert "tool:actual" in messages[1].content
