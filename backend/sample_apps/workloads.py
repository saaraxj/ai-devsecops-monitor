"""Bounded local workloads for measured demonstrations, never synthetic telemetry."""

import argparse
import http.client
import json
import os
import tempfile
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument(
        "scenario", choices=["normal", "cpu", "memory", "threads", "network", "disk", "errors"]
    )
    result.add_argument("--seconds", type=int, choices=range(1, 121), default=30, metavar="1..120")
    result.add_argument("--warmup", type=int, choices=range(0, 61), default=10, metavar="0..60")
    result.add_argument("--mib", type=int, choices=range(1, 65), default=64, metavar="1..64")
    result.add_argument("--threads", type=int, choices=range(1, 17), default=12, metavar="1..16")
    return result


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        payload = b"x" * 65536
        self.send_response(200)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        return


def run(args):
    print(
        f"Target PID: {os.getpid()} · scenario={args.scenario} · bounded={args.seconds}s",
        flush=True,
    )
    print(f"Warmup {args.warmup}s; monitor this PID or start a system capture now.", flush=True)
    time.sleep(args.warmup)
    memory = []
    server = None
    stop_threads = threading.Event()
    workers = []
    if args.scenario == "network":
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
    try:
        if args.scenario == "threads":
            for _ in range(getattr(args, "threads", 12)):
                worker = threading.Thread(target=stop_threads.wait, daemon=True)
                worker.start()
                workers.append(worker)
        with tempfile.TemporaryDirectory(prefix="appmonitor-demo-") as directory:
            path = Path(directory) / "bounded.bin"
            started = time.monotonic()
            index = 0
            while time.monotonic() - started < args.seconds:
                tick = time.monotonic()
                if args.scenario == "cpu":
                    until = tick + 0.09
                    while time.monotonic() < until:
                        sum(i * i for i in range(1000))
                elif args.scenario == "memory":
                    if len(memory) < args.mib and index % 5 == 0:
                        memory.append(bytearray(1024**2))  # <=64 MiB, ~2 MiB/s
                elif args.scenario == "normal":
                    memory = [bytearray((2 + index % 4) * 1024**2)]
                    sum(i * i for i in range(1000))
                elif args.scenario == "network":
                    # Fixed loopback destination, one bounded request at a time.
                    connection = http.client.HTTPConnection(
                        "127.0.0.1", server.server_port, timeout=2
                    )
                    try:
                        connection.request("GET", "/")
                        connection.getresponse().read(65536)
                    finally:
                        connection.close()
                elif args.scenario == "errors":
                    try:
                        raise ValueError("controlled demonstration failure")
                    except ValueError:
                        print(
                            json.dumps(
                                {
                                    "timestamp": datetime.now(UTC).isoformat(),
                                    "scenario": "errors",
                                    "level": "ERROR",
                                    "event": "controlled_failure",
                                    "iteration": index,
                                    "message": "Handled demonstration exception; no remediation claimed",
                                }
                            ),
                            flush=True,
                        )
                elif args.scenario == "disk":
                    # Reuse one owned 1 MiB file; never touch user-selected paths.
                    with path.open("wb") as file:
                        file.write(b"d" * 1024**2)
                        file.flush()
                        os.fsync(file.fileno())
                    with path.open("rb") as file:
                        file.read(1024**2)
                index += 1
                period = (
                    0.01 if args.scenario == "network" else 0.05 if args.scenario == "disk" else 0.1
                )
                time.sleep(max(0, period - (time.monotonic() - tick)))
    finally:
        stop_threads.set()
        for worker in workers:
            worker.join(timeout=3)
        if server:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
    print("Workload complete; temporary files cleaned up. Stop capture to analyze.", flush=True)


if __name__ == "__main__":
    try:
        run(parser().parse_args())
    except KeyboardInterrupt:
        print("Stopped by user; resources cleaned up.")
