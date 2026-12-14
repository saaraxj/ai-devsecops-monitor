"""Test-only authorized project. Real Bandit, explicit unavailable optional tools."""

import atexit
import json
import os
import tempfile
from pathlib import Path

from app.agents.config import AgentConfig
from app.main import create_app

owned = tempfile.TemporaryDirectory(prefix="appmonitor-security-browser-")
atexit.register(owned.cleanup)
root = Path(owned.name)
(root / "unsafe.py").write_text(
    "import subprocess\nsubprocess.run(input(), shell=True)\n", encoding="utf-8"
)
manifest = Path(os.environ.get("M9_TEST_TARGET_MANIFEST", "data/m9-test-target.json"))
manifest.parent.mkdir(parents=True, exist_ok=True)
manifest.write_text(json.dumps({"project": str(root)}), encoding="utf-8")
app = create_app(
    agent_config=AgentConfig(
        scan_roots={"controlled": root}, semgrep_executable=str(root / "missing-semgrep")
    )
)
