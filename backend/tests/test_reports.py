import asyncio
import csv
import hashlib
import io
import json
import time

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pypdf import PdfReader
from sqlalchemy import select
from test_agents import agent_config as agent_config

from app.agents.config import AgentConfig
from app.analytics.rules import RuleConfig
from app.db.models import (
    AgentApproval,
    Anomaly,
    MetricSample,
    Report,
    ReportArtifact,
    SessionAnalysis,
    SystemMetricSample,
)
from app.main import create_app
from app.reporting.config import ReportConfig
from app.reporting.data import csv_bytes

CONFIG = ReportConfig(investigation_wait_seconds=2, analysis_wait_seconds=1)


def seed(client, mode):
    from test_agents import seed as seed_capture

    seed_capture(client.app.state.reports.database, mode)
    database = client.app.state.reports.database
    # Report fixtures use M3's real deterministic analytics, not a fake summary.
    client.app.state.analytics.analyze(mode, "capture", RuleConfig())
    return database


def wait_report(client, identifier):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        result = client.get(f"/api/reports/{identifier}").json()
        if result["status"] not in {
            "queued",
            "waiting_for_analysis",
            "waiting_for_investigation",
            "generating",
        }:
            return result
        time.sleep(0.03)
    pytest.fail(f"Report did not finish: {result}")


def generate(client, mode, regenerate=False, use_ai=True):
    response = client.post(
        "/api/reports",
        json={
            "mode": mode,
            "session_id": "capture",
            "regenerate": regenerate,
            "use_ai": use_ai,
        },
    )
    assert response.status_code == 200, response.text
    result = wait_report(client, response.json()["id"])
    assert result["status"] == "completed", result
    return result


