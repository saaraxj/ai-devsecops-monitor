"""Exercise a built binary without an installed runtime or a live Gemini key.

Run with the builder's Python; only stdlib is used by this harness. Never points
at an operator database or external process. Exit nonzero on any failed check.
"""

import argparse
import base64
import hashlib
import http.cookiejar
import json
import os
import re
import runpy
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def wait(check, seconds=180):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = check()
            if value:
                return value
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.2)
    raise RuntimeError("Packaged smoke check timed out")


def websocket_sample(origin, session_id):
    port = int(origin.rsplit(":", 1)[1])
    with socket.create_connection(("127.0.0.1", port), timeout=15) as connection:
        nonce = base64.b64encode(os.urandom(16)).decode()
        connection.sendall(
            (
                f"GET /ws/sessions/{session_id}?after_id=0 HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\nOrigin: {origin}\r\n"
                "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {nonce}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        stream = connection.makefile("rb")
        assert b"101" in stream.readline(), "Packaged WebSocket handshake failed"
        while stream.readline() != b"\r\n":
            pass
        frame = stream.read(2)
        length = frame[1] & 127
        if length in (126, 127):
            length = int.from_bytes(stream.read(2 if length == 126 else 8), "big")
        message = json.loads(stream.read(length))
        assert message["type"] == "metric" and message["data"]["rss_bytes"] > 0


def run(executable):
    release = runpy.run_path(str(Path(__file__).resolve().parents[1] / "backend/app/__init__.py"))[
        "__version__"
    ]
    identity = subprocess.run(
        [str(executable), "--version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert identity.stdout.strip() == f"AppMonitor AI {release}"
    with tempfile.TemporaryDirectory(prefix="appmonitor-packaged-smoke-") as temporary:
        root = Path(temporary)
        user = root / "user-data"
        user.mkdir()
        source = root / "scanner-source"
        source.mkdir()
        (source / "unsafe.py").write_text("value = eval(input())", encoding="utf-8")
        (source / "requirements.lock").write_text("six==1.17.0\n", encoding="utf-8")
        settings = json.dumps(
            {
                "scan_roots": {"smoke": str(source)},
                "security_pip_audit_executable": str(root / "absent-pip-audit.exe"),
                "semgrep_executable": str(root / "absent-semgrep.exe"),
            }
        ).encode("utf-8")
        (user / "settings.json").write_bytes(settings)
        (user / "preferences.json").write_text(
            json.dumps(
                {
                    "appmonitor.theme": "light",
                    "appmonitor.displayName": "Legacy operator",
                }
            ),
            encoding="utf-8",
        )
        blocker = socket.socket()
        blocker.bind(("127.0.0.1", 0))
        blocker.listen()
        preferred = blocker.getsockname()[1]
        environment = {
            **os.environ,
            "GEMINI_API_KEY": "",
            "AGENT_LOG_SOURCES": "{}",
            "AGENT_SCAN_ROOTS": "{}",
            "REPORTS_AUTOMATIC": "false",
        }
        command = [
            str(executable),
            "--headless",
            "--no-browser",
            "--port",
            str(preferred),
            "--data-dir",
            str(user),
        ]
        jar = http.cookiejar.CookieJar()
        client = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)
        )
        owner = None
        saved_report = None
        saved_audit = None
        try:
            for iteration in range(2):
                launch_log = root / "launcher-output.log"
                with launch_log.open("wb") as output:
                    owner = subprocess.Popen(
                        command,
                        cwd=root,
                        env=environment,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                    )

                def ready_record(owner=owner, launch_log=launch_log):
                    if owner.poll() is not None:
                        desktop_log = user / "logs" / "desktop.log"
                        detail = desktop_log.read_text() if desktop_log.exists() else ""
                        # Isolated test data has no credentials; retain startup diagnostics.
                        raise RuntimeError(
                            "Owned executable exited before startup. "
                            + detail
                            + launch_log.read_text(errors="replace")
                        )
                    return json.loads((user / "instance.json").read_text())

                info = wait(ready_record)
                origin = info["origin"]
                assert origin.startswith("http://127.0.0.1:")
                assert not origin.endswith(":" + str(preferred)), "Occupied port was not avoided"

                def request(path, data=None, *, info=info, origin=origin):
                    headers = {"X-AppMonitor-Token": info["token"]}
                    content = None if data is None else json.dumps(data).encode()
                    if content is not None:
                        headers["Content-Type"] = "application/json"
                    with client.open(
                        urllib.request.Request(origin + path, content, headers),
                        timeout=30,
                    ) as response:
                        return response.read()

                def api(path, data=None):
                    return json.loads(request("/api/" + path, data))

                health = wait(lambda: api("desktop/health"))
                assert health["instance"] == info["token"]
                assert api("health")["status"] == "ok"
                assert json.loads(request("/openapi.json"))["info"]["version"] == release
                assert api("security/status")["projects"] == ["smoke"]
                assert not api("investigations/status")["configured"]
                assert (
                    subprocess.run(
                        command, cwd=root, env=environment, timeout=120, check=False
                    ).returncode
                    == 0
                )
                assert json.loads((user / "instance.json").read_text()) == info
                html = request("/_desktop/open?ticket=" + info["token"]).decode()
                assert "/_desktop/bridge.js" in html
                assert "AppMonitor" in html
                assert any(cookie.name == "appmonitor_desktop" for cookie in jar)
                assert b"__APPMONITOR_DESKTOP__" in request("/_desktop/bridge.js")
                assert b"<html" in request("/reports").lower()
                for asset in re.findall(r'(?:src|href)="(/assets/[^\"]+)"', html):
                    assert len(request(asset)) > 0
                try:
                    request("/api/not-a-real-route")
                    raise AssertionError("Unknown API incorrectly returned SPA HTML")
                except urllib.error.HTTPError as exc:
                    assert exc.code == 404
                if iteration:
                    assert api(f"security/audits/{saved_audit}")["gate"]["status"] == "incomplete"
                    assert (
                        api("desktop/preferences")["appmonitor.displayName"] == "Smoke verification"
                    )
                    assert (
                        hashlib.sha256(
                            request("/api/reports/" + saved_report[0] + "/pdf")
                        ).hexdigest()
                        == saved_report[1]
                    )
                else:
                    assert api("desktop/preferences")["appmonitor.displayName"] == "Legacy operator"
                    audited = api("security/audits", {"project": "smoke", "authorized": True})
                    saved_audit = audited["id"]

                    def audit_finished():
                        row = api(f"security/audits/{saved_audit}")
                        return row if row["status"] not in {"queued", "running"} else None

                    audited = wait(audit_finished)
                    assert audited["status"] == "completed"
                    assert audited["gate"]["status"] == "incomplete"
                    assert audited["ai"]["status"] == "disabled"
                    scanners = {row["scanner"]: row for row in audited["scanners"]}
                    assert scanners["bandit"]["status"] == "completed"
                    assert scanners["pip-audit"]["status"] == "unavailable"
                    assert scanners["semgrep"]["status"] == "unavailable"
                    assert any(f["vulnerability_id"] == "B307" for f in audited["findings"])
                    assert all(scanners[name]["errors"] for name in ["pip-audit", "semgrep"])
                    api(
                        "desktop/preferences",
                        {
                            "key": "appmonitor.displayName",
                            "value": "Smoke verification",
                        },
                    )
                    targets = api("processes")
                    target = next(row for row in targets if row["pid"] == health["pid"])
                    baseline = api(
                        "sessions",
                        {
                            "pid": target["pid"],
                            "process_create_time": target["create_time"],
                            "sample_interval_seconds": 0.2,
                        },
                    )
                    wait(
                        lambda baseline=baseline: (
                            len(api(f"sessions/{baseline['id']}/metrics")["items"]) >= 60
                        )
                    )
                    api(f"sessions/{baseline['id']}/stop", {})
                    websocket_sample(origin, baseline["id"])
                    wait(
                        lambda baseline=baseline: (
                            api(f"sessions/{baseline['id']}/analytics")["status"] == "complete"
                        )
                    )
                    api(
                        "analytics/models/process/train",
                        {"session_ids": [baseline["id"]], "confirm_normal": True},
                    )
                    wait(lambda: api("analytics/models/process")["ready"])
                    sessions = [
                        (
                            "process",
                            "sessions",
                            api(
                                "sessions",
                                {
                                    "pid": target["pid"],
                                    "process_create_time": target["create_time"],
                                    "sample_interval_seconds": 0.2,
                                },
                            ),
                        )
                    ]
                    sessions.append(
                        (
                            "system",
                            "system/sessions",
                            api("system/sessions", {"sample_interval_seconds": 0.2}),
                        )
                    )
                    for mode, prefix, session in sessions:
                        wait(
                            lambda prefix=prefix, session=session: (
                                len(api(f"{prefix}/{session['id']}/metrics")["items"]) >= 10
                            )
                        )
                        api(f"{prefix}/{session['id']}/stop", {})
                        wait(
                            lambda prefix=prefix, session=session: (
                                api(f"{prefix}/{session['id']}/analytics")["status"] == "complete"
                            )
                        )
                        report = api(
                            "reports",
                            {
                                "mode": mode,
                                "session_id": session["id"],
                                "use_ai": False,
                            },
                        )
                        wait(
                            lambda report=report: (
                                api("reports/" + report["id"])["status"] == "completed"
                            )
                        )
                        pdf, csv = (
                            request("/api/reports/" + report["id"] + "/pdf"),
                            request("/api/reports/" + report["id"] + "/csv"),
                        )
                        assert pdf.startswith(b"%PDF") and len(csv) > 100
                        if mode == "process":
                            assert (
                                api(f"sessions/{session['id']}/analytics")["ml_status"]["inference"]
                                == "complete"
                            )
                            saved_report = report["id"], hashlib.sha256(pdf).hexdigest()
                assert (
                    subprocess.run(
                        [*command, "--stop"],
                        cwd=root,
                        env=environment,
                        timeout=120,
                        check=False,
                    ).returncode
                    == 0
                )
                owner.wait(timeout=120)
                assert owner.returncode == 0
                assert not (user / "instance.json").exists()
                assert (user / "data" / "appmonitor.db").is_file()
                assert (user / "logs" / "desktop.log").is_file()
                assert (user / "settings.json").read_bytes() == settings
                assert (
                    json.loads((user / "preferences.json").read_text())["appmonitor.theme"]
                    == "light"
                )
            scanner = subprocess.run(
                [
                    str(executable),
                    "--bandit-worker",
                    "-r",
                    str(source),
                    "-f",
                    "json",
                    "-q",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                check=False,
                timeout=120,
            )
            assert scanner.returncode == 1
            assert json.loads(scanner.stdout)["results"], "Bundled Bandit did not find eval"
            print(
                f"PASS: v{release}, binary startup, localhost/fallback, duplicate guard, "
                "production SPA/assets, "
                "no-key monitoring, real baseline/inference, both-mode PDF/CSV, "
                "preference/history persistence, immutable restart artifacts, "
                "DevSecOps missing-scanner gate/history, scanner worker and graceful CLI shutdown."
            )
        finally:
            blocker.close()
            if owner and owner.poll() is None:
                owner.terminate()
                owner.wait(timeout=120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable", type=Path, required=True)
    run(parser.parse_args().executable.resolve())
