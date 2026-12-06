"""Exercise the production Semgrep adapter against an owned, non-executed fixture."""

import argparse
import json
import tempfile
from pathlib import Path

from app.agents.config import AgentConfig
from app.agents.scanners import scan_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semgrep-executable", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/final-security-smoke.json"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="appmonitor-security-") as directory:
        root = Path(directory)
        (root / "sample.py").write_text("value = eval(input())\n", encoding="utf-8")
        result = scan_source(
            root,
            "semgrep",
            AgentConfig(
                semgrep_executable=str(args.semgrep_executable.resolve()),
                tool_timeout_seconds=60,
            ),
        )
    if result["status"] != "completed" or result.get("finding_count", 0) < 1:
        raise AssertionError("Semgrep did not return the expected real fixture finding")
    if not any("python-eval" in item["rule"] for item in result["findings"]):
        raise AssertionError("Expected local Semgrep rule was not executed")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
