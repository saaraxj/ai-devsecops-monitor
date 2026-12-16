"""Controlled scanner fixtures, policy, authorization and persisted audit workflows."""

import hashlib
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.agents.config import AgentConfig
from app.db.database import Database
from app.main import create_app
from app.security.ai import SecurityAdvice
from app.security.normalize import finding, npm_findings, pip_findings
from app.security.policy import SCANNERS, security_gate
from app.security.runner import AuditRunner, npm_command, pinned_inventory, snapshot_project
from app.security.service import SecurityAuditService, compare_audits
from scripts.security_gate import main as gate_cli


def scanner_records(status="completed"):
    return [{"scanner": s, "status": status, "errors": [], "findings": []} for s in SCANNERS]


def test_desktop_key_rotation_updates_security_only_when_idle(tmp_path, monkeypatch):
    import asyncio

    from app.agents.redaction import Redactor
    from app.desktop import launcher

    config = AgentConfig(api_key=SecretStr("old-test-key"))
    investigation = SimpleNamespace(
        config=config,
        tasks={},
        redactor=Redactor(["old-test-key"]),
        tools=SimpleNamespace(config=config),
    )
    security = SimpleNamespace(
        config=config, tasks={"active": object()}, redactor=Redactor(["old-test-key"])
    )
    runtime = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(investigations=investigation, security=security)),
        paths=SimpleNamespace(root=tmp_path),
        vault=SimpleNamespace(load=lambda: "new-test-key"),
        loop=None,
        credential_notice="old",
    )
    monkeypatch.setattr(
        launcher.asyncio,
        "run_coroutine_threadsafe",
        lambda coroutine, _: SimpleNamespace(result=lambda timeout: asyncio.run(coroutine)),
    )
    monkeypatch.setattr(launcher, "log_redactor", Redactor([]))
    assert launcher.DesktopRuntime.apply_credentials(runtime) is False
    assert security.config.api_key.get_secret_value() == "old-test-key"
    security.tasks.clear()
    assert launcher.DesktopRuntime.apply_credentials(runtime) is True
    assert security.config is investigation.config
    assert security.config.api_key.get_secret_value() == "new-test-key"
    assert all(key in security.redactor.secrets for key in ["old-test-key", "new-test-key"])


@pytest.mark.parametrize(
    "threshold,severity,status",
    [
        ("high", "critical", "failed"),
        ("high", "high", "failed"),
        ("high", "medium", "passed"),
        ("critical", "high", "passed"),
        ("medium", "medium", "failed"),
        ("low", "info", "passed"),
        ("high", "unknown", "incomplete"),
    ],
)
def test_shared_policy_thresholds(threshold, severity, status):
    assert security_gate([{"severity": severity}], scanner_records(), threshold)["status"] == status


def test_gate_clean_missing_partial_and_fail_precedence():
    assert security_gate([], scanner_records())["status"] == "passed"
    for status in ["error", "unavailable", "pending", "running", "incomplete"]:
        results = scanner_records()
        results[0]["status"] = status
        assert security_gate([], results)["status"] == "incomplete"
        assert security_gate([{"severity": "high"}], results)["status"] == "failed"
    assert security_gate([], scanner_records("not_applicable"))["status"] == "incomplete"
    with pytest.raises(ValueError):
        security_gate([], [], "arbitrary")


def test_published_cvss_missing_zero_and_invalid_scores():
    base = finding("pip-audit", "CVE-2025-1000", "Actual advisory")
    assert base["cvss_score"] is None and base["severity"] == "unknown"
    zero = finding("npm-audit", "GHSA-test", "Published", cvss={"score": 0})
    assert zero["cvss_score"] == 0 and zero["severity"] == "info"
    high = finding(
        "npm-audit", "GHSA-high", "Published", cvss={"score": 9.8, "vectorString": "CVSS:3.1/..."}
    )
    assert high["severity"] == "critical" and high["cvss_score"] == 9.8
    for value in [float("nan"), float("inf"), -1, 11, True, "9.8"]:
        assert finding("pip-audit", "id", "d", cvss={"score": value})["cvss_score"] is None
    assert finding("npm-audit", "id", "d", url="javascript:alert(1)")["url"] is None


