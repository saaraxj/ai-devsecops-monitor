"""Measure each bounded demonstration using real psutil collectors; never inject data."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import psutil

from app.analytics.rules import RuleConfig, detect
from app.analytics.statistics import prepare, summarize
from app.monitoring.processes import open_process, read_sample
from app.monitoring.system import SystemCollector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/final-demonstrations.json"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    results = {}
    for scenario in ("normal", "cpu", "memory", "threads", "network", "disk", "errors"):
        with tempfile.TemporaryDirectory(prefix="appmonitor-demo-validation-") as owned:
            log = Path(owned) / "stdout.log"
            environment = {
                **os.environ,
                "TMPDIR": owned,
                "TEMP": owned,
                "TMP": owned,
                "PYTHONIOENCODING": "utf-8",
            }
            with log.open("wb") as output:
                child = subprocess.Popen(
                    [
                        sys.executable,
                        str(root / "sample_apps" / "workloads.py"),
                        scenario,
                        "--seconds",
                        "3",
                        "--warmup",
                        "1",
                        "--mib",
                        "8",
                        "--threads",
                        "12",
                    ],
                    cwd=root,
                    env=environment,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                )  # nosec B603 - fixed bounded repository-owned workload
                process_rows, host_rows = [], []
                started = datetime.now(UTC).isoformat()
                try:
                    process = open_process(child.pid)
                    created = process.create_time()
                    host = SystemCollector()
                    deadline = time.monotonic() + 12
                    while child.poll() is None and time.monotonic() < deadline:
                        time.sleep(0.2)
                        stamp = datetime.now(UTC).isoformat()
                        try:
                            process_rows.append(
                                {
                                    "id": len(process_rows) + 1,
                                    "timestamp": stamp,
                                    **read_sample(process, created),
                                }
                            )
                        except psutil.NoSuchProcess:
                            break
                        host_rows.append(
                            {"id": len(host_rows) + 1, "timestamp": stamp, **host.sample()}
                        )
                    child.wait(timeout=4)
                    if child.returncode != 0:
                        raise RuntimeError("A bounded demonstration did not complete successfully")
                finally:
                    if child.poll() is None:
                        child.terminate()
                        child.wait(timeout=5)
            if len(process_rows) < 2 or len(host_rows) < 2:
                raise AssertionError("Demonstration did not produce real measurements")
            source = log.read_text(encoding="utf-8")
            if "Workload complete; temporary files cleaned up." not in source:
                raise AssertionError("Workload cleanup was not reported")
            if sorted(path.name for path in Path(owned).iterdir()) != ["stdout.log"]:
                raise AssertionError("Workload left owned temporary files behind")
            session = {
                "sample_interval_seconds": 0.2,
                "started_at": started,
                "stopped_at": datetime.now(UTC).isoformat(),
                "counter_totals": host.totals,
                "counter_coverage": host.coverage,
            }
            process_prepared = prepare(process_rows, "process", 0.6)
            process_summary = summarize(process_prepared, "process", session)
            host_summary = summarize(prepare(host_rows, "system", 0.6), "system", session)
            config = RuleConfig(
                cpu_high_percent=20 if scenario == "cpu" else 80,
                cpu_sustained_seconds=0.4 if scenario == "cpu" else 5,
                memory_growth_bytes_per_second=(1 if scenario == "memory" else 64) * 1024**2,
                thread_change_count=4 if scenario == "threads" else 10,
                rate_sustained_seconds=0.2 if scenario in ("network", "disk") else 1,
                network_rate_bytes_per_second=(64 * 1024 if scenario == "network" else 10 * 1024**2),
                disk_rate_bytes_per_second=(64 * 1024 if scenario == "disk" else 20 * 1024**2),
                baseline_multiplier=1 if scenario in ("network", "disk") else 3,
            )
            findings = detect(process_prepared, "process", 0.2, config)
            host_findings = detect(prepare(host_rows, "system", 0.6), "system", 0.2, config)
            events = [json.loads(line) for line in source.splitlines() if line.startswith("{")]
            results[scenario] = {
                "label": scenario,
                "requested_active_seconds": 3,
                "warmup_seconds": 1,
                "process_samples": len(process_rows),
                "system_samples": len(host_rows),
                "process_statistics": process_summary["metrics"],
                "system_statistics": host_summary["metrics"],
                "known_system_counter_changes": host.totals,
                "coverage": host.coverage,
                "demonstration_rule_config": config.model_dump(),
                "observed_process_findings": findings,
                "observed_system_findings": host_findings,
                "structured_error_events": len(events),
                "temporary_files_cleaned": True,
            }
            if scenario == "errors" and not events:
                raise AssertionError("Structured handled errors were not observed")
            if scenario == "threads" and process_summary["metrics"]["threads"]["max"] < 5:
                raise AssertionError("The bounded thread workload was not observed")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Actual child-process and host observations; scenario labels are known inputs",
        "limits": (
            "Three-second demonstrations, not causal proof."
            " Host traffic/disk may include other workloads."
        ),
        "results": results,
    }
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                name: {
                    "samples": row["process_samples"],
                    "process_findings": len(row["observed_process_findings"]),
                    "system_findings": len(row["observed_system_findings"]),
                    "structured_errors": row["structured_error_events"],
                    "cleaned": row["temporary_files_cleaned"],
                }
                for name, row in results.items()
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
