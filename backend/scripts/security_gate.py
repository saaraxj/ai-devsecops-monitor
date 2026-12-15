"""CI/manual read-only audit. Exit 0 passed, 1 failed, 2 incomplete."""

import argparse
import json
import tempfile
from pathlib import Path

from pydantic import SecretStr

from app.agents.config import AgentConfig
from app.agents.files import checked_path, read_bounded
from app.security.normalize import deterministic_advice
from app.security.policy import SCANNERS, collect_findings, security_gate
from app.security.runner import AuditRunner, snapshot_project


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument(
        "--authorized",
        required=True,
        action="store_true",
        help="Explicitly authorize this project directory",
    )
    parser.add_argument(
        "--python-lock",
        type=Path,
        help="Explicitly authorized flat pinned CI inventory; no resolution/installation",
    )
    parser.add_argument("--pip-audit-executable")
    parser.add_argument("--semgrep-executable")
    parser.add_argument("--threshold", choices=["low", "medium", "high", "critical"])
    parser.add_argument(
        "--output", type=Path, help="Create a new JSON artifact; never overwrite an existing file"
    )
    args = parser.parse_args(argv)
    config = AgentConfig.from_env().model_copy(update={"api_key": SecretStr("")})
    updates = {
        k: v
        for k, v in {
            "security_pip_audit_executable": args.pip_audit_executable,
            "semgrep_executable": args.semgrep_executable,
        }.items()
        if v
    }
    config = config.model_copy(update=updates)
    threshold = args.threshold or config.security_threshold
    try:
        if config.configuration_error:
            raise ValueError("Invalid security gate configuration")
        with tempfile.TemporaryDirectory(prefix="appmonitor-ci-audit-") as directory:
            target = Path(directory)
            coverage = snapshot_project(checked_path(args.project.absolute()), target)
            lock = None
            if args.python_lock:
                lock = "requirements-ci.lock"
                (target / lock).write_bytes(
                    read_bounded(
                        args.python_lock.absolute(), args.python_lock.absolute(), limit=2 * 1024**2
                    )
                )
            runner = AuditRunner(target, coverage, config, lock)
            results = [runner.run(scanner) for scanner in SCANNERS]
            findings = collect_findings(results)
            findings = [{**f, "manual_recommendation": deterministic_advice(f)} for f in findings]
            result = {
                "gate": security_gate(findings, results, threshold),
                "findings": findings,
                "scanners": [{k: v for k, v in s.items() if k != "findings"} for s in results],
                "coverage": {
                    "source_files": len(coverage["files"]),
                    "manifests": coverage["manifests"],
                    "python_inventory": "explicit resolved CI inventory" if lock else None,
                    "partial": bool(coverage["skipped"]),
                    "scope_exclusions": coverage.get("scope_exclusions", []),
                },
            }
    except (OSError, ValueError):
        result = {
            "gate": {"status": "incomplete", "threshold": threshold},
            "error": "Audit target/inventory unavailable or unauthorized",
            "findings": [],
            "scanners": [],
        }
    encoded = json.dumps(result, indent=2)
    print(encoded)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(encoded + "\n")
    return {"passed": 0, "failed": 1, "incomplete": 2}[result["gate"]["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