def test_pip_normalization_keeps_real_ids_versions_and_missing_severity():
    data = {
        "dependencies": [
            {
                "name": "example",
                "version": "1.0",
                "vulns": [
                    {
                        "id": "PYSEC-2025-1",
                        "aliases": ["CVE-2025-1"],
                        "description": "fixture advisory",
                        "fix_versions": ["2.0"],
                    }
                ],
            }
        ]
    }
    results, skipped = pip_findings(data, {"example": "1.0"}, "requirements.txt")
    assert not skipped
    assert results[0]["patched_versions"] == ["2.0"]
    assert results[0]["installed_version"] == "1.0"
    assert results[0]["aliases"] == ["CVE-2025-1"]
    assert results[0]["severity"] == "unknown"
    with pytest.raises(ValueError):
        pip_findings({"dependencies": []}, {"example": "1.0"}, "requirements.txt")


def npm_payload():
    return {
        "auditReportVersion": 2,
        "metadata": {"vulnerabilities": {"total": 1}},
        "vulnerabilities": {
            "example": {
                "nodes": ["node_modules/example"],
                "severity": "high",
                "range": "<2",
                "fixAvailable": {"name": "example", "version": "2.0.0"},
                "via": [
                    {
                        "source": 123,
                        "url": "https://github.com/advisories/GHSA-test-real",
                        "title": "Controlled published advisory",
                        "severity": "high",
                        "cvss": {"score": 8.1},
                    }
                ],
            }
        },
    }


def test_npm_versions_fix_targets_and_transitive_advisories():
    lock = {"packages": {"node_modules/example": {"version": "1.0.0"}}}
    data = npm_payload()
    row = npm_findings(data, lock, "package-lock.json")[0]
    assert row["cvss_score"] == 8.1 and row["severity"] == "high"
    assert row["patched_versions"] == ["2.0.0"] and row["installed_version"] == "1.0.0"
    data["vulnerabilities"]["example"]["fixAvailable"] = {"name": "other", "version": "4.0.0"}
    assert npm_findings(data, lock, "package-lock.json")[0]["patched_versions"] == []
    with pytest.raises(ValueError):
        npm_findings(data, {"packages": {}}, "package-lock.json")
    with pytest.raises(ValueError):
        npm_findings({"error": "network"}, lock, "package-lock.json")


def test_scanner_inventory_mismatch_and_malformed_metadata_cannot_pass():
    with pytest.raises(ValueError):
        pip_findings(
            {"dependencies": [{"name": "example", "version": "9.0", "vulns": []}]},
            {"example": "1.0"},
            "requirements.txt",
        )
    with pytest.raises(ValueError):
        pip_findings(
            {
                "dependencies": [
                    {
                        "name": "example",
                        "version": "1.0",
                        "vulns": [{"id": "CVE-real", "fix_versions": "2.0"}],
                    }
                ]
            },
            {"example": "1.0"},
            "requirements.txt",
        )
    for summary in [{}, {"vulnerabilities": []}, {"vulnerabilities": {"total": 1}}]:
        with pytest.raises(ValueError):
            npm_findings(
                {"auditReportVersion": 2, "vulnerabilities": {}, "metadata": summary},
                {"packages": {}},
                "package-lock.json",
            )
    with pytest.raises(ValueError):
        pinned_inventory(b"example_pkg==1.0\nExample-Pkg==2.0")


def test_nested_unresolved_python_project_is_not_hidden_by_another_inventory(tmp_path):
    project, target = tmp_path / "project", tmp_path / "snapshot"
    project.mkdir()
    target.mkdir()
    (project / "requirements.txt").write_text("example==1.0")
    (project / "nested").mkdir()
    (project / "nested/pyproject.toml").write_text('[project]\nname = "nested"')
    runner = AuditRunner(target, snapshot_project(project, target), AgentConfig())
    runner.availability["pip-audit"] = True
    result = runner.run("pip-audit")
    assert result["status"] == "incomplete"
    assert "no supported pinned inventory" in result["errors"][0]


