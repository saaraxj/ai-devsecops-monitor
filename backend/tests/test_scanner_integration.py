"""M9 transport/scope regressions. Native Windows APIs below are explicitly mocked."""

import ctypes
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.agents.config import AgentConfig
from app.agents.scanner_support import failure_kind, scanner_executable, scanner_failure
from app.agents.scanners import run_scanner, scan_source, scanner_dll_directory
from app.security.policy import SCANNERS, security_gate
from app.security.runner import AuditRunner, pinned_inventory, snapshot_project


def test_production_scope_excludes_tests_generated_and_custom_virtualenvs(tmp_path):
    root, target = tmp_path / "project", tmp_path / "snapshot"
    root.mkdir()
    target.mkdir()
    (root / "main.py").write_text("answer = 42")
    (root / "widget.test.tsx").write_text("eval(input)")
    for directory in [
        "tests/fixtures/security/vulnerable",
        "fixtures",
        "dist",
        "build",
        "node_modules",
        "security-e2e",
        ".semgrep-venv",
        "coverage",
    ]:
        folder = root / directory
        folder.mkdir(parents=True)
        (folder / "unsafe.py").write_text("eval(input())")
    (root / ".semgrep-venv/pyvenv.cfg").write_text("home = C:/Python312")
    coverage = snapshot_project(root, target)
    assert coverage["files"] == ["main.py"]
    assert not coverage["skipped"]
    assert {"tests", "fixtures", "dist", "node_modules", ".semgrep-venv"}.issubset(
        coverage["scope_exclusions"]
    )
    fixture = root / "tests/fixtures/security/vulnerable"
    (fixture / "widget.test.tsx").write_text("eval(input)")
    with tempfile.TemporaryDirectory() as copy:
        selected = snapshot_project(fixture, Path(copy))
        assert selected["files"] == ["unsafe.py", "widget.test.tsx"]
        result = AuditRunner(Path(copy), selected, AgentConfig()).run("bandit")
        assert result["status"] == "completed"
        assert any(f["vulnerability_id"] == "B307" for f in result["findings"])


def test_real_child_utf8_private_appdata_stderr_and_bom(monkeypatch):
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    monkeypatch.setenv("GEMINI_API_KEY", "sensitive-marker")
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")
    child = (
        "import json,os,sys; "
        "print('CERTIFICATE_VERIFY_FAILED password=sensitive-marker', file=sys.stderr); "
        "print('\\ufeff'+json.dumps({'unicode':'caf\u00e9', 'encoding':sys.stdout.encoding, "
        "'appdata':os.environ['APPDATA'], 'home':os.environ['HOME'], "
        "'key':os.getenv('GEMINI_API_KEY'), 'systemroot':os.getenv('SYSTEMROOT')},"
        "ensure_ascii=False)); sys.exit(1)"
    )
    result = run_scanner([sys.executable, "-c", child], 5)
    evidence = json.loads(result["output"])
    assert evidence["unicode"] == "caf\u00e9" and evidence["encoding"] == "utf-8"
    assert Path(evidence["appdata"]).parent == Path(evidence["home"])
    assert evidence["key"] is None and result["diagnostic"] == "tls"
    assert evidence["systemroot"] == "C:\\Windows"
    assert "sensitive-marker" not in json.dumps(result)
    assert "certificate verification" in scanner_failure("pip-audit", result)


@pytest.mark.parametrize(
    "stderr,category",
    [
        ("SSLCertVerificationError token=do-not-print", "tls"),
        ("ProxyError https://name:secret@example.invalid", "proxy"),
        ("ConnectionError: connection refused", "network"),
        ("UnicodeEncodeError: charmap codec", "encoding"),
        ("Failed to find semgrep-core.exe in PATH", "semgrep_core"),
        ("unsupported platform Windows ARM", "platform"),
        ("unrecognized arguments: --disable-pip", "arguments"),
        ("InvalidRuleSchemaError: private source", "rules"),
        ("Fatal error in launcher: private path", "python"),
        ("PermissionError: Access is denied", "permission"),
        ("git is not installed", "git"),
    ],
)
def test_diagnostics_are_allowlisted_not_raw_excerpts(stderr, category):
    assert failure_kind(stderr) == category
    message = scanner_failure("semgrep", {"returncode": 2, "diagnostic": category})
    assert "exit 2" in message
    assert all(
        secret not in message
        for secret in ["do-not-print", "secret@", "private source", "private path"]
    )