@pytest.mark.parametrize("mode", ["process", "system"])
def test_report_pdf_csv_graphs_snapshot_regeneration_and_restart(settings, mode):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, mode)
        report = generate(client, mode)
        preview = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert preview["summary"]["sample_count"] == 3
        assert preview["summary"]["metrics"]["cpu_percent"]["mean"] == 90
        assert preview["investigation"]["status"] == "unavailable"
        assert not preview["analysis"]["ml_status"].get("ready")
        assert any("system aggregates" in text for text in preview["limitations"]) == (
            mode == "system"
        )
        pdf = client.get(f"/api/reports/{report['id']}/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
        assert b"%%EOF" in pdf.content[-100:]
        document = PdfReader(io.BytesIO(pdf.content))
        text = "\n".join(page.extract_text() for page in document.pages)
        assert "Essential statistics" in text and "CPU usage" in text
        assert "cpu_percent" not in text
        assert ("4.00 KiB" if mode == "process" else "3.91 KiB") in text
        assert pdf.headers["content-type"] == "application/pdf"
        assert "attachment" in pdf.headers["content-disposition"]
        assert pdf.headers["x-content-type-options"] == "nosniff"
        export = client.get(f"/api/reports/{report['id']}/csv")
        rows = list(csv.DictReader(io.StringIO(export.content.decode("utf-8-sig"))))
        assert len(rows) == 3 and float(rows[0]["cpu_percent"]) == 90
        assert ("rss_bytes" in rows[0]) == (mode == "process")
        assert ("network_bytes_sent" in rows[0]) == (mode == "system")
        figure = next(item for item in report["artifacts"] if item["kind"] == "figure")
        image = client.get(f"/api/reports/{report['id']}/figures/{figure['name']}")
        assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
        duplicate = client.post("/api/reports", json={"mode": mode, "session_id": "capture"}).json()
        assert duplicate["id"] == report["id"]
        second = generate(client, mode, regenerate=True, use_ai=False)
        assert second["id"] != report["id"] and second["version"] == 2
        assert client.get(f"/api/reports?mode={mode}&session_id=capture").json()["total"] == 2
        assert client.get(f"/api/reports/{report['id']}/pdf").content == pdf.content
        with database.session() as db:
            artifact = db.scalar(
                select(ReportArtifact).where(
                    ReportArtifact.report_id == report["id"], ReportArtifact.kind == "pdf"
                )
            )
            assert artifact.sha256 == hashlib.sha256(pdf.content).hexdigest()
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        assert client.get(f"/api/reports/{report['id']}").json()["status"] == "completed"
        assert client.get(f"/api/reports/{report['id']}/pdf").content == pdf.content


@pytest.mark.parametrize("mode", ["process", "system"])
def test_stop_automatically_queues_report_without_blocking_capture(settings, target, mode):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        prefix = "/api/sessions" if mode == "process" else "/api/system/sessions"
        parameters = target[0] if mode == "process" else {"sample_interval_seconds": 0.2}
        session = client.post(prefix, json=parameters).json()
        time.sleep(0.5)
        response = client.post(f"{prefix}/{session['id']}/stop")
        assert response.status_code == 200 and response.json()["state"] == "stopped"
        reports = client.get(f"/api/reports?mode={mode}&session_id={session['id']}").json()
        assert reports["total"] == 1
        report = wait_report(client, reports["items"][0]["id"])
        assert report["status"] == "completed"
        assert client.get("/api/health").json()["status"] == "ok"
        client.post(f"{prefix}/{session['id']}/stop")
        assert (
            client.get(f"/api/reports?mode={mode}&session_id={session['id']}").json()["total"] == 1
        )


@pytest.mark.parametrize("mode", ["process", "system"])
def test_reuses_ai_evidence_and_pending_approval_without_executing_action(settings, mode):
    from test_agents import ProposalProvider, wait

    config = AgentConfig(api_key=SecretStr("unit-test-secret"))
    with TestClient(create_app(settings, config, ProposalProvider, CONFIG)) as client:
        database = seed(client, mode)
        investigation = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        pending = wait(client, investigation["id"])
        assert pending["status"] == "awaiting_approval"
        report = generate(client, mode, use_ai=False)
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert data["investigation"]["id"] == pending["id"]
        assert data["investigation"]["conclusion"]["observations"]
        assert data["investigation"]["tools"]
        assert data["investigation"]["approval"]["status"] == "pending"
        with database.session() as db:
            assert db.get(AgentApproval, pending["approval"]["id"]).decision is None
        assert (
            client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"] == 1
        )


@pytest.mark.parametrize("mode", ["process", "system"])
def test_reports_reuse_explicit_m4_workflow_with_mocked_reasoning(settings, mode):
    from test_agents import FinalOnly, wait

    config = AgentConfig(api_key=SecretStr("unit-test-secret"))
    with TestClient(create_app(settings, config, FinalOnly, CONFIG)) as client:
        seed(client, mode)
        first = generate(client, mode)
        assert first["investigation_id"] is None
        assert (
            client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"] == 0
        )
        started = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        assert wait(client, started["id"])["status"] == "completed"
        report = generate(client, mode, regenerate=True)
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert data["investigation"]["status"] == "completed"
        assert data["investigation"]["conclusion"]["observations"]
        assert len(data["investigation"]["tools"]) == 3
        generate(client, mode, regenerate=True)
        assert (
            client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"] == 1
        )


@pytest.mark.parametrize("mode", ["process", "system"])
def test_incomplete_or_failed_ai_and_analysis_still_generate_measured_report(settings, mode):
    class Slow:
        def __init__(self, config, registry):
            pass

        async def select(self, state):
            await asyncio.sleep(10)

    config = AgentConfig(api_key=SecretStr("unit-test-secret"))
    report_config = CONFIG.model_copy(update={"investigation_wait_seconds": 0})
    with TestClient(create_app(settings, config, Slow, report_config)) as client:
        database = seed(client, mode)
        with database.session.begin() as db:
            analysis = db.get(SessionAnalysis, f"{mode}:capture")
            analysis.status = "error"
            analysis.summary = {}
            analysis.error = "deterministic test failure"
        client.post("/api/investigations", json={"mode": mode, "session_id": "capture"})
        report = generate(client, mode)
        snapshot = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert snapshot["summary"]["sample_count"] == 3
        assert snapshot["investigation"]["status"] in {
            "queued",
            "collecting_evidence",
            "selecting_tools",
        }
        assert any("incomplete" in text.lower() for text in snapshot["limitations"])
        assert snapshot["summary"]["metrics"]["cpu_percent"]["mean"] == 90


def test_duplicate_active_jobs_recovery_and_api_security(settings, monkeypatch):
    from app.reporting import service as module

    async def pause(self, *args):
        await asyncio.sleep(10)

    monkeypatch.setattr(module.ReportService, "_analysis", pause)
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, "process")
        body = {"mode": "process", "session_id": "capture"}
        one = client.post("/api/reports", json=body).json()
        two = client.post("/api/reports", json={**body, "regenerate": True}).json()
        assert one["id"] == two["id"]
        assert client.get(f"/api/reports/{one['id']}/preview").status_code == 409
        assert client.get(f"/api/reports/{one['id']}/pdf").status_code == 409
        assert client.post("/api/reports", json={**body, "path": "../private"}).status_code == 422
        assert client.post("/api/reports", json={**body, "mode": "system"}).status_code == 404
        assert (
            client.post(
                "/api/reports", headers={"Origin": "https://evil.invalid"}, json=body
            ).status_code
            == 403
        )
        assert client.get("/api/reports/missing/pdf").status_code == 404
        assert client.get(f"/api/reports/{one['id']}/figures/private").status_code == 409
        assert client.get("/api/reports?mode=unknown").status_code == 422
        with database.session.begin() as db:
            # Startup also detects genuinely abandoned active rows.
            db.add(
                Report(
                    id="abandoned",
                    mode="process",
                    process_session_id="capture",
                    scope_key="process:capture",
                    active_key="abandoned-key",
                    version=2,
                    status="generating",
                    use_ai=False,
                    automatic=False,
                    created_at="2026-01-01Z",
                    snapshot={},
                )
            )
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        assert client.get("/api/reports/abandoned").json()["status"] == "interrupted"


