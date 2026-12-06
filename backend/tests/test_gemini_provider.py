import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from google.genai.errors import ClientError
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import SecretStr

from app.agents.conclusion_schema import provider_conclusion_schema
from app.agents.config import AgentConfig
from app.agents.diagnose_gemini import main
from app.agents.diagnostics import GeminiFailure, failure_for
from app.agents.provider import GeminiProvider, gemini_tools
from app.agents.redaction import Redactor
from app.agents.schemas import Conclusion
from app.agents.tools import ToolRegistry
from app.main import create_app

KEY = "unit-test-not-a-real-api-key"
PRIVATE = "private-evidence-marker"


@pytest.fixture
def config():
    return AgentConfig(api_key=SecretStr(KEY))


def state():
    return {
        "context": {"mode": "process", "session_id": "capture"},
        "capabilities": {},
        "evidence": [],
        "round": 0,
        "limits": {"rounds": 4, "tool_calls": 8},
    }


class Replies:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.messages = []

    async def ainvoke(self, messages):
        self.messages.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_wire_declarations_and_explicit_developer_backend(config, monkeypatch):
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    registry = ToolRegistry(None, config)
    original = registry.definitions()
    tools = gemini_tools(original)
    assert "parameters" not in tools[0]["function"]
    assert original[0]["function"]["parameters"]["properties"] == {}
    assert tools[-2]["function"]["parameters"]["properties"]["scanner"]["enum"] == [
        "bandit",
        "semgrep",
    ]
    provider = GeminiProvider(config, registry)
    assert not provider.client._use_vertexai
    request = provider.client._prepare_request(
        provider.messages(state()), tools=tools, tool_choice="auto"
    )
    declarations = request["config"].tools[0].function_declarations
    assert len(declarations) == len(original)
    assert declarations[0].parameters is None
    log = next(item for item in declarations if item.name == "read_authorized_log")
    assert set(log.parameters.properties) == {"source", "lines"}


def test_native_tool_continuation_keeps_original_message_signature_and_result(config):
    provider = GeminiProvider(config, ToolRegistry(None, config))
    response = AIMessage(
        content="",
        tool_calls=[{"name": "get_session_metrics", "args": {}, "id": "call-1"}],
        additional_kwargs={
            "__gemini_function_call_thought_signatures__": {"call-1": "c2lnbmF0dXJl"}
        },
    )
    provider.selector = Replies(response, AIMessage(content="Available evidence is sufficient."))

    async def exercise():
        selected = await provider.select(state())
        provider.record_tool_result(
            selected["calls"][0], {"status": "completed", "sample_count": 3, "password": KEY}
        )
        await provider.select(state())

    asyncio.run(exercise())
    sent = provider.selector.messages[1]
    assert sent[2] is response
    assert isinstance(sent[3], ToolMessage)
    assert sent[3].tool_call_id == "call-1" and sent[3].name == "get_session_metrics"
    assert json.loads(sent[3].content)["sample_count"] == 3
    assert KEY not in sent[3].content
    # Exercise the installed integration's actual conversion without a provider call.
    request = provider.client._prepare_request(
        sent, tools=gemini_tools(ToolRegistry(None, config).definitions())
    )
    parts = [part for content in request["contents"] for part in content.parts]
    assert any(part.thought_signature == b"signature" for part in parts)
    assert any(part.function_response is not None for part in parts)


def test_pending_parallel_calls_require_matching_results_before_continuation(config):
    provider = GeminiProvider(config, ToolRegistry(None, config))
    response = AIMessage(
        content="",
        tool_calls=[
            {"name": "inspect_process", "args": {}, "id": "one"},
            {"name": "get_session_metrics", "args": {}, "id": "two"},
        ],
    )
    provider.selector = Replies(response, AIMessage(content="Done"))

    async def exercise():
        calls = (await provider.select(state()))["calls"]
        provider.record_tool_result(calls[0], {"status": "unavailable", "error": "process_exited"})
        with pytest.raises(GeminiFailure) as error:
            await provider.select(state())
        assert error.value.metadata["stage"] == "tool_response_continuation"
        provider.record_tool_result(
            calls[1], {"status": "denied", "error": "tool_budget_exhausted"}
        )
        await provider.select(state())

    asyncio.run(exercise())
    assert not provider.pending


