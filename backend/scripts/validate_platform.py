"""Bounded real-server integration/performance measurement; no provider request."""

import argparse
import hashlib
import json
import os
import platform
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import httpx
import psutil


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (index - low)


def summarize(values):
    return {
        "count": len(values),
        "mean": sum(values) / len(values) if values else None,
        "p95": percentile(values, 0.95),
        "max": max(values) if values else None,
    }


def process_seconds(process):
    current = process.cpu_times()
    return current.user + current.system


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-seconds", type=int, default=60, choices=range(10, 301))
    parser.add_argument("--output-dir", type=Path, default=Path("data/final-validation"))
    args = parser.parse_args()
    directory = args.output_dir / (
        datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    )
    directory.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    latencies, children, results = {}, [], {}
    with tempfile.TemporaryDirectory(prefix="appmonitor-final-") as temporary:
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        environment = {
            **os.environ,
            "DATABASE_URL": "sqlite:///" + (Path(temporary) / "validation.db").as_posix(),
            "GEMINI_API_KEY": "",
            "REPORTS_USE_AI": "false",
            "REPORTS_AUTOMATIC": "true",
        }
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            cwd=root,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )  # nosec B603 - fixed executable/module/arguments and an OS-assigned loopback port
        backend = psutil.Process(server.pid)
        try:
            for _ in range(2):
                child = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        "import time; time.sleep(600)",
                    ],
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )  # nosec B603 - fixed, bounded owned idle target
                children.append(child)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=15, trust_env=False
            ) as client:
                deadline = time.monotonic() + 45
                while True:
                    if server.poll() is not None:
                        raise RuntimeError("Validation backend exited during startup")
                    try:
                        if client.get("/api/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Validation backend did not start")
                    time.sleep(0.2)

                def request(method, path, body=None, group=None):
                    started = time.perf_counter()
                    response = client.request(method, path, json=body)
                    latencies.setdefault(group or path, []).append(
                        (time.perf_counter() - started) * 1000
                    )
                    response.raise_for_status()
                    return response

                def phase(seconds, active=None):
                    beginning, cpu = time.monotonic(), process_seconds(backend)
                    memory, threads = [], []
                    while time.monotonic() - beginning < seconds:
                        request("GET", "/api/health", group="health")
                        if active:
                            for _mode, prefix, identifier in active:
                                request("GET", f"{prefix}/{identifier}", group="session_status")
                                request(
                                    "GET",
                                    f"{prefix}/{identifier}/metrics?limit=1",
                                    group="metrics_first_page",
                                )
                        memory.append(backend.memory_info().rss)
                        threads.append(backend.num_threads())
                        time.sleep(0.2)
                    elapsed = time.monotonic() - beginning
                    return {
                        "elapsed_seconds": elapsed,
                        "cpu_percent_of_one_logical_cpu": (process_seconds(backend) - cpu)
                        / elapsed
                        * 100,
                        "rss_bytes": summarize(memory),
                        "threads_peak": max(threads),
                    }

                baseline = phase(3)
                active = []
                for child in children:
                    process = psutil.Process(child.pid)
                    capture = request(
                        "POST",
                        "/api/sessions",
                        {
                            "pid": child.pid,
                            "process_create_time": process.create_time(),
                            "sample_interval_seconds": 0.2,
                        },
                        "start_process",
                    ).json()
                    active.append(("process", "/api/sessions", capture["id"]))
                capture = request(
                    "POST", "/api/system/sessions", {"sample_interval_seconds": 0.2}, "start_system"
                ).json()
                active.append(("system", "/api/system/sessions", capture["id"]))
                quiet_monitoring = phase(3)
                monitoring = phase(args.capture_seconds - 3, active)
                for _mode, prefix, identifier in active:
                    request("POST", f"{prefix}/{identifier}/stop", group="stop")
                pending = list(active)
                deadline = time.monotonic() + 120
                rendering_started, cpu_before = time.monotonic(), process_seconds(backend)
                rendering_memory = []
                while pending and time.monotonic() < deadline:
                    request("GET", "/api/health", group="health_during_reports")
                    rendering_memory.append(backend.memory_info().rss)
                    for mode, prefix, identifier in list(pending):
                        history = request(
                            "GET",
                            f"/api/reports?mode={mode}&session_id={identifier}",
                            group="report_history",
                        ).json()
                        if not history["items"]:
                            continue
                        report = history["items"][0]
                        if report["status"] in {"error", "interrupted"}:
                            raise RuntimeError("An automatic validation report failed")
                        if report["status"] != "completed":
                            continue
                        analysis = request(
                            "GET", f"{prefix}/{identifier}/analytics", group="analytics"
                        ).json()
                        if analysis["status"] != "complete":
                            raise AssertionError("Analytics did not complete before the report")
                        pdf = request(
                            "GET", f"/api/reports/{report['id']}/pdf", group="pdf_download"
                        )
                        export = request(
                            "GET", f"/api/reports/{report['id']}/csv", group="csv_download"
                        )
                        if not pdf.content.startswith(b"%PDF-") or len(export.content) == 0:
                            raise AssertionError("Report export was not usable")
                        started, ended = (
                            datetime.fromisoformat(report[field].replace("Z", "+00:00"))
                            for field in ("created_at", "completed_at")
                        )
                        results[identifier] = {
                            "mode": mode,
                            "sample_count": analysis["summary"]["sample_count"],
                            "sampling": analysis["summary"]["sampling"],
                            "ml_ready": analysis["ml_status"].get("ready", False),
                            "generation_seconds_including_queue": (ended - started).total_seconds(),
                            "pdf_bytes": len(pdf.content),
                            "csv_bytes": len(export.content),
                            "pdf_sha256": hashlib.sha256(pdf.content).hexdigest(),
                        }
                        pending.remove((mode, prefix, identifier))
                    time.sleep(0.1)
                if pending:
                    raise TimeoutError("Automatic reports did not finish within the bounded wait")
                elapsed = time.monotonic() - rendering_started
                manifest = {
                    "measurement": (
                        "Real Uvicorn subprocess, two owned idle Python targets"
                        " and one system capture"
                    ),
                    "platform": platform.platform(),
                    "python": platform.python_version(),
                    "logical_cpus": psutil.cpu_count(),
                    "packages": {
                        name: version(name)
                        for name in ("psutil", "fastapi", "reportlab", "matplotlib")
                    },
                    "requested_capture_seconds": args.capture_seconds,
                    "baseline": baseline,
                    "monitoring_quiet": quiet_monitoring,
                    "monitoring": monitoring,
                    "cpu_difference_percentage_points": quiet_monitoring[
                        "cpu_percent_of_one_logical_cpu"
                    ]
                    - baseline["cpu_percent_of_one_logical_cpu"],
                    "report_phase": {
                        "elapsed_seconds": elapsed,
                        "cpu_percent_of_one_logical_cpu": (process_seconds(backend) - cpu_before)
                        / elapsed
                        * 100,
                        "rss_bytes": summarize(rendering_memory),
                    },
                    "api_latency_ms": {key: summarize(values) for key, values in latencies.items()},
                    "sessions": results,
                    "limits": [
                        (
                            "Single bounded CI/local run; not a benchmark SLA"
                            " or proof of hours-long stability."
                        ),
                        (
                            "CPU is percent of one logical CPU; baseline differences"
                            " include API polling and host noise."
                        ),
                        "RSS includes Python, SDK, analytics and rendering libraries.",
                        "No Gemini request or model training in this performance run.",
                        "Windows conclusions require running the same command on Windows.",
                    ],
                }
                # Real unclean restart, preserving the same SQLite database.
                process = psutil.Process(children[0].pid)
                orphan = request(
                    "POST",
                    "/api/sessions",
                    {
                        "pid": process.pid,
                        "process_create_time": process.create_time(),
                        "sample_interval_seconds": 0.2,
                    },
                    "restart_capture",
                ).json()
                time.sleep(0.4)
                first_mode, _prefix, first_id = active[0]
                queued = request(
                    "POST",
                    "/api/reports",
                    {
                        "mode": first_mode,
                        "session_id": first_id,
                        "regenerate": True,
                        "use_ai": False,
                    },
                    "restart_report_queue",
                ).json()
                server.kill()
                server.wait(timeout=10)
                with sqlite3.connect(Path(temporary) / "validation.db") as database:
                    crashed_state = database.execute(
                        "SELECT status FROM reports WHERE id = ?", (queued["id"],)
                    ).fetchone()[0]
                restarted_at = time.monotonic()
                server = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                        "--log-level",
                        "warning",
                    ],
                    cwd=root,
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )  # nosec B603 - same fixed owned validation server
                while True:
                    try:
                        if client.get("/api/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if server.poll() is not None or time.monotonic() - restarted_at > 45:
                        raise RuntimeError("Backend did not recover after an unclean restart")
                    time.sleep(0.2)
                recovered = request(
                    "GET", "/api/sessions/" + orphan["id"], group="restart_capture_status"
                ).json()
                if recovered["state"] != "interrupted":
                    raise AssertionError("Running capture was not marked interrupted on restart")
                recovered_report = request(
                    "GET", "/api/reports/" + queued["id"], group="restart_report_status"
                ).json()
                expected = "completed" if crashed_state == "completed" else "interrupted"
                if recovered_report["status"] != expected:
                    raise AssertionError("Report recovery did not match its committed crash state")
                for identifier, value in results.items():
                    saved = request(
                        "GET",
                        f"/api/reports?mode={value['mode']}&session_id={identifier}",
                        group="restart_history",
                    ).json()["items"]
                    original = next(item for item in saved if item["version"] == 1)
                    downloaded = request(
                        "GET", f"/api/reports/{original['id']}/pdf", group="restart_pdf_download"
                    ).content
                    if hashlib.sha256(downloaded).hexdigest() != value["pdf_sha256"]:
                        raise AssertionError("Completed report changed across backend restart")
                manifest["restart"] = {
                    "startup_seconds": time.monotonic() - restarted_at,
                    "capture_status": recovered["state"],
                    "report_state_at_crash": crashed_state,
                    "report_state_after_restart": recovered_report["status"],
                    "completed_report_hashes_preserved": True,
                }
                path = directory / "performance.json"
                path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(manifest, indent=2), flush=True)
                print(f"Validation record: {path}", flush=True)
        finally:
            for child in [*children, server]:
                if child.poll() is None:
                    child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)


if __name__ == "__main__":
    main()
