import asyncio
import json
from copy import deepcopy

import pytest
from google.genai import types
from google.genai.errors import ClientError
from pydantic import SecretStr, ValidationError

from app.agents.conclusion_schema import (
    provider_conclusion_schema,
    schema_metadata,
    structured_probes,
    validate_conclusion,
)
from app.agents.config import AgentConfig
from app.agents.diagnose_gemini import NativeProbes
from app.agents.provider import GeminiProvider
from app.agents.schemas import Conclusion
from app.agents.tools import ToolRegistry

KEY = "unit-test-not-a-real-api-key"
PRIVATE = "private-evidence-marker"


def payload():
    return {
        "observations": [{"text": "Stored measurement exists.", "evidence_ids": ["tool:actual"]}],
        "hypotheses": [],
        "recommendations": [],
        "uncertainties": ["Cause is unverified."],
    }


def proposal():
    return {
        "action": "capture_followup",
        "arguments": {"samples": 1, "interval_seconds": 0.2},
        "reason": "Measure another sample.",
        "expected_impact": "Read-only measurement.",
        "risks": "Small collection overhead.",
    }


def test_wire_schema_is_inline_non_nullable_and_preserves_every_internal_field():
    wire = provider_conclusion_schema()
    features = set(schema_metadata(wire)["schema_keywords"])
    assert features <= {"type", "properties", "required", "items", "enum"}
    assert set(wire["properties"]) == set(Conclusion.model_fields)
    assert set(wire["required"]) == set(Conclusion.model_fields) - {"proposal"}
    action = wire["properties"]["proposal"]
    assert set(action["properties"]) == set(proposal())
    assert action["properties"]["action"] == {"type": "string", "enum": ["capture_followup"]}
    assert set(action["properties"]["arguments"]["properties"]) == {"samples", "interval_seconds"}
    legacy_features = set(schema_metadata(Conclusion.model_json_schema())["schema_keywords"])
    assert {"$defs", "$ref", "anyOf", "const", "default", "additionalProperties"} <= legacy_features
    assert validate_conclusion(payload()).proposal is None
    parsed = validate_conclusion({**payload(), "proposal": proposal()})
    assert parsed.proposal.arguments.samples == 1
    # Consumers cannot mutate a cached shared schema.
    wire["properties"].clear()
    assert provider_conclusion_schema()["properties"]


@pytest.mark.parametrize(
    "case",
    [
        "unknown_root",
        "unknown_claim",
        "empty_evidence",
        "long_claim",
        "too_many_claims",
        "invalid_confidence",
        "unsafe_action",
        "samples_out_of_bounds",
        "interval_out_of_bounds",
        "unknown_action_argument",
        "long_reason",
    ],
)
def test_wire_simplification_does_not_relax_backend_validation(case):
    value = payload()
    if case == "unknown_root":
        value["execute"] = "unapproved"
    elif case == "unknown_claim":
        value["observations"][0]["extra"] = "unapproved"
    elif case == "empty_evidence":
        value["observations"][0]["evidence_ids"] = []
    elif case == "long_claim":
        value["observations"][0]["text"] = "x" * 2001
    elif case == "too_many_claims":
        value["observations"] *= 13
    elif case == "invalid_confidence":
        value["hypotheses"] = [
            {"text": "Possible cause.", "evidence_ids": ["tool:actual"], "confidence": "certain"}
        ]
    else:
        value["proposal"] = proposal()
        if case == "unsafe_action":
            value["proposal"]["action"] = "terminate_process"
        elif case == "samples_out_of_bounds":
            value["proposal"]["arguments"]["samples"] = 6
        elif case == "interval_out_of_bounds":
            value["proposal"]["arguments"]["interval_seconds"] = 0.1
        elif case == "unknown_action_argument":
            value["proposal"]["arguments"]["pid"] = 100
        elif case == "long_reason":
            value["proposal"]["reason"] = "x" * 1001
    with pytest.raises(ValidationError):
        validate_conclusion(value)


def test_both_sdk_paths_use_only_the_shared_compatible_response_schema():
    config = AgentConfig(api_key=SecretStr(KEY))
    provider = GeminiProvider(config, ToolRegistry(None, config))
    wire = provider_conclusion_schema()
    request = provider.client._prepare_request(
        provider.messages(
            {
                "context": {"mode": "system", "session_id": "capture"},
                "capabilities": {},
                "evidence": [],
                "round": 0,
                "limits": {},
            }
        ),
        response_json_schema=wire,
        response_mime_type="application/json",
    )
    assert request["config"].response_json_schema == wire
    assert request["config"].response_schema is None
    assert request["config"].tools is None
    assert request["config"].tool_config is None
    native = NativeProbes(config)
    captured = []

    def generate(contents, **options):
        captured.append(options)
        return types.GenerateContentResponse(
            candidates=[
                types.Candidate(
                    content=types.Content(
                        role="model", parts=[types.Part.from_text(text=json.dumps(payload()))]
                    )
                )
            ]
        )

    native.generate = generate
    try:
        native.structured()
    finally:
        native.client.close()
    assert captured == [{"response_mime_type": "application/json", "response_json_schema": wire}]


def test_incremental_probes_isolate_components_then_compare_single_features():
    probes = structured_probes()
    names = list(probes)
    assert names[:6] == [
        "minimal",
        "observations",
        "hypotheses",
        "recommendations",
        "uncertainties",
        "production",
    ]
    assert probes["production"] == provider_conclusion_schema()
    assert set(probes["minimal"]["properties"]) == {"summary"}
    previous = set()
    for name in names[1:6]:
        current = set(probes[name]["properties"])
        assert len(current - previous) == 1
        previous = current
    assert set(probes["legacy_full"]) == set(Conclusion.model_json_schema())
    for name, keyword in [
        ("closed_objects", "additionalProperties"),
        ("nullable_proposal", "anyOf"),
        ("references", "$ref"),
        ("const_action", "const"),
    ]:
        assert keyword in schema_metadata(probes[name])["schema_keywords"]
    for keyword in ("minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"):
        features = set(schema_metadata(probes["constraint_" + keyword])["schema_keywords"])
        assert features - set(schema_metadata(probes["production"])["schema_keywords"]) == {keyword}


def test_probe_runner_continues_after_provider_error_without_exposing_payloads():
    from app.agents.diagnose_gemini import run_schema_probes
    from app.agents.redaction import Redactor

    config = AgentConfig(api_key=SecretStr(KEY))

    class Probe:
        def __init__(self):
            self.seen = []

        def schema_probe(self, schema):
            self.seen.append(deepcopy(schema))
            if "additionalProperties" in schema:
                raise ClientError(
                    400,
                    {
                        "error": {
                            "code": 400,
                            "status": "INVALID_ARGUMENT",
                            "message": f"{KEY} {PRIVATE}",
                        }
                    },
                )
            return payload()

    native = Probe()
    lines = []
    assert asyncio.run(run_schema_probes(native, config, "all", Redactor([KEY]), lines.append)) == 1
    records = [json.loads(line) for line in lines]
    assert len(native.seen) == len(structured_probes())
    assert next(item for item in records if item.get("probe") == "production")["status"] == "passed"
    assert records[-1]["first_failed_probe"] == "closed_objects"
    assert "legacy_full" in records[-1]["failed_probes"]
    assert KEY not in "\n".join(lines) and PRIVATE not in "\n".join(lines)