@pytest.mark.parametrize("kind", ["truncated", "refusal", "parse", "empty", "malformed"])
def test_structured_response_failures_are_classified_without_payloads(config, kind):
    provider = GeminiProvider(config, ToolRegistry(None, config))
    raw = AIMessage(content="{}")
    error = None
    if kind == "truncated":
        raw = AIMessage(content="partial", response_metadata={"finish_reason": "MAX_TOKENS"})
    elif kind == "refusal":
        raw = AIMessage(content="", response_metadata={"finish_reason": "SAFETY"})
    elif kind == "empty":
        raw = AIMessage(content="")
    elif kind == "malformed":
        raw = AIMessage(content="", response_metadata={"finish_reason": "MALFORMED_FUNCTION_CALL"})
    else:
        error = ValueError(f"{KEY} {PRIVATE}")
    provider.writer = Replies({"raw": raw, "parsed": Conclusion(), "parsing_error": error})
    with pytest.raises(GeminiFailure) as caught:
        asyncio.run(provider.conclude(state()))
    metadata = caught.value.metadata
    assert metadata["stage"] == "structured_output_parse"
    assert metadata["kind"] == {
        "parse": "invalid_response",
        "empty": "empty_response",
        "malformed": "invalid_response",
    }.get(kind, kind)
    assert KEY not in str(caught.value) and PRIVATE not in str(caught.value)


def test_json_mode_is_explicit_and_validated(config, monkeypatch):
    options = {}

    class Chat:
        def __init__(self, **kwargs):
            options["client"] = kwargs

        def bind_tools(self, tools, **kwargs):
            options["tool_choice"] = kwargs
            return Replies()

        def with_structured_output(self, schema, **kwargs):
            options["structured"] = kwargs
            assert schema == provider_conclusion_schema()
            return Replies(
                {"raw": AIMessage(content="{}"), "parsed": Conclusion(), "parsing_error": None}
            )

    monkeypatch.setattr("app.agents.provider.ChatGoogleGenerativeAI", Chat)
    provider = GeminiProvider(config, ToolRegistry(None, config))
    assert isinstance(asyncio.run(provider.conclude(state())), Conclusion)
    assert options["structured"] == {"method": "json_schema", "include_raw": True}
    assert options["client"]["vertexai"] is False
    assert "thinking_budget" not in options["client"]
    assert options["client"]["max_output_tokens"] == 8192
    assert options["tool_choice"] == {"tool_choice": "auto"}


@pytest.mark.parametrize(
    "code,kind",
    [
        (400, "invalid_request"),
        (401, "authentication"),
        (403, "authentication"),
        (404, "model_unavailable"),
        (429, "quota"),
        (503, "provider_unavailable"),
    ],
)
def test_wrapped_provider_codes_survive_without_exception_text(config, code, kind):
    underlying = ClientError(code, {"error": {"code": code, "message": f"{KEY} {PRIVATE}"}})
    wrapped = RuntimeError(f"sdk wrapper {KEY} {PRIVATE}")
    wrapped.__cause__ = underlying
    result = failure_for(wrapped, "native_function_call", config.model, Redactor([KEY]))
    assert result.metadata["provider_code"] == code
    assert result.metadata["kind"] == kind
    assert result.metadata["exception_type"] == "RuntimeError"
    assert KEY not in str(result) and PRIVATE not in str(result)


def test_api_failure_logs_stage_model_code_and_versions_but_no_secrets(settings, config, caplog):
    from test_agents import seed, wait

    class Broken:
        def __init__(self, config, registry):
            pass

        async def select(self, state):
            try:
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
            except ClientError as exc:
                raise RuntimeError(f"sdk wrapper {PRIVATE}") from exc

    with TestClient(create_app(settings, config, Broken)) as client:
        seed(client.app.state.investigations.database)
        identifier = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()["id"]
        result = wait(client, identifier)
        assert result["status"] == "failed"
        assert "native_function_call" in result["error"] and "provider=400" in result["error"]
        logs = [
            record.message for record in caplog.records if "Gemini diagnostic:" in record.message
        ]
        diagnostic = json.loads(logs[0].split("Gemini diagnostic: ", 1)[1])
        assert diagnostic["model"] == "gemini-3.5-flash-lite"
        assert diagnostic["provider_code"] == 400
        assert diagnostic["stage"] == "native_function_call"
        assert "google-genai" in diagnostic["sdk_versions"]
        assert KEY not in caplog.text and PRIVATE not in caplog.text
        assert KEY not in json.dumps(result) and PRIVATE not in json.dumps(result)