def test_export_formula_redaction_artifact_integrity_and_anomaly_evidence(settings):
    config = AgentConfig(api_key=SecretStr("unit-test-secret"))
    with TestClient(create_app(settings, config, report_config=CONFIG)) as client:
        database = seed(client, "process")
        with database.session.begin() as db:
            row = db.scalars(select(MetricSample)).first()
            row.process_status = "=SUM(1,1)"
            # One actual persisted rule/ML finding is included with its measured evidence.
            db.add(
                Anomaly(
                    id="ml-report-event",
                    analysis_key="process:capture",
                    timestamp="2026-01-01T00:00:01Z",
                    ended_at="2026-01-01T00:00:02Z",
                    kind="multivariate_outlier",
                    metrics=["cpu_percent"],
                    method="ML-Based",
                    severity="Medium",
                    explanation="Stored Isolation Forest finding.",
                    evidence={"features": {"cpu_percent": 90}, "password": "unit-test-secret"},
                    ml_score=-0.3,
                )
            )
        report = generate(client, "process", use_ai=False)
        data = client.get(f"/api/reports/{report['id']}/preview").json()
        assert any(item["method"] == "ML-Based" for item in data["snapshot"]["anomalies"]["items"])
        assert "unit-test-secret" not in json.dumps(data)
        raw = client.get(f"/api/reports/{report['id']}/csv").content.decode("utf-8-sig")
        assert "'=SUM(1,1)" in raw
        with database.session.begin() as db:
            row = db.scalar(
                select(ReportArtifact).where(
                    ReportArtifact.report_id == report["id"], ReportArtifact.kind == "pdf"
                )
            )
            row.content = b"tampered"
        assert client.get(f"/api/reports/{report['id']}/pdf").status_code == 409


def test_empty_capture_and_csv_limit_are_explicit(settings, monkeypatch):
    from app.reporting import data as module

    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, "system")
        with database.session.begin() as db:
            db.query(SystemMetricSample).delete()
            analysis = db.get(SessionAnalysis, "system:capture")
            analysis.status, analysis.summary = "error", {}
        report = generate(client, "system")
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert data["summary"]["sample_count"] == 0
        assert not any(item["kind"] == "figure" for item in report["artifacts"])
        assert any("No samples" in text for text in data["limitations"])
        assert client.get(f"/api/reports/{report['id']}/csv").content.startswith(b"id,")
    monkeypatch.setattr(module, "MAX_CSV_BYTES", 5)
    with pytest.raises(ValueError):
        csv_bytes([{"timestamp": "a long timestamp"}])


@pytest.mark.parametrize("mode", ["process", "system"])
def test_provider_failure_does_not_prevent_report(settings, mode):
    class Failure:
        def __init__(self, config, registry):
            pass

        async def select(self, state):
            raise RuntimeError("provider quota unavailable")

    config = AgentConfig(api_key=SecretStr("unit-test-secret"))
    with TestClient(create_app(settings, config, Failure, CONFIG)) as client:
        seed(client, mode)
        from test_agents import wait

        started = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        assert wait(client, started["id"])["status"] == "failed"
        report = generate(client, mode)
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert data["investigation"]["status"] == "failed"
        assert data["summary"]["metrics"]["cpu_percent"]["mean"] == 90
        assert client.get(f"/api/reports/{report['id']}/pdf").status_code == 200