def test_missing_executable_and_invalid_json_are_actionable_and_incomplete(tmp_path, monkeypatch):
    result = run_scanner([str(tmp_path / "missing.exe")], 5)
    assert result["error"] == "scanner_launch_not_found"
    assert str(tmp_path) not in scanner_failure("pip-audit", result)
    (tmp_path / "requirements.txt").write_text("six==1.17.0")
    runner = AuditRunner(
        tmp_path, {"files": [], "manifests": ["requirements.txt"], "skipped": []}, AgentConfig()
    )
    runner.availability["pip-audit"] = True
    monkeypatch.setattr(
        "app.security.runner.run_scanner",
        lambda *a, **k: {
            "status": "completed",
            "returncode": 1,
            "output": "secret arbitrary text",
            "diagnostic": "tls",
        },
    )
    monkeypatch.setattr("app.security.runner.scanner_executable", lambda *_: sys.executable)
    result = runner.run("pip-audit")
    assert result["status"] == "incomplete" and not result["findings"]
    assert "TLS certificate" in result["errors"][0]
    assert "secret arbitrary text" not in json.dumps(result)
    records = [
        result,
        *[
            {"scanner": name, "status": "not_applicable", "errors": []}
            for name in SCANNERS
            if name != "pip-audit"
        ],
    ]
    assert security_gate([], records)["status"] == "incomplete"


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-be", "utf-8-sig", "utf-8"])
@pytest.mark.parametrize("newline", ["\r\n", "\n"])
def test_powershell_utf16_inventory_is_normalized_without_source_writes(
    tmp_path, monkeypatch, encoding, newline
):
    source = tmp_path / "requirements.txt"
    original = f"# PowerShell export{newline}six==1.17.0{newline}".encode(encoding)
    if encoding == "utf-16-be":
        original = b"\xfe\xff" + original
    source.write_bytes(original)
    runner = AuditRunner(
        tmp_path,
        {"files": [], "manifests": [source.name], "skipped": []},
        AgentConfig(security_pip_audit_executable=sys.executable),
    )

    def execute(argv, timeout, **options):
        path = Path(argv[argv.index("-r") + 1])
        assert path != source and path.read_bytes() == b"six==1.17.0\n"
        assert "--disable-pip" in argv and "--no-deps" in argv and "--timeout" in argv
        assert options == {"network": True}
        return {
            "status": "completed",
            "returncode": 0,
            "output": '\ufeff{"dependencies":[{"name":"six","version":"1.17.0","vulns":[]}]}',
        }

    monkeypatch.setattr("app.security.runner.run_scanner", execute)
    assert runner.run("pip-audit")["status"] == "completed"
    assert source.read_bytes() == original
    assert pinned_inventory("six==1.17.0".encode("utf-8-sig")) == {"six": "1.17.0"}
    with pytest.raises(ValueError, match="UTF-8"):
        pinned_inventory(b"\x80\x81")


def test_configured_executable_quotes_expansion_and_shell_shim_denial(tmp_path, monkeypatch):
    executable = tmp_path / "tools with spaces/pip-audit.exe"
    executable.parent.mkdir()
    executable.touch()
    monkeypatch.setenv("M9_SCANNER_TEST_HOME", str(executable.parent))
    assert scanner_executable(f'"{executable}"', "pip-audit") == str(executable)
    assert scanner_executable("$M9_SCANNER_TEST_HOME/pip-audit.exe", "pip-audit") == str(executable)
    for value in ["relative.exe", f"{executable} --command injected", str(tmp_path / "tool.cmd")]:
        assert scanner_executable(value, "pip-audit") is None


