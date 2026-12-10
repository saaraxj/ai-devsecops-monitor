import json
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agents.config import AgentConfig
from app.core.config import Settings
from app.desktop.credentials import CredentialStore, dpapi
from app.desktop.instance import InstanceLock, bind_loopback
from app.desktop.launcher import await_health, load_agent_config, request_instance
from app.desktop.paths import UserPaths, frontend_directory
from app.desktop.storage import PreferenceStore
from app.desktop.web import FrontendFiles, install_desktop
from app.main import create_app
from app.reporting.config import ReportConfig


@pytest.fixture
def desktop(tmp_path):
    frontend = tmp_path / "bundle" / "frontend"
    (frontend / "assets").mkdir(parents=True)
    (frontend / "index.html").write_text("<html><head></head><body>AppMonitor</body></html>")
    (frontend / "assets" / "app.js").write_text('console.log("bundled")')
    paths = UserPaths(tmp_path / "user")
    paths.root.mkdir()
    runtime = SimpleNamespace(
        token="instance-capability",
        origin="http://127.0.0.1:8765",
        preferences=PreferenceStore(paths.root / "preferences.json"),
        native_configuration=True,
        credential_notice=None,
        configure_requested=threading.Event(),
        stop_requested=threading.Event(),
    )
    app = create_app(
        Settings(paths.database_url, (runtime.origin,)),
        agent_config=AgentConfig(),
        report_config=ReportConfig(automatic=False),
    )
    install_desktop(app, runtime, frontend)
    with TestClient(app, base_url=runtime.origin) as client:
        yield client, runtime, paths


def authenticate(client, runtime):
    result = client.get("/_desktop/open", params={"ticket": runtime.token}, follow_redirects=False)
    assert result.status_code == 303
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]
    return {"Origin": runtime.origin, "X-AppMonitor-Desktop": "1"}


@pytest.mark.parametrize("windows_separators", [False, True])
def test_frontend_spa_assets_api_and_reserved_paths(desktop, monkeypatch, windows_separators):
    if windows_separators:
        original = FrontendFiles.get_path
        monkeypatch.setattr(
            FrontendFiles, "get_path", lambda self, scope: original(self, scope).replace("/", "\\")
        )
    client, _, _ = desktop
    for path in ("/", "/reports", "/investigations/history", "/index.html"):
        result = client.get(path)
        assert result.status_code == 200
        assert "text/html" in result.headers["content-type"]
        assert "/_desktop/bridge.js" in result.text
        assert result.headers["cache-control"] == "no-store"
    assert client.get("/assets/app.js").text == 'console.log("bundled")'
    assert "immutable" in client.get("/assets/app.js").headers["cache-control"]
    for path in ("/api/missing", "/ws/missing", "/_desktop/missing", "/assets/missing.js", "/.env"):
        assert client.get(path).status_code == 404
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/health", headers={"Host": "attacker.invalid"}).status_code == 400
    assert (
        client.get("/api/health", headers={"Origin": "https://attacker.invalid"}).status_code == 403
    )


def test_controls_require_instance_cookie_and_origin(desktop):
    client, runtime, _ = desktop
    for action in ("configure", "shutdown"):
        assert client.post("/api/desktop/" + action).status_code == 403
    assert client.get("/_desktop/open?ticket=wrong").status_code == 403
    assert client.get("/_desktop/open", params={"ticket": "invalid-ü"}).status_code == 403
    headers = authenticate(client, runtime)
    assert client.post("/api/desktop/shutdown").status_code == 403
    assert client.post("/api/desktop/configure", headers=headers).status_code == 202
    assert runtime.configure_requested.is_set()
    assert client.post("/api/desktop/shutdown", headers=headers).status_code == 202
    assert runtime.stop_requested.is_set()
    assert client.get("/api/desktop/status").json() == {
        "desktop": True,
        "native_configuration": True,
        "credential_notice": None,
    }
    assert "instance-capability" not in client.get("/_desktop/bridge.js").text