def test_investigation_retrieval_failure_and_csv_size_preserve_pdf(settings, monkeypatch, caplog):
    from app.reporting import data as module
    from app.reporting.service import ReportService

    async def unavailable(*args):
        raise RuntimeError("sensitive-evidence-and-key")

    monkeypatch.setattr(ReportService, "_investigation", unavailable)
    monkeypatch.setattr(module, "MAX_CSV_BYTES", 5)
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, "process")
        report = generate(client, "process")
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        assert data["investigation"]["status"] == "unavailable"
        assert any("CSV" in text for text in data["limitations"])
        assert "sensitive-evidence-and-key" not in caplog.text + json.dumps(data)
        assert "RuntimeError" in caplog.text
        assert client.get(f"/api/reports/{report['id']}/pdf").status_code == 200
        assert client.get(f"/api/reports/{report['id']}/csv").status_code == 404
        assert client.get(f"/api/reports/{report['id']}/figures/missing.png").status_code == 404


def test_failed_renderer_is_sanitized_and_regenerable(settings, monkeypatch, caplog):
    from app.reporting import service as module

    real_render = module.render

    def broken(*args):
        raise RuntimeError("private-evidence-password")

    monkeypatch.setattr(module, "render", broken)
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, "process")
        row = client.post("/api/reports", json={"mode": "process", "session_id": "capture"}).json()
        failed = wait_report(client, row["id"])
        assert failed["status"] == "error" and not failed["artifacts"]
        assert "private-evidence-password" not in json.dumps(failed) + caplog.text
        monkeypatch.setattr(module, "render", real_render)
        regenerated = generate(client, "process", regenerate=True)
        assert regenerated["version"] == 2


@pytest.mark.parametrize("mode", ["process", "system"])
def test_renderer_directly_builds_real_pdf_from_stored_data(settings, mode):
    from app.reporting.data import snapshot
    from app.reporting.render import render

    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, mode)
        data, records = snapshot(
            database, mode, "capture", {"status": "unavailable"}, client.app.state.reports.redactor
        )
        artifacts = render(data, records)
        document = next(value for kind, _, _, value in artifacts if kind == "pdf")
        assert len(PdfReader(io.BytesIO(document)).pages) >= 2


def test_report_configuration_is_safe_and_explicit(monkeypatch):
    monkeypatch.setenv("REPORTS_AUTOMATIC", "false")
    monkeypatch.setenv("REPORTS_USE_AI", "false")
    config = ReportConfig.from_env()
    assert not config.automatic and not config.use_ai and config.configuration_error is None
    monkeypatch.setenv("REPORTS_AI_WAIT_SECONDS", "not-a-number")
    config = ReportConfig.from_env()
    assert not config.automatic and not config.use_ai
    assert config.configuration_error


@pytest.mark.parametrize("mode", ["process", "system"])
def test_reports_include_actual_scanner_evidence_and_redacted_logs(settings, agent_config, mode):
    from test_agents import KEY, ScriptedProvider, wait

    with TestClient(create_app(settings, agent_config, ScriptedProvider, CONFIG)) as client:
        seed(client, mode)
        investigation = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        assert wait(client, investigation["id"])["status"] == "completed"
        report = generate(client, mode, use_ai=False)
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
        scan = next(
            tool for tool in data["investigation"]["tools"] if tool["name"] == "run_security_scan"
        )
        assert scan["result"]["finding_count"] > 0
        pdf = client.get(f"/api/reports/{report['id']}/pdf").content
        text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
        assert "bandit" in text.lower()
        assert "observed-event" in json.dumps(data["investigation"]["tools"])
        assert "Diagnostic coverage" in text
        serialized = text + json.dumps(data)
        assert "private-password" not in serialized and KEY not in serialized


@pytest.mark.parametrize("mode", ["process", "system"])
def test_waiting_report_allows_another_live_capture(settings, target, monkeypatch, mode):
    from app.reporting.service import ReportService

    gate = asyncio.Event()

    async def wait_for_gate(self, *args):
        await asyncio.wait_for(gate.wait(), timeout=10)

    monkeypatch.setattr(ReportService, "_analysis", wait_for_gate)
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        prefix = "/api/sessions" if mode == "process" else "/api/system/sessions"
        parameters = target[0] if mode == "process" else {"sample_interval_seconds": 0.2}
        first = client.post(prefix, json=parameters).json()
        time.sleep(0.3)
        client.post(f"{prefix}/{first['id']}/stop")
        page = client.get(f"/api/reports?mode={mode}&session_id={first['id']}").json()
        pending = page["items"][0]
        assert pending["status"] in {"queued", "waiting_for_analysis"}
        second = client.post(prefix, json=parameters).json()
        assert second["state"] == "running" and second["id"] != first["id"]
        assert client.get("/api/health").status_code == 200
        client.post(f"{prefix}/{second['id']}/stop")
        client.portal.call(gate.set)
        assert wait_report(client, pending["id"])["status"] == "completed"