@pytest.mark.parametrize(
    "content",
    [
        "-r other.txt",
        "--index-url https://evil.example",
        "name>=1",
        "name @ https://evil.example/pkg",
        "-e .",
        "name==1; python_version > '3'",
        "name==1\nname==2",
        "",
    ],
)
def test_python_inventory_never_resolves_executes_or_installs(content):
    with pytest.raises(ValueError):
        pinned_inventory(content.encode())
    assert pinned_inventory(b"# pinned\nexample==1.2.3\n") == {"example": "1.2.3"}


def test_snapshot_bounds_links_secret_exclusion_and_no_source_writes(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("value = 1")
    (project / ".env").write_text("GEMINI_API_KEY=private")
    (project / "large.py").write_text("x" * 65537)
    private = tmp_path / "snapshot"
    private.mkdir()
    before = (project / "app.py").read_bytes()
    result = snapshot_project(project, private)
    assert result["files"] == ["app.py"] and "large.py" in result["skipped"]
    assert not (private / ".env").exists() and before == (project / "app.py").read_bytes()
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 1")
    try:
        (project / "linked.py").symlink_to(outside)
    except OSError:
        return
    assert "linked.py" in snapshot_project(project, private)["skipped"]
    alias = tmp_path / "alias"
    alias.symlink_to(project, target_is_directory=True)
    with pytest.raises(PermissionError):
        snapshot_project(alias, private)


def test_real_bandit_controlled_vulnerability_and_clean_source(tmp_path):
    project, copied = tmp_path / "project", tmp_path / "snapshot"
    project.mkdir()
    copied.mkdir()
    source = project / "unsafe.py"
    source.write_text("value = eval(input())\n")
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    runner = AuditRunner(copied, snapshot_project(project, copied), AgentConfig())
    result = runner.run("bandit")
    assert result["status"] == "completed"
    assert any(f["vulnerability_id"] == "B307" and f["line"] == 1 for f in result["findings"])
    assert all(f["cvss_score"] is None for f in result["findings"])
    assert before == hashlib.sha256(source.read_bytes()).hexdigest()
    source.write_text("value = 1\n")
    result = AuditRunner(copied, snapshot_project(project, copied), AgentConfig()).run("bandit")
    assert result["status"] == "completed" and not result["findings"]


def test_missing_scanner_invalid_output_and_command_arrays(tmp_path, monkeypatch):
    project = tmp_path / "p"
    project.mkdir()
    (project / "requirements.txt").write_text("example==1.0\n")
    copied = tmp_path / "copy"
    copied.mkdir()
    coverage = snapshot_project(project, copied)
    runner = AuditRunner(
        copied, coverage, AgentConfig(security_pip_audit_executable=str(tmp_path / "missing"))
    )
    assert runner.run("pip-audit")["status"] == "unavailable"
    runner = AuditRunner(
        copied, coverage, AgentConfig(security_pip_audit_executable=sys.executable)
    )
    calls = []

    def execute(argv, timeout, **options):
        calls.append(argv)
        return {
            "status": "completed",
            "returncode": 0,
            "output": '{"dependencies":[{"name":"example","version":"1.0","vulns":[]}]}',
        }

    monkeypatch.setattr("app.security.runner.run_scanner", execute)
    assert runner.run("pip-audit")["status"] == "completed"
    assert "--disable-pip" in calls[0] and "--no-deps" in calls[0]
    monkeypatch.setattr(
        "app.security.runner.run_scanner",
        lambda *_, **kwargs: {"status": "completed", "returncode": 2, "output": "{}"},
    )
    assert runner.run("pip-audit")["status"] == "incomplete"
    monkeypatch.setattr(
        "app.security.runner.run_scanner",
        lambda *_, **kwargs: {"status": "error", "error": "scanner_timeout"},
    )
    assert "Time budget exhausted" in runner.run("pip-audit")["errors"][0]


def finish(client, identifier):
    for _ in range(150):
        row = client.get(f"/api/security/audits/{identifier}").json()
        if row["status"] not in {"queued", "running"}:
            return row
        time.sleep(0.02)
    pytest.fail("Audit did not finish")


def test_authorization_history_rescan_and_gemini_unavailable(settings, tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("eval(input())\n")
    config = AgentConfig(scan_roots={"demo": project})

    def scan(self, scanner):
        rows = []
        if scanner == "bandit" and "eval" in (self.target / "app.py").read_text():
            rows = [
                finding("bandit", "B307", "Review eval", severity="high", file="app.py", line=1)
            ]
        return {"scanner": scanner, "status": "completed", "errors": [], "findings": rows}

    monkeypatch.setattr(AuditRunner, "run", scan)
    with TestClient(create_app(settings, agent_config=config)) as client:
        assert client.get("/api/security/status").json()["projects"] == ["demo"]
        assert (
            client.post(
                "/api/security/audits", json={"project": "unknown", "authorized": True}
            ).status_code
            == 403
        )
        for alias in ["../outside", "demo;touch pwned", "/tmp/project"]:
            assert (
                client.post(
                    "/api/security/audits", json={"project": alias, "authorized": True}
                ).status_code
                == 422
            )
        assert (
            client.post(
                "/api/security/audits", json={"project": "demo", "authorized": False}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/security/audits",
                json={"project": "demo", "authorized": True, "command": "shell"},
            ).status_code
            == 422
        )
        first = client.post(
            "/api/security/audits", json={"project": "demo", "authorized": True, "use_ai": True}
        ).json()
        first = finish(client, first["id"])
        assert first["status"] == "completed" and first["gate"]["status"] == "failed"
        assert (
            first["ai"]["status"] == "unavailable" and first["findings"][0]["manual_recommendation"]
        )
        (project / "app.py").write_text("value = 1\n")
        second = client.post(
            "/api/security/audits",
            json={"project": "demo", "authorized": True, "rescan_of": first["id"]},
        ).json()
        second = finish(client, second["id"])
        assert second["gate"]["status"] == "passed"
        assert second["comparison"]["not_observed"] == [first["findings"][0]["id"]]
        assert client.get("/api/security/audits").json()["total"] == 2
        assert (
            client.get(f"/api/security/audits/{first['id']}").json()["gate"]["status"] == "failed"
        )
    with TestClient(create_app(settings, agent_config=config)) as client:
        assert client.get("/api/security/audits").json()["total"] == 2


def test_rescan_conservatively_matches_moved_source_and_partial_coverage():
    old = finding("bandit", "B307", "d", severity="medium", file="app.py", line=1)
    moved = finding("bandit", "B307", "d", severity="medium", file="app.py", line=10)
    baseline = SimpleNamespace(id="old", findings=[old], scanners=scanner_records())
    comparison = compare_audits(baseline, {"findings": [moved], "scanners": scanner_records()})
    assert not comparison["not_observed"] and comparison["remaining"] == [moved["id"]]
    comparison = compare_audits(
        baseline, {"findings": [], "scanners": scanner_records("incomplete")}
    )
    assert not comparison["not_observed"] and comparison["unverified"] == [old["id"]]


def test_existing_gemini_workflow_selects_scanners_and_withholds_unknown_citations(
    settings, tmp_path, monkeypatch
):
    project = tmp_path / "p"
    project.mkdir()
    (project / "app.py").write_text("eval(input())")
    chosen = []
    row = finding("bandit", "B307", "eval", severity="medium", file="app.py", line=1)

    def scan(self, scanner):
        chosen.append(scanner)
        return {
            "scanner": scanner,
            "status": "completed",
            "findings": [row] if scanner == "bandit" else [],
            "errors": [],
        }

    monkeypatch.setattr(AuditRunner, "run", scan)

    class Provider:
        def __init__(self, *_):
            pass

        async def select(self, state):
            return {
                "calls": [
                    {"id": "native-1", "name": "scan_project", "args": {"scanner": "semgrep"}}
                ]
            }

        def record_tool_result(self, call, result):
            assert call["id"] == "native-1"

        async def conclude(self, state):
            return SecurityAdvice(
                summary="Review actual evidence",
                recommendations=[
                    {
                        "finding_ids": [identifier],
                        "priority": "medium",
                        "explanation": "Potential code execution",
                        "recommendation": "Use JSON parsing",
                        "verification": "Re-scan after manual correction",
                    }
                    for identifier in [row["id"], "invented-id"]
                ],
            )

    config = AgentConfig(scan_roots={"demo": project}, api_key=SecretStr("test-only"))
    with TestClient(
        create_app(settings, agent_config=config, security_provider_factory=Provider)
    ) as client:
        audit = client.post(
            "/api/security/audits", json={"project": "demo", "authorized": True, "use_ai": True}
        ).json()
        audit = finish(client, audit["id"])
    assert chosen[0] == "semgrep" and set(chosen) == set(SCANNERS)
    assert audit["ai"]["status"] == "completed" and audit["ai"]["withheld"] == 1
    assert len(audit["ai"]["recommendations"]) == 1 and audit["gate"]["status"] == "passed"


def test_ci_cli_shares_policy_and_never_needs_gemini(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("value = 1")
    for level, expected in [(None, 0), ("high", 1), ("unknown", 2)]:

        def scan(self, scanner, level=level):
            return {
                "scanner": scanner,
                "status": "completed",
                "errors": [],
                "findings": [finding(scanner, "test", "fixture", severity=level)] if level else [],
            }

        monkeypatch.setattr(AuditRunner, "run", scan)
        assert gate_cli(["--project", str(project), "--authorized"]) == expected
        assert (
            json.loads(capsys.readouterr().out)["gate"]["status"]
            == {0: "passed", 1: "failed", 2: "incomplete"}[expected]
        )


def test_windows_npm_uses_node_and_js_not_cmd_shell(tmp_path, monkeypatch):
    npm = tmp_path / "npm.cmd"
    npm.touch()
    script = tmp_path / "node_modules/npm/bin/npm-cli.js"
    script.parent.mkdir(parents=True)
    script.touch()
    node = tmp_path / "node.exe"
    node.touch()
    monkeypatch.setattr("app.security.runner.os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(
        "app.security.runner.shutil.which", lambda name: str(node if name == "node" else npm)
    )
    assert npm_command() == [str(node), str(script)]
    script.unlink()
    assert npm_command() is None


def test_recovery_marks_interrupted_audits_incomplete(settings):
    from app.db.models import SecurityAudit, utc_now

    db = Database(settings.database_url)
    db.initialize()
    with db.session.begin() as session:
        session.add(
            SecurityAudit(
                id="old",
                project="p",
                root_digest="d",
                active_key="security",
                status="running",
                threshold="high",
                started_at=utc_now(),
                completed_at=None,
                previous_id=None,
                use_ai=False,
                coverage={},
                scanners=[],
                findings=[],
                gate={},
                ai={},
                comparison={},
                error=None,
            )
        )
    service = SecurityAuditService(db, AgentConfig())
    service.recover()
    assert service.get("old")["status"] == "interrupted"
    assert service.get("old")["gate"]["status"] == "incomplete"
    db.engine.dispose()


def test_npm_adapter_uses_private_configs_and_never_runs_lifecycle_scripts(tmp_path, monkeypatch):
    project, target = tmp_path / "project", tmp_path / "copy"
    project.mkdir()
    target.mkdir()
    (project / "package.json").write_text(
        json.dumps(
            {"name": "controlled", "version": "1", "scripts": {"postinstall": "touch must-not-run"}}
        )
    )
    (project / "package-lock.json").write_text(
        json.dumps(
            {
                "lockfileVersion": 3,
                "packages": {"": {}, "node_modules/example": {"version": "1.0.0"}},
            }
        )
    )
    before = (project / "package-lock.json").read_bytes()
    runner = AuditRunner(target, snapshot_project(project, target), AgentConfig())
    runner.availability["npm-audit"] = True
    monkeypatch.setattr("app.security.runner.npm_command", lambda: ["/trusted/npm"])

    def invoke(argv):
        assert argv[:1] == ["/trusted/npm"]
        assert "--ignore-scripts" in argv and "--package-lock-only" in argv
        assert "--registry=https://registry.npmjs.org" in argv
        user, global_ = argv[argv.index("--userconfig") + 1], argv[argv.index("--globalconfig") + 1]
        assert user != global_ and Path(user).read_text() == Path(global_).read_text() == ""
        assert str(project) not in argv
        return npm_payload()

    monkeypatch.setattr(runner, "invoke", invoke)
    result = runner.run("npm-audit")
    assert result["status"] == "completed" and len(result["findings"]) == 1
    assert (project / "package-lock.json").read_bytes() == before
    assert not (project / "must-not-run").exists()


def test_partial_source_scanner_output_prevents_clean_gate(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("value = 1")
    runner = AuditRunner(
        tmp_path, {"files": ["app.py"], "manifests": [], "skipped": []}, AgentConfig()
    )
    monkeypatch.setattr(
        "app.security.runner.scan_source",
        lambda *_: {
            "status": "completed",
            "findings": [],
            "finding_count": 0,
            "coverage": {"truncated": True},
        },
    )
    result = runner.run("bandit")
    assert result["status"] == "incomplete"
    assert security_gate([], [result])["status"] == "incomplete"


def test_rescan_alias_rebinding_and_unknown_baseline_are_denied(settings, tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "app.py").write_text("value = 1")
    monkeypatch.setattr(
        AuditRunner,
        "run",
        lambda self, scanner: {
            "scanner": scanner,
            "status": "completed",
            "findings": [],
            "errors": [],
        },
    )
    with TestClient(
        create_app(settings, agent_config=AgentConfig(scan_roots={"p": first}))
    ) as client:
        row = client.post("/api/security/audits", json={"project": "p", "authorized": True}).json()
        row = finish(client, row["id"])
    with TestClient(
        create_app(settings, agent_config=AgentConfig(scan_roots={"p": second}))
    ) as client:
        assert (
            client.post(
                "/api/security/audits",
                json={"project": "p", "authorized": True, "rescan_of": row["id"]},
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/security/audits",
                json={
                    "project": "p",
                    "authorized": True,
                    "rescan_of": "00000000-0000-0000-0000-000000000000",
                },
            ).status_code
            == 404
        )


def test_ai_selection_failure_does_not_disable_deterministic_scanners(
    settings, tmp_path, monkeypatch
):
    (tmp_path / "app.py").write_text("value = 1")
    calls = []

    def scan(self, scanner):
        calls.append(scanner)
        return {"scanner": scanner, "status": "completed", "findings": [], "errors": []}

    monkeypatch.setattr(AuditRunner, "run", scan)

    class Broken:
        def __init__(self, *_):
            pass

        async def select(self, _):
            raise TimeoutError("provider unavailable")

    with TestClient(
        create_app(
            settings,
            agent_config=AgentConfig(scan_roots={"p": tmp_path}, api_key=SecretStr("test-only")),
            security_provider_factory=Broken,
        )
    ) as client:
        row = client.post(
            "/api/security/audits", json={"project": "p", "authorized": True, "use_ai": True}
        ).json()
        row = finish(client, row["id"])
    assert set(calls) == set(SCANNERS) and row["gate"]["status"] == "passed"
    assert row["ai"]["status"] == "unavailable"


def test_gate_rejects_missing_duplicate_and_partial_scanner_inventories():
    assert security_gate([], scanner_records()[:1])["status"] == "incomplete"
    assert security_gate([], scanner_records() + scanner_records()[:1])["status"] == "incomplete"
    rows = scanner_records()
    rows[0]["errors"] = ["coverage failure"]
    assert security_gate([], rows)["status"] == "incomplete"


def test_combined_finding_limit_is_partial_and_retains_blocking_findings():
    from app.security.policy import collect_findings

    findings = [
        finding("bandit", f"rule-{i}", "d", severity="unknown", file="app.py", line=i)
        for i in range(501)
    ]
    findings.append(
        finding("bandit", "blocking", "d", severity="critical", file="app.py", line=900)
    )
    results = scanner_records()
    results[0]["findings"] = findings
    limited = collect_findings(results)
    assert len(limited) == 500 and limited[0]["severity"] == "critical"
    assert security_gate(limited, results)["status"] == "failed"
    assert all(s["status"] == "incomplete" for s in results)


def test_network_scanners_preserve_transport_without_sdk_secrets(monkeypatch):
    from app.agents.scanners import run_scanner

    monkeypatch.setenv("HTTPS_PROXY", "https://proxy.example.invalid")
    monkeypatch.setenv("GEMINI_API_KEY", "never-forward-this")
    result = run_scanner(
        [
            sys.executable,
            "-c",
            "import os,json;print(json.dumps([os.getenv('HTTPS_PROXY'),"
            "os.getenv('GEMINI_API_KEY')]))",
        ],
        5,
        network=True,
    )
    assert json.loads(result["output"]) == ["https://proxy.example.invalid", None]


def test_semgrep_rule_ids_are_portable_across_temporary_paths():
    from app.security.normalize import source_findings

    one = source_findings(
        "semgrep",
        [
            {
                "rule": "workspace.backend.agents.python-eval",
                "description": "eval",
                "severity": "WARNING",
                "file": "app.py",
                "line": 4,
            }
        ],
    )[0]
    two = source_findings(
        "semgrep",
        [
            {
                "rule": "_MEI123.app.agents.python-eval",
                "description": "eval",
                "severity": "WARNING",
                "file": "app.py",
                "line": 4,
            }
        ],
    )[0]
    assert one["vulnerability_id"] == "python-eval" and one["id"] == two["id"]


def test_ai_numeric_scores_and_upgrade_targets_must_be_supported():
    from app.security.ai import Recommendation, supported_recommendation

    row = finding(
        "npm-audit",
        "GHSA-real",
        "d",
        severity="high",
        package="example",
        installed_version="1.0",
        patched_versions=["2.0"],
        cvss={"score": 8.1},
    )

    def advice(message):
        return Recommendation(
            finding_ids=[row["id"]],
            priority="high",
            explanation=message,
            recommendation="Review the advisory",
            verification="Re-scan",
        )

    assert supported_recommendation(advice("Published CVSS 8.1"), [row])
    assert not supported_recommendation(advice("CVSS 9.9"), [row])
    assert not supported_recommendation(advice("Security score 99"), [row])
    assert supported_recommendation(advice("Upgrade to 2.0"), [row])
    assert not supported_recommendation(advice("pip install example==99.0"), [row])
    assert not supported_recommendation(advice("Fixed in 99.0"), [row])


def test_invalid_ci_threshold_configuration_is_incomplete(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SECURITY_GATE_THRESHOLD", "typo")
    assert gate_cli(["--project", str(tmp_path), "--authorized"]) == 2
    assert json.loads(capsys.readouterr().out)["gate"]["status"] == "incomplete"


def test_agent_cannot_add_shell_tools_or_arguments(settings, tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("answer = 42")
    denials = []
    monkeypatch.setattr(
        AuditRunner,
        "run",
        lambda self, scanner: {
            "scanner": scanner,
            "status": "completed",
            "findings": [],
            "errors": [],
        },
    )

    class Provider:
        def __init__(self, *_):
            pass

        async def select(self, _):
            return {
                "calls": [
                    {
                        "id": "unsafe",
                        "name": "run_shell",
                        "args": {"scanner": "bandit", "command": "not-executed"},
                    }
                ]
            }

        def record_tool_result(self, call, result):
            denials.append(result)

        async def conclude(self, _):
            return {"summary": "No unsupported tool executed", "recommendations": []}

    with TestClient(
        create_app(
            settings,
            agent_config=AgentConfig(scan_roots={"p": tmp_path}, api_key=SecretStr("test-only")),
            security_provider_factory=Provider,
        )
    ) as client:
        row = client.post(
            "/api/security/audits", json={"project": "p", "authorized": True, "use_ai": True}
        ).json()
        row = finish(client, row["id"])
    assert denials[0]["status"] == "denied" and row["gate"]["status"] == "passed"


def test_concurrent_audits_are_bounded_to_one_active_run(settings, tmp_path, monkeypatch):
    import threading

    (tmp_path / "app.py").write_text("answer = 42")
    release = threading.Event()

    def scan(self, scanner):
        release.wait(2)
        return {"scanner": scanner, "status": "completed", "findings": [], "errors": []}

    monkeypatch.setattr(AuditRunner, "run", scan)
    with TestClient(
        create_app(settings, agent_config=AgentConfig(scan_roots={"p": tmp_path}))
    ) as client:
        try:
            row = client.post(
                "/api/security/audits", json={"project": "p", "authorized": True}
            ).json()
            assert (
                client.post(
                    "/api/security/audits", json={"project": "p", "authorized": True}
                ).status_code
                == 409
            )
        finally:
            release.set()
        assert finish(client, row["id"])["status"] == "completed"