def test_persistent_preferences_allowlist_and_unavailable_native_dialog(desktop):
    client, runtime, paths = desktop
    headers = authenticate(client, runtime)
    payload = {"key": "appmonitor.displayName", "value": "Demo"}
    assert client.post("/api/desktop/preferences", json=payload, headers=headers).status_code == 200
    assert PreferenceStore(paths.root / "preferences.json").get()[payload["key"]] == "Demo"
    assert client.get("/api/desktop/preferences").json() == {payload["key"]: "Demo"}
    for key, value in [
        ("api_key", "private"),
        ("appmonitor.theme", "invalid"),
        ("appmonitor.displayName", "x" * 41),
    ]:
        result = client.post(
            "/api/desktop/preferences", json={"key": key, "value": value}, headers=headers
        )
        assert result.status_code == 422
    runtime.native_configuration = False
    assert client.post("/api/desktop/configure", headers=headers).status_code == 409


def test_resources_use_bundle_and_state_uses_user_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "read-only-bundle"), raising=False)
    assert frontend_directory() == tmp_path / "read-only-bundle" / "frontend"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "local"))
    paths = UserPaths.default()
    paths.initialize()
    assert paths.root == tmp_path / "local" / "AppMonitorAI"
    assert (paths.root / "cache" / "matplotlib").is_dir()
    assert paths.database_url.endswith("/AppMonitorAI/data/appmonitor.db")
    assert str(tmp_path / "read-only-bundle") not in paths.database_url
    assert os.environ["MPLCONFIGDIR"] == str(paths.root / "cache" / "matplotlib")


def test_os_lock_lifetime_and_port_conflict(tmp_path):
    first, second = (
        InstanceLock(tmp_path / "instance.lock"),
        InstanceLock(tmp_path / "instance.lock"),
    )
    assert first.acquire()
    assert not second.acquire()
    first.release()
    assert second.acquire()
    second.release()
    with bind_loopback(0) as occupied, bind_loopback(occupied.getsockname()[1]) as fallback:
        assert fallback.getsockname()[0] == "127.0.0.1"
        assert fallback.getsockname()[1] != occupied.getsockname()[1]


def test_credentials_never_plaintext_and_ambient_key_not_used(tmp_path, monkeypatch):
    secret = "private-test-marker"
    vault = CredentialStore(tmp_path / "gemini-key.dpapi", lambda value, **_: value[::-1])
    vault.save(secret)
    assert secret.encode() not in vault.path.read_bytes()
    assert vault.load() == secret
    vault.save("")
    assert not vault.path.exists()
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    config, notice = load_agent_config(UserPaths(tmp_path), vault)
    assert not config.api_key.get_secret_value() and notice is None
    broken = CredentialStore(vault.path, Mock(side_effect=OSError(secret)))
    broken.path.write_bytes(b"not-valid-dpapi")
    config, notice = load_agent_config(UserPaths(tmp_path), broken)
    assert not config.api_key.get_secret_value() and secret not in notice


@pytest.mark.skipif(os.name != "nt", reason="Actual current-user DPAPI requires Windows")
def test_real_windows_dpapi_roundtrip_and_corruption(tmp_path):
    vault = CredentialStore(tmp_path / "credential.dpapi")
    vault.save("native-test-marker")
    assert b"native-test-marker" not in vault.path.read_bytes()
    assert vault.load() == "native-test-marker"
    with pytest.raises(OSError):
        dpapi(b"invalid-ciphertext", decrypt=True)


def test_health_is_identity_checked_and_failed_start_never_ready(monkeypatch):
    with pytest.raises(ValueError):
        request_instance({"origin": "https://remote.invalid", "token": ""})
    with pytest.raises(RuntimeError):
        await_health({}, SimpleNamespace(is_alive=lambda: False), timeout=0.01)


def test_failed_health_never_opens_browser(tmp_path, monkeypatch):
    from app.desktop import launcher

    runtime = SimpleNamespace(
        info={},
        thread=SimpleNamespace(start=Mock(), is_alive=lambda: False, ident=None),
        socket=SimpleNamespace(close=Mock()),
        stop=Mock(),
    )
    browser = Mock()
    monkeypatch.setattr(launcher, "DesktopRuntime", lambda *a, **k: runtime)
    monkeypatch.setattr(launcher, "configure_logging", lambda *a: None)
    monkeypatch.setattr(launcher.webbrowser, "open", browser)
    assert launcher.main(["--headless", "--data-dir", str(tmp_path)]) == 1
    browser.assert_not_called()
    runtime.stop.assert_called_once()
    runtime.socket.close.assert_called_once()