def test_langgraph_closes_skipped_calls_and_preserves_backend_budget(settings, config):
    from test_agents import seed, wait

    providers = []

    class Writer:
        async def ainvoke(self, messages):
            packet = json.loads(messages[1].content)
            reference = packet["evidence"][0]["evidence_id"]
            return {
                "raw": AIMessage(content="{}"),
                "parsed": Conclusion(
                    observations=[
                        {"text": "Stored capture evidence exists.", "evidence_ids": [reference]}
                    ]
                ),
                "parsing_error": None,
            }

    def factory(config, registry):
        provider = GeminiProvider(config, registry)
        provider.selector = Replies(
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "verify_session_integrity", "args": {}, "id": "one"},
                    {"name": "get_session_metrics", "args": {}, "id": "two"},
                ],
            )
        )
        provider.writer = Writer()
        providers.append(provider)
        return provider

    config = config.model_copy(update={"max_tool_calls": 4})
    with TestClient(create_app(settings, config, factory)) as client:
        seed(client.app.state.investigations.database)
        identifier = client.post(
            "/api/investigations", json={"mode": "process", "session_id": "capture"}
        ).json()["id"]
        assert wait(client, identifier)["status"] == "completed"
        assert client.get(f"/api/investigations/{identifier}/tools").json()["total"] == 4
        replies = [message for message in providers[0].history if isinstance(message, ToolMessage)]
        assert len(replies) == 2
        assert json.loads(replies[1].content)["error"] == "tool_budget_exhausted"
        assert not providers[0].pending


def test_diagnostic_versions_and_missing_key_do_not_claim_live_success(monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main(["--versions-only"]) == 0
    assert json.loads(capsys.readouterr().out)["live_requests_requested"] is False
    assert main(["--env-file", "nonexistent-diagnostic-env"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "unavailable"


def test_native_diagnostic_preserves_call_content_signature_and_response_id(config):
    from google.genai import types

    from app.agents.diagnose_gemini import NativeProbes

    probe = NativeProbes(config)
    content = types.Content(
        role="model",
        parts=[
            types.Part(
                function_call=types.FunctionCall(name="diagnostic_utc", args={}, id="native-1"),
                thought_signature=b"opaque-signature",
            )
        ],
    )
    responses = [
        types.GenerateContentResponse(candidates=[types.Candidate(content=content)]),
        types.GenerateContentResponse(
            candidates=[
                types.Candidate(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_text(text="Clock observation received")],
                    )
                )
            ]
        ),
    ]
    requests = []

    def generate(contents, **options):
        requests.append(contents)
        return responses.pop(0)

    probe.generate = generate
    try:
        probe.tool_call()
        probe.continuation()
    finally:
        probe.client.close()
    assert requests[1][1].parts[0].thought_signature == b"opaque-signature"
    assert requests[1][1] is probe.called[0]
    reply = requests[1][2].parts[0].function_response
    assert reply.id == "native-1" and reply.name == "diagnostic_utc"
    assert reply.response["status"] == "completed" and reply.response["utc"]


def test_diagnostic_reports_each_stage_and_sanitizes_failures(config, monkeypatch):
    from app.agents.diagnose_gemini import run

    class Probes:
        def __init__(self, config):
            self.client = self
            self.called = []

        def text(self):
            raise ClientError(429, {"error": {"code": 429, "message": f"{KEY} {PRIVATE}"}})

        def tool_call(self):
            self.called.append("tools")

        def continuation(self):
            self.called.append("continuation")

        def structured(self):
            self.called.append("structured")

        def close(self):
            pass

    async def adapter(config):
        return None

    monkeypatch.setattr("app.agents.diagnose_gemini.NativeProbes", Probes)
    monkeypatch.setattr("app.agents.diagnose_gemini.adapter_probe", adapter)
    lines = []
    assert asyncio.run(run(config, "all", lines.append)) == 1
    records = [json.loads(line) for line in lines]
    assert records[1]["diagnostic"]["provider_code"] == 429
    assert [record["stage"] for record in records[1:]] == [
        "text",
        "tools",
        "continuation",
        "structured",
        "adapter",
    ]
    assert all(record["status"] == "passed" for record in records[2:])
    assert KEY not in "\n".join(lines) and PRIVATE not in "\n".join(lines)
