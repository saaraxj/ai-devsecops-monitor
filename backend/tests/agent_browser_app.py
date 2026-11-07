"""Browser-test entry point only: mocked reasoning, real collectors/tools/SQLite.

Production always loads app.main:app and has no mock-provider environment switch.
"""

from pydantic import SecretStr

from app.agents.config import AgentConfig
from app.main import create_app


class BrowserTestProvider:
    def __init__(self, config, registry):
        pass

    async def select(self, state):
        if state["round"] == 0:
            name = (
                "inspect_process"
                if state["context"]["mode"] == "process"
                else "verify_session_integrity"
            )
            return {
                "calls": [{"name": name, "args": {}}],
                "summary": "Test provider selects a real diagnostic",
            }
        return {"calls": [], "summary": "Test provider has received the actual diagnostic result"}

    async def conclude(self, state):
        reference = state["evidence"][0]["evidence_id"]
        return {
            "observations": [
                {
                    "text": "Stored measurements retrieved by the real tool.",
                    "evidence_ids": [reference],
                }
            ],
            "hypotheses": [
                {
                    "text": "Causation is unverified in this browser test.",
                    "evidence_ids": [reference],
                    "confidence": "low",
                }
            ],
            "recommendations": [
                {"text": "Compare a bounded follow-up capture.", "evidence_ids": [reference]}
            ],
            "uncertainties": ["Reasoning is mocked exclusively in this test entry point."],
            "proposal": {
                "action": "capture_followup",
                "arguments": {"samples": 1, "interval_seconds": 0.2},
                "reason": "Compare actual follow-up telemetry",
                "expected_impact": "One read-only sample",
                "risks": "Small measurement overhead",
            },
        }


app = create_app(
    agent_config=AgentConfig(api_key=SecretStr("browser-test-placeholder")),
    agent_provider_factory=BrowserTestProvider,
)