def test_desktop_log_formatter_redacts_traceback_and_message():
    import logging

    from app.desktop.launcher import PrivateFormatter, log_redactor

    secret = "private-test-log-marker"
    log_redactor.secrets.append(secret)
    try:
        try:
            raise OSError(secret)
        except OSError:
            record = logging.LogRecord(
                "app.test", logging.ERROR, __file__, 1, "failed %s", (secret,), sys.exc_info()
            )
        assert secret not in PrivateFormatter().format(record)
    finally:
        log_redactor.secrets.remove(secret)


def test_stop_during_backend_initialization_does_not_leave_a_server(tmp_path, monkeypatch):
    import uvicorn

    from app.desktop import launcher

    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<html><head></head></html>")
    monkeypatch.setattr(launcher, "frontend_directory", lambda: frontend)
    paths = UserPaths(tmp_path / "user")
    paths.initialize()
    runtime = launcher.DesktopRuntime(paths, 0, headless=True)
    entered, resume = threading.Event(), threading.Event()
    original = uvicorn.Config

    def delayed_config(*args, **kwargs):
        entered.set()
        assert resume.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(uvicorn, "Config", delayed_config)
    try:
        runtime.thread.start()
        assert entered.wait(10)
        assert runtime.server is None
        runtime.stop()
        resume.set()
        runtime.thread.join(10)
        assert not runtime.thread.is_alive()
        assert runtime.socket.fileno() == -1
    finally:
        resume.set()
        runtime.stop()
        runtime.thread.join(10)


def test_frozen_bandit_uses_worker_entry(desktop, tmp_path, monkeypatch):
    from app.agents import scanners

    source = tmp_path / "source"
    source.mkdir()
    (source / "example.py").write_text("value = eval(input())")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    call = Mock(return_value={"status": "completed", "returncode": 0, "output": '{"results": []}'})
    monkeypatch.setattr(scanners, "run_scanner", call)
    assert scanners.scan_source(source, "bandit", AgentConfig())["status"] == "completed"
    assert call.call_args.args[0][1] == "--bandit-worker"


def test_desktop_credential_and_instance_files_cannot_be_authorized_logs(desktop, tmp_path):
    from app.agents.tools import ToolRegistry

    for name in ("gemini-key.dpapi", "INSTANCE.JSON", ".ENV"):
        path = tmp_path / name
        path.write_text("must not become evidence")
        config = AgentConfig(log_sources={"private": path})
        registry = ToolRegistry(None, config)
        result = registry.read_authorized_log({}, "private", 20)
        assert result["status"] == "denied"


def test_launcher_real_subprocess_duplicate_shutdown_and_restart(tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<html><head></head><body>AppMonitor</body></html>")
    data = tmp_path / "data"
    script = (
        "from pathlib import Path; from app.desktop import launcher; "
        f"launcher.frontend_directory=lambda:Path({str(frontend)!r}); "
        "raise SystemExit(launcher.main())"
    )
    command = [
        sys.executable,
        "-c",
        script,
        "--headless",
        "--no-browser",
        "--port",
        "0",
        "--data-dir",
        str(data),
    ]
    processes = []
    try:
        for _run in range(2):
            owner = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            processes.append(owner)
            deadline = time.monotonic() + 90
            info = None
            while time.monotonic() < deadline:
                if owner.poll() is not None:
                    pytest.fail("Owned launcher exited before startup")
                try:
                    info = json.loads((data / "instance.json").read_text())
                    if request_instance(info).get("ready"):
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.1)
            else:
                pytest.fail("Owned launcher did not become ready")
            assert subprocess.run(command, timeout=10).returncode == 0
            assert json.loads((data / "instance.json").read_text()) == info
            assert subprocess.run([*command, "--stop"], timeout=10).returncode == 0
            owner.wait(timeout=30)
            assert owner.returncode == 0
            assert (data / "data" / "appmonitor.db").is_file()
            assert not (data / "instance.json").exists()
            assert not list(tmp_path.glob("_MEI*"))
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=30)