def test_mocked_windows_frozen_dll_directory_restored_on_launch_failure(monkeypatch):
    from app.agents import scanners

    calls = []

    def get_directory(size, buffer):
        buffer.value = "C:\\AppMonitor\\_MEI123"
        return len(buffer.value)

    kernel = SimpleNamespace(
        GetDllDirectoryW=Mock(side_effect=get_directory),
        SetDllDirectoryW=Mock(side_effect=lambda value: calls.append(value) or 1),
    )
    monkeypatch.setattr(ctypes, "WinDLL", lambda *a, **k: kernel, raising=False)
    monkeypatch.setattr(scanners.sys, "platform", "win32")
    monkeypatch.setattr(scanners.sys, "frozen", True, raising=False)
    with pytest.raises(OSError, match="simulated launch failure"), scanner_dll_directory(False):
        assert calls == [None]
        raise OSError("simulated launch failure")
    assert calls == [None, "C:\\AppMonitor\\_MEI123"]
    calls.clear()
    with scanner_dll_directory(True):
        pass
    assert not calls  # Bundled Bandit retains the parent's DLL search path.


def test_mocked_frozen_bookkeeping_only_reaches_owned_bandit_worker(tmp_path, monkeypatch):
    from app.agents import scanners

    bundle = tmp_path / "bundle"
    monkeypatch.setattr(scanners.sys, "frozen", True, raising=False)
    monkeypatch.setattr(scanners.sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", str(bundle))
    monkeypatch.setenv("PATH", os.pathsep.join([str(bundle), str(bundle / "dlls"), "/trusted"]))
    captured = []

    def process(argv, **kwargs):
        captured.append(kwargs["env"])
        return SimpleNamespace(
            stdout=io.BytesIO(b"{}"), stderr=io.BytesIO(b""), returncode=0, wait=lambda **k: 0
        )

    # API behavior is tested separately above; avoid a real Windows DLL call here.
    monkeypatch.setattr(scanners.sys, "platform", "linux")
    monkeypatch.setattr(scanners.subprocess, "Popen", process)
    run_scanner([sys.executable, "external-tool"], 5)
    run_scanner([sys.executable, "--bandit-worker"], 5)
    external, internal = captured
    assert "_PYI_APPLICATION_HOME_DIR" not in external
    assert str(bundle) not in external["PATH"]
    assert internal["_PYI_APPLICATION_HOME_DIR"] == str(bundle)
    assert external["PATH"].split(os.pathsep)[0] == str(Path(sys.executable).parent)


def test_mocked_semgrep_failure_preserves_exit_diagnostics_and_local_rules(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("answer = 42")
    monkeypatch.setattr("app.agents.scanners.scanner_available", lambda *_: True)

    def execute(argv, timeout):
        assert "--oss-only" in argv and argv[argv.index("--jobs") + 1] == "1"
        assert Path(argv[argv.index("--config") + 1]).is_file()
        assert (Path(argv[-1]) / ".semgrepignore").read_bytes() == b"# Scan the bounded snapshot.\n"
        assert argv[argv.index("--project-root") + 1] == argv[-1]
        return {"status": "completed", "returncode": 2, "output": "", "diagnostic": "semgrep_core"}

    monkeypatch.setattr("app.agents.scanners.run_scanner", execute)
    result = scan_source(tmp_path, "semgrep", AgentConfig())
    assert result["status"] == "error" and result["returncode"] == 2
    assert "semgrep-core" in result["message"] and "WSL" in result["message"]


def test_mocked_semgrep_zero_findings_without_target_coverage_is_incomplete(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("answer = 42")
    monkeypatch.setattr("app.agents.scanners.scanner_available", lambda *_: True)
    monkeypatch.setattr(
        "app.agents.scanners.run_scanner",
        lambda *a, **k: {
            "status": "completed",
            "returncode": 0,
            "output": '{"results":[],"paths":{"scanned":[]}}',
        },
    )
    runner = AuditRunner(
        tmp_path, {"files": ["app.py"], "manifests": [], "skipped": []}, AgentConfig()
    )
    runner.availability["semgrep"] = True
    result = runner.run("semgrep")
    assert result["status"] == "incomplete" and not result["findings"]
    assert "did not confirm all copied source targets" in result["errors"][0]
