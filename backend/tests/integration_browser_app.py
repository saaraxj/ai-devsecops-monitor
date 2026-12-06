"""Test-only reasoning injection; real measurements, tools, approvals and reports."""

import atexit
import tempfile
from pathlib import Path

from agent_browser_app import BrowserTestProvider
from pydantic import SecretStr

from app.agents.config import AgentConfig
from app.main import create_app
from app.reporting.config import ReportConfig

owned = tempfile.TemporaryDirectory(prefix="appmonitor-browser-integration-")
atexit.register(owned.cleanup)
root = Path(owned.name)
(root / "application.log").write_text(
    "controlled-demo-error: handled demonstration event\n", encoding="utf-8"
)
source = root / "source"
source.mkdir()
(source / "example.py").write_text("value = eval(input())\n", encoding="utf-8")


class IntegrationProvider(BrowserTestProvider):
    async def select(self, state):
        if state["round"] == 0:
            return {
                "calls": [{"name": "read_authorized_log", "args": {"source": "demo"}}],
                "summary": "Test reasoning selects an actual authorized log",
            }
        if state["round"] == 1:
            assert any("controlled-demo-error" in str(item) for item in state["evidence"])
            return {
                "calls": [
                    {"name": "run_security_scan", "args": {"project": "demo", "scanner": "bandit"}}
                ],
                "summary": "Returned log evidence leads to a real source scan",
            }
        assert any(item.get("finding_count", 0) > 0 for item in state["evidence"])
        return {"calls": [], "summary": "Real diagnostic results received"}


app = create_app(
    agent_config=AgentConfig(
        api_key=SecretStr("test-only-integration"),
        log_sources={"demo": root / "application.log"},
        scan_roots={"demo": source},
    ),
    agent_provider_factory=IntegrationProvider,
    report_config=ReportConfig(automatic=True, use_ai=True, investigation_wait_seconds=10),
)
