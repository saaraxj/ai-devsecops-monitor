"""Final integration: real collectors, analytics, tools, SQLite and artifacts.

Only provider reasoning is controlled in tests. Production Gemini is unchanged.
"""

import csv
import hashlib
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import event
from test_agents import ProposalProvider
from test_agents import wait as wait_investigation
from test_reports import seed, wait_report

from app.agents.config import AgentConfig
from app.db.models import (
    AgentApproval,
    AgentToolCall,
    Investigation,
    ModelTraining,
    MonitoringSession,
    Report,
    SessionAnalysis,
    SystemSession,
)
from app.main import create_app
from app.reporting.config import ReportConfig

CONFIG = ReportConfig(automatic=True, investigation_wait_seconds=3)


def samples(client, prefix, identifier, minimum=2):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        rows = client.get(f"{prefix}/{identifier}/metrics").json()["items"]
        if len(rows) >= minimum:
            return rows
        time.sleep(0.03)
    pytest.fail("Real samples did not arrive")


def analysis(client, prefix, identifier):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = client.get(f"{prefix}/{identifier}/analytics").json()
        if result["status"] in {"complete", "error"}:
            assert result["status"] == "complete", result
            return result
        time.sleep(0.03)
    pytest.fail("Analysis did not finish")


@pytest.mark.parametrize("mode", ["process", "system"])
def test_complete_capture_ai_approval_report_regeneration_and_restart(settings, target, mode):
    config = AgentConfig(api_key=SecretStr("integration-only-secret"))
    with TestClient(create_app(settings, config, ProposalProvider, CONFIG)) as client:
        prefix = "/api/sessions" if mode == "process" else "/api/system/sessions"
        body = target[0] if mode == "process" else {"sample_interval_seconds": 0.2}
        capture = client.post(prefix, json=body).json()
        original = samples(client, prefix, capture["id"])
        stop = client.post(f"{prefix}/{capture['id']}/stop")
        assert stop.status_code == 200
        measured = analysis(client, prefix, capture["id"])
        rows = client.get(f"{prefix}/{capture['id']}/metrics").json()["items"]
        assert measured["summary"]["sample_count"] == len(rows)
        assert rows[0] == original[0]
        assert client.get(f"{prefix}/{capture['id']}/anomalies").status_code == 200
        history = client.get(f"/api/reports?mode={mode}&session_id={capture['id']}").json()
        report = wait_report(client, history["items"][0]["id"])
        assert report["status"] == "completed"
        unavailable = client.get(f"/api/reports/{report['id']}/preview").json()
        assert unavailable["snapshot"]["investigation"]["status"] == "unavailable"
        assert (
            client.get(f"/api/investigations?mode={mode}&session_id={capture['id']}").json()[
                "total"
            ]
            == 0
        )
        started = client.post(
            "/api/investigations", json={"mode": mode, "session_id": capture["id"]}
        ).json()
        assert wait_investigation(client, started["id"])["status"] == "awaiting_approval"
        pending_report = client.post(
            "/api/reports", json={"mode": mode, "session_id": capture["id"], "regenerate": True}
        ).json()
        report = wait_report(client, pending_report["id"])
        preview = client.get(f"/api/reports/{report['id']}/preview").json()
        ai = preview["snapshot"]["investigation"]
        assert ai["status"] == "awaiting_approval" and ai["tools"]
        before = client.get(f"/api/reports/{report['id']}/pdf").content
        assert before.startswith(b"%PDF-")
        calls = client.get(f"/api/investigations/{ai['id']}/tools").json()["items"]
        assert [call["name"] for call in calls] == ["get_session_metrics", "get_session_anomalies"]
        reference = next(
            p for p in preview["presentation"]["sections"][1]["paragraphs"] if "[D1]" in p
        )
        reference = reference.rsplit("[", 1)[1].rstrip("]")
        assert reference == "D1"  # tool:<UUID> and raw UUID identify the same saved record.
        ref = next(
            item for item in preview["presentation"]["references"] if item["ref"] == reference
        )
        assert ref["id"] == calls[0]["id"]
        assert not any(call["name"] == "approved_capture_followup" for call in calls)
        approval = ai["approval"]["id"]
        assert (
            client.post(
                f"/api/approvals/{approval}/decision", json={"decision": "approve"}
            ).status_code
            == 200
        )
        approved = wait_investigation(client, ai["id"])
        assert approved["status"] == "completed" and approved["approval"]["decision"] == "approve"
        assert len(approved["verification"]["samples"]) == 1
        regenerated = client.post(
            "/api/reports",
            json={
                "mode": mode,
                "session_id": capture["id"],
                "regenerate": True,
                "use_ai": False,
            },
        ).json()
        fresh = wait_report(client, regenerated["id"])
        assert fresh["status"] == "completed" and fresh["version"] == 3
        assert client.get(f"/api/reports/{report['id']}/pdf").content == before
        later = client.get(f"/api/reports/{fresh['id']}/preview").json()
        assert later["snapshot"]["investigation"]["status"] == "completed"
        assert later["snapshot"]["summary"] == preview["snapshot"]["summary"]
        exported = client.get(f"/api/reports/{fresh['id']}/csv").content.decode("utf-8-sig")
        assert len(list(csv.DictReader(io.StringIO(exported)))) == len(rows)
        assert "integration-only-secret" not in json.dumps(later) + exported
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        assert client.get(f"{prefix}/{capture['id']}").json()["state"] == "stopped"
        assert (
            client.get(f"/api/reports?mode={mode}&session_id={capture['id']}").json()["total"] == 3
        )
        assert (
            hashlib.sha256(client.get(f"/api/reports/{report['id']}/pdf").content).digest()
            == hashlib.sha256(before).digest()
        )
        assert (
            client.get(f"/api/investigations/{ai['id']}").json()["approval"]["decision"]
            == "approve"
        )


