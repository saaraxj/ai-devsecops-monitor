"""Single-process launcher: pre-bound loopback socket, health gate and native controls."""

import argparse
import asyncio
import http.client
import json
import logging
import logging.handlers
import os
import re
import secrets
import signal
import threading
import time
import webbrowser

from app import __version__
from app.agents.redaction import Redactor
from app.desktop.credentials import CredentialStore
from app.desktop.instance import InstanceLock, bind_loopback
from app.desktop.paths import UserPaths, frontend_directory
from app.desktop.storage import PreferenceStore, atomic_write, read_json

logger = logging.getLogger("appmonitor.desktop")
log_redactor = Redactor()


class PrivateFormatter(logging.Formatter):
    def format(self, record):
        return log_redactor.text(super().format(record))


def configure_logging(paths):
    handler = logging.handlers.RotatingFileHandler(
        paths.root / "logs" / "desktop.log",
        maxBytes=2 * 1024**2,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(PrivateFormatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().handlers[:] = [handler]
    logger.handlers[:] = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False


def request_instance(info, path="health", method="GET"):
    origin = info.get("origin", "")
    if not isinstance(origin, str):
        raise ValueError("Invalid local instance record")
    # Never use a state file to make requests to a remote host or arbitrary URL.
    from urllib.parse import urlsplit

    parsed = urlsplit(origin)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
        raise ValueError("Invalid local instance record")
    token = info.get("token", "")
    if not isinstance(token, str) or not token.isascii() or not 16 <= len(token) <= 128:
        raise ValueError("Invalid local instance capability")
    # A direct HTTP connection cannot use proxy settings or initialize unrelated
    # HTTPS/FTP handlers during frozen startup. It never follows a redirect.
    connection = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=1)
    try:
        connection.request(method, f"/api/desktop/{path}", headers={"X-AppMonitor-Token": token})
        response = connection.getresponse()
        content = response.read(16385)
        if response.status != 200 and response.status != 202:
            raise OSError("Local instance rejected the request")
        if len(content) > 16384:
            raise ValueError("Invalid local instance response")
        data = json.loads(content)
    finally:
        connection.close()
    if not isinstance(data, dict):
        raise ValueError("Invalid local instance response")
    if path == "health" and not secrets.compare_digest(data.get("instance", ""), token):
        raise ValueError("Another service answered the health probe")
    return data


def await_health(info, thread, timeout=120):
    deadline = time.monotonic() + timeout
    failure = None
    while time.monotonic() < deadline and thread.is_alive():
        try:
            if request_instance(info).get("ready"):
                return
        except (OSError, ValueError) as exc:
            failure = exc
        time.sleep(0.1)
    if failure is not None:
        logger.error("Health probe failed (%s)", type(failure).__name__)
    raise RuntimeError("AppMonitor did not become healthy")


def load_agent_config(paths, vault):
    from pydantic import SecretStr

    from app.agents.config import AgentConfig

    # Non-secret optional operator settings retain the existing environment workflow.
    config = AgentConfig.from_env()
    values = read_json(paths.root / "settings.json")
    allowed = set(AgentConfig.model_fields) - {"api_key", "configuration_error"}
    values = {key: value for key, value in values.items() if key in allowed}
    notice = None
    try:
        config = AgentConfig.model_validate({**config.model_dump(), **values})
    except ValueError:
        config = AgentConfig(configuration_error="Invalid desktop settings.json")
    try:
        key = vault.load()
    except (OSError, ValueError, UnicodeError):
        key = ""
        notice = "Saved Gemini key could not be unlocked; local monitoring remains available."
    if key and key not in log_redactor.secrets:
        log_redactor.secrets.append(key)
    # Never use a developer's ambient key or read CWD/.env in standalone mode.
    return config.model_copy(update={"api_key": SecretStr(key)}), notice


class DesktopRuntime:
    def __init__(self, paths, port, *, headless=False):
        self.paths = paths
        self.socket = bind_loopback(port)
        self.origin = f"http://127.0.0.1:{self.socket.getsockname()[1]}"
        self.token = secrets.token_urlsafe(32)
        self.info = {"origin": self.origin, "token": self.token}
        self.stop_requested, self.configure_requested = threading.Event(), threading.Event()
        self.preferences = PreferenceStore(paths.root / "preferences.json")
        self.vault = CredentialStore(paths.root / "gemini-key.dpapi")
        self.native_configuration = os.name == "nt" and not headless
        self.credential_notice = None
        self.loop, self.app, self.server = None, None, None
        self.thread = threading.Thread(target=self._serve, name="AppMonitor backend")

    @property
    def browser_url(self):
        return f"{self.origin}/_desktop/open?ticket={self.token}"

    def _serve(self):
        try:
            import uvicorn

            from app.core.config import Settings
            from app.desktop.web import install_desktop
            from app.main import create_app
            from app.reporting.config import ReportConfig

            config, self.credential_notice = load_agent_config(self.paths, self.vault)
            self.app = create_app(
                Settings(self.paths.database_url, (self.origin,)),
                agent_config=config,
                report_config=ReportConfig.from_env(),
            )
            install_desktop(self.app, self, frontend_directory())
            self.server = uvicorn.Server(
                uvicorn.Config(
                    self.app,
                    host="127.0.0.1",
                    loop="asyncio",
                    http="h11",
                    ws="websockets",
                    workers=1,
                    access_log=False,
                    log_config=None,
                    log_level="warning",
                    timeout_graceful_shutdown=30,
                )
            )
            # A health timeout/Ctrl+C can request stop while heavy imports or
            # configuration are still running and no Server exists yet.
            if self.stop_requested.is_set():
                self.server.should_exit = True

            async def serve():
                self.loop = asyncio.get_running_loop()
                await self.server.serve(sockets=[self.socket])

            asyncio.run(serve())
        except Exception as exc:
            # No repr, exception body, traceback, configuration or credential values.
            module = getattr(exc, "name", None)
            if isinstance(module, str) and re.fullmatch(r"[A-Za-z0-9_.]{1,160}", module):
                logger.error("Backend stopped (%s, module %s)", type(exc).__name__, module)
            else:
                logger.error("Backend stopped (%s)", type(exc).__name__)
        finally:
            self.stop_requested.set()
            self.socket.close()

    def stop(self):
        self.stop_requested.set()
        if self.server:
            self.server.should_exit = True

    def apply_credentials(self):
        async def apply():
            from pydantic import SecretStr

            service = self.app.state.investigations
            security = self.app.state.security
            if service.tasks or security.tasks:
                return False  # Saved for next launch; do not change active work.
            key = self.vault.load()
            values = read_json(self.paths.root / "settings.json")
            config = service.config.model_copy(
                update={
                    "api_key": SecretStr(key),
                    "model": values.get("model", service.config.model),
                }
            )
            # Reports share this same redactor. Keep old keys redacted after rotation too.
            if key and key not in service.redactor.secrets:
                service.redactor.secrets.append(key)
            if key and key not in security.redactor.secrets:
                security.redactor.secrets.append(key)
            if key and key not in log_redactor.secrets:
                log_redactor.secrets.append(key)
            service.config = service.tools.config = config
            security.config = config
            self.credential_notice = None
            return True

        return asyncio.run_coroutine_threadsafe(apply(), self.loop).result(timeout=5)


def existing_instance(paths, *, stop=False, no_browser=False):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        info = read_json(paths.root / "instance.json")
        try:
            request_instance(info)
            if stop:
                request_instance(info, "shutdown", "POST")
            elif not no_browser:
                webbrowser.open(f"{info['origin']}/_desktop/open?ticket={info['token']}")
            return 0
        except (OSError, ValueError):
            time.sleep(0.1)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="AppMonitor AI local desktop launcher")
    parser.add_argument("--version", action="version", version=f"AppMonitor AI {__version__}")
    parser.add_argument("--stop", action="store_true", help="Gracefully stop the current instance")
    parser.add_argument(
        "--headless", action="store_true", help="Run without the native control window"
    )
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--data-dir", type=str, help="Advanced: isolated user-data directory")
    parser.add_argument(
        "--port", type=int, default=8765, help="Preferred local port, or 0 for automatic"
    )
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535")
    from pathlib import Path

    paths = (
        UserPaths(Path(args.data_dir).expanduser().resolve())
        if args.data_dir
        else UserPaths.default()
    )
    paths.initialize()
    configure_logging(paths)
    lock = InstanceLock(paths.root / "instance.lock")
    if not lock.acquire():
        return existing_instance(paths, stop=args.stop, no_browser=args.no_browser)
    runtime = None
    try:
        if args.stop:
            return 0  # Lock acquisition proves no instance is running; ignore stale PID files.
        runtime = DesktopRuntime(paths, args.port, headless=args.headless)
        # Publish ownership before imports/startup so a second launch can wait for
        # this exact instance, and diagnostics can distinguish a failed health gate.
        atomic_write(paths.root / "instance.json", json.dumps(runtime.info).encode("utf-8"))
        runtime.thread.start()
        await_health(runtime.info, runtime.thread)
        logger.info("Local backend ready")
        if not args.no_browser:
            webbrowser.open(runtime.browser_url)
        if args.headless:
            for signum in (signal.SIGTERM, signal.SIGINT):
                signal.signal(signum, lambda *_: runtime.stop_requested.set())
            runtime.stop_requested.wait()
        else:
            from app.desktop.window import run_window

            run_window(runtime)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        logger.error("Launcher failed (%s)", type(exc).__name__)
        if not args.headless:
            from app.desktop.window import startup_error

            startup_error()
        return 1
    finally:
        if runtime:
            runtime.stop()
            if runtime.thread.ident is not None:
                runtime.thread.join()  # Lifespan owns orderly collectors/jobs/scanner cleanup.
            else:
                runtime.socket.close()
        (paths.root / "instance.json").unlink(missing_ok=True)
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
