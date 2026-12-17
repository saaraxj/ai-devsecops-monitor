"""Release identity and preservation of a pre-audit user profile/schema."""

import hashlib
import json
import os
import runpy
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select

from app import __version__
from app.agents.config import AgentConfig
from app.core.config import Settings
from app.db.models import Base, utc_now
from app.desktop.launcher import main as desktop_main
from app.desktop.paths import UserPaths
from app.main import create_app
from app.reporting.config import ReportConfig

ROOT = Path(__file__).resolve().parents[2]


def test_release_identity_agrees_across_backend_frontend_lock_and_openapi(settings):
    package = json.loads((ROOT / "frontend/package.json").read_text())
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
    assert __version__ == package["version"] == lock["version"] == "1.1.0"
    assert lock["packages"][""]["version"] == __version__
    with TestClient(create_app(settings, agent_config=AgentConfig())) as client:
        assert client.get("/openapi.json").json()["info"]["version"] == __version__


def test_version_cli_does_not_initialize_or_modify_user_data(tmp_path, capsys):
    destination = tmp_path / "not-created"
    with pytest.raises(SystemExit) as result:
        desktop_main(["--version", "--data-dir", str(destination)])
    assert result.value.code == 0
    assert capsys.readouterr().out.strip() == f"AppMonitor AI {__version__}"
    assert not destination.exists()


def test_build_manifest_keeps_release_version_and_hash(tmp_path, monkeypatch):
    artifact = tmp_path / "AppMonitor.exe"
    artifact.write_bytes(b"controlled build-manifest fixture, not an executable")
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(sys, "argv", ["manifest.py", str(artifact)])
    monkeypatch.setattr(
        "subprocess.check_output",
        lambda argv, **kw: (
            "v22.12.0"
            if argv[0] == "node"
            else ""
            if "status" in argv
            else "controlled-source-revision"
        ),
    )
    runpy.run_path(str(ROOT / "packaging/manifest.py"), run_name="__main__")
    metadata = json.loads(artifact.with_suffix(".build.json").read_text())
    assert metadata["app_version"] == __version__
    assert metadata["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert metadata["source_dirty"] is False


def test_pre_audit_database_settings_reports_and_credentials_survive_upgrade(tmp_path, monkeypatch):
    paths = UserPaths(tmp_path / "existing-user-data")
    for name in ("MPLCONFIGDIR", "JOBLIB_TEMP_FOLDER"):
        monkeypatch.setenv(name, os.getenv(name, ""))
    paths.initialize()
    preserved = {
        "settings.json": b'{"model":"legacy-model","scan_roots":{}}',
        "preferences.json": b'{"appmonitor.theme":"light","appmonitor.displayName":"Legacy"}',
        "gemini-key.dpapi": b"opaque credential fixture; actual DPAPI needs Windows",
    }
    for filename, content in preserved.items():
        (paths.root / filename).write_bytes(content)
    engine = create_engine(paths.database_url)
    old_tables = [table for table in Base.metadata.sorted_tables if table.name != "security_audits"]
    Base.metadata.create_all(engine, tables=old_tables)
    stamp = utc_now()
    payload = b"%PDF-1.4\ncontrolled immutable legacy artifact\n%%EOF\n"
    tables = Base.metadata.tables
    with engine.begin() as db:
        db.execute(
            tables["sessions"]
            .insert()
            .values(
                id="legacy-process",
                pid=123,
                process_name="Legacy process",
                process_create_time=1,
                sample_interval_seconds=1,
                started_at=stamp,
                stopped_at=stamp,
                state="stopped",
            )
        )
        db.execute(
            tables["metric_samples"]
            .insert()
            .values(
                session_id="legacy-process",
                timestamp=stamp,
                cpu_percent=2.5,
                rss_bytes=1024,
                threads=2,
                process_status="sleeping",
            )
        )
        db.execute(
            tables["system_sessions"]
            .insert()
            .values(
                id="legacy-system",
                sample_interval_seconds=1,
                started_at=stamp,
                stopped_at=stamp,
                state="stopped",
                baseline_counters={},
                counter_totals={},
                counter_coverage=[],
            )
        )
        db.execute(
            tables["reports"]
            .insert()
            .values(
                id="legacy-report",
                scope_key="process:legacy-process",
                active_key=None,
                mode="process",
                process_session_id="legacy-process",
                version=1,
                status="completed",
                created_at=stamp,
                completed_at=stamp,
                use_ai=False,
                automatic=False,
                snapshot={"presentation": {"schema_version": 3, "title": "Stored legacy layout"}},
            )
        )
        db.execute(
            tables["report_artifacts"]
            .insert()
            .values(
                id="legacy-pdf",
                report_id="legacy-report",
                kind="pdf",
                name="report",
                media_type="application/pdf",
                content=payload,
                sha256=hashlib.sha256(payload).hexdigest(),
            )
        )
        before = {table.name: db.execute(select(table)).all() for table in old_tables}
    assert "security_audits" not in inspect(engine).get_table_names()
    settings = Settings(paths.database_url, ("http://testserver",))
    for _ in range(2):
        paths.initialize()
        with TestClient(
            create_app(
                settings, agent_config=AgentConfig(), report_config=ReportConfig(automatic=False)
            )
        ) as client:
            assert client.get("/api/sessions/legacy-process").json()["state"] == "stopped"
            assert client.get("/api/system/sessions/legacy-system").json()["state"] == "stopped"
            assert client.get("/api/reports/legacy-report/pdf").content == payload
            assert client.get("/api/security/audits").json()["total"] == 0
        for filename, content in preserved.items():
            assert (paths.root / filename).read_bytes() == content
        with engine.connect() as db:
            assert {table.name: db.execute(select(table)).all() for table in old_tables} == before
    assert "security_audits" in inspect(engine).get_table_names()
    engine.dispose()