def test_concurrent_start_and_stop_leave_one_session_and_one_report(settings, target):
    with TestClient(create_app(settings, report_config=ReportConfig(use_ai=False))) as client:
        with ThreadPoolExecutor(max_workers=4) as pool:
            started = list(
                pool.map(lambda _: client.post("/api/sessions", json=target[0]).json(), range(4))
            )
        assert len({item["id"] for item in started}) == 1
        sid = started[0]["id"]
        samples(client, "/api/sessions", sid)
        system = client.post("/api/system/sessions", json={"sample_interval_seconds": 0.2}).json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            stopped = list(
                pool.map(lambda _: client.post(f"/api/sessions/{sid}/stop").json(), range(4))
            )
        assert all(item["state"] == "stopped" for item in stopped)
        assert client.get(f"/api/reports?mode=process&session_id={sid}").json()["total"] == 1
        assert client.get(f"/api/system/sessions/{system['id']}").json()["state"] == "running"
        client.post(f"/api/system/sessions/{system['id']}/stop")


def test_terminal_process_sample_and_websocket_reconnect_are_persisted(settings, target):
    with TestClient(create_app(settings, report_config=ReportConfig(use_ai=False))) as client:
        session = client.post(
            "/api/sessions", json={**target[0], "sample_interval_seconds": 5}
        ).json()
        ended = client.post(f"/api/sessions/{session['id']}/stop").json()
        rows = client.get(f"/api/sessions/{session['id']}/metrics").json()["items"]
        assert ended["state"] == "stopped" and len(rows) == 1
        assert rows[0]["rss_bytes"] > 0
        with client.websocket_connect(f"/ws/sessions/{session['id']}") as socket:
            assert socket.receive_json()["data"]["id"] == rows[0]["id"]
            assert socket.receive_json()["data"]["state"] == "stopped"
        assert client.post(f"/api/sessions/{session['id']}/stop").json() == ended


@pytest.mark.parametrize("mode", ["process", "system"])
def test_oversized_analysis_and_report_validate_counts_without_loading_samples(
    settings, mode, monkeypatch
):
    from app.analytics import data as module

    with TestClient(create_app(settings, report_config=ReportConfig(use_ai=False))) as client:
        seed(client, mode)
        monkeypatch.setattr(module, "MAX_SAMPLES", 2)
        prefix = "/api/sessions" if mode == "process" else "/api/system/sessions"
        assert client.post(f"{prefix}/capture/analyze", json={}).status_code == 422
        response = client.post("/api/reports", json={"mode": mode, "session_id": "capture"})
        assert response.status_code == 422 and "at most 2" in response.text


def test_report_status_and_download_do_not_decode_saved_snapshot(settings):
    from test_reports import generate

    with TestClient(create_app(settings, report_config=ReportConfig(use_ai=False))) as client:
        database = seed(client, "process")
        report = generate(client, "process")
        statements = []

        def query(_conn, _cursor, statement, _params, _context, _many):
            statements.append(statement.lower())

        event.listen(database.engine, "before_cursor_execute", query)
        try:
            client.get(f"/api/reports/{report['id']}")
            client.get("/api/reports?mode=process&session_id=capture")
            client.get(f"/api/reports/{report['id']}/pdf")
        finally:
            event.remove(database.engine, "before_cursor_execute", query)
        assert statements
        assert not any("reports.snapshot" in statement for statement in statements)


def test_report_producers_stop_before_analytics_are_drained(settings, monkeypatch):
    from app.analytics.service import AnalyticsService
    from app.reporting.service import ReportService

    order = []
    real_analytics, real_reports = AnalyticsService.shutdown, ReportService.shutdown

    async def analytics(self):
        order.append("analytics")
        await real_analytics(self)

    async def reports(self):
        order.append("reports")
        await real_reports(self)

    monkeypatch.setattr(AnalyticsService, "shutdown", analytics)
    monkeypatch.setattr(ReportService, "shutdown", reports)
    with TestClient(create_app(settings)):
        pass
    assert order == ["reports", "analytics"]


@pytest.mark.parametrize("mode", ["process", "system"])
def test_restart_marks_all_inflight_stages_and_preserves_pending_approval(settings, mode):
    from app.db.database import Database
    from app.db.models import utc_now

    database = Database(settings.database_url)
    database.initialize()
    # Reuse a closed fixture, then represent an unclean exit with in-flight jobs.
    from test_agents import seed as seed_capture

    seed_capture(database, mode)
    sid = "capture"
    with database.session.begin() as db:
        session = db.get(MonitoringSession if mode == "process" else SystemSession, sid)
        session.state = "running"
        analysis_row = db.get(SessionAnalysis, f"{mode}:{sid}")
        analysis_row.status = "running"
        db.add(
            ModelTraining(
                id="training-interrupted", mode=mode, status="running", created_at=utc_now()
            )
        )
        for identifier, state in [("running-ai", "analyzing"), ("pending-ai", "awaiting_approval")]:
            db.add(
                Investigation(
                    id=identifier,
                    mode=mode,
                    process_session_id=sid if mode == "process" else None,
                    system_session_id=sid if mode == "system" else None,
                    status=state,
                    created_at=utc_now(),
                    model="test",
                    conclusion={},
                    verification={},
                    anomaly_snapshot={},
                )
            )
        db.flush()
        db.add(
            AgentToolCall(
                id="running-tool",
                investigation_id="running-ai",
                ordinal=1,
                name="get_session_metrics",
                arguments={},
                result={},
                status="running",
                started_at=utc_now(),
            )
        )
        db.add(
            AgentApproval(
                id="pending",
                investigation_id="pending-ai",
                status="pending",
                proposal={},
                result={},
                created_at=utc_now(),
                expires_at=(datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            )
        )
        db.add(
            Report(
                id="running-report",
                scope_key=f"{mode}:{sid}",
                active_key=f"{mode}:{sid}",
                version=1,
                mode=mode,
                status="generating",
                snapshot={},
                use_ai=False,
                automatic=True,
                process_session_id=sid if mode == "process" else None,
                system_session_id=sid if mode == "system" else None,
                created_at=utc_now(),
            )
        )
    database.engine.dispose()
    with TestClient(create_app(settings)) as client:
        prefix = "/api/sessions" if mode == "process" else "/api/system/sessions"
        assert client.get(f"{prefix}/{sid}").json()["state"] == "interrupted"
        assert client.get(f"{prefix}/{sid}/analytics").json()["status"] == "error"
        assert client.get(f"/api/analytics/models/{mode}").json()["training"]["status"] == "error"
        assert client.get("/api/investigations/running-ai").json()["status"] == "interrupted"
        assert (
            client.get("/api/investigations/running-ai/tools").json()["items"][0]["status"]
            == "error"
        )
        assert client.get("/api/reports/running-report").json()["status"] == "interrupted"
        assert (
            client.get("/api/investigations/pending-ai").json()["approval"]["status"] == "pending"
        )
        # Pending but tampered proposal still cannot execute after restart.
        assert (
            client.post("/api/approvals/pending/decision", json={"decision": "approve"}).status_code
            == 409
        )


def test_unexpected_analytics_failure_is_sanitized(settings, monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("private-token-evidence")

    with TestClient(create_app(settings)) as client:
        seed(client, "process")
        monkeypatch.setattr(client.app.state.analytics, "analyze", fail)
        client.post("/api/sessions/capture/analyze", json={})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            result = client.get("/api/sessions/capture/analytics").json()
            if result["status"] == "error":
                break
            time.sleep(0.03)
        assert result["status"] == "error"
        assert "private-token-evidence" not in json.dumps(result) + caplog.text
        assert "RuntimeError" in caplog.text
