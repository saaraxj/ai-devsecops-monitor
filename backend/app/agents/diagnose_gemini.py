"""Standalone live capability checks; no FastAPI, SQLite or monitoring data required."""

import argparse
import asyncio
import json
import time
from datetime import UTC, datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.agents.config import AgentConfig
from app.agents.diagnostics import GeminiResponseError, failure_for, sdk_versions
from app.agents.provider import GeminiProvider, gemini_tools
from app.agents.redaction import Redactor
from app.agents.schemas import Conclusion, EmptyArguments
from app.agents.tools import ToolRegistry

CLOCK = {
    "type": "function",
    "function": {
        "name": "diagnostic_utc",
        "description": "Read the actual current UTC clock for this diagnostic only.",
    },
}


class ClockRegistry:
    @staticmethod
    def definitions():
        return [CLOCK]


def clock_result(call):
    if call["name"] != "diagnostic_utc":
        raise GeminiResponseError("invalid_response")
    EmptyArguments.model_validate(call["args"])
    return {"status": "completed", "utc": datetime.now(UTC).isoformat()}


class NativeProbes:
    def __init__(self, config):
        self.config = config
        self.client = genai.Client(
            api_key=config.api_key.get_secret_value(),
            vertexai=False,
            http_options=types.HttpOptions(
                timeout=int(config.ai_timeout_seconds * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        definitions = gemini_tools(ToolRegistry(None, config).definitions()) + [CLOCK]
        self.tools = [types.Tool(function_declarations=[item["function"] for item in definitions])]
        self.request = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Call diagnostic_utc once. Read UTC; do not guess.")],
        )
        self.called = None

    def generate(self, contents, **options):
        return self.client.models.generate_content(
            model=self.config.model,
            contents=contents,
            config=types.GenerateContentConfig(
                max_output_tokens=self.config.ai_max_output_tokens,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                **options,
            ),
        )

    @staticmethod
    def content(response):
        if not response.candidates or response.candidates[0].content is None:
            raise GeminiResponseError("empty_response")
        reason = str(response.candidates[0].finish_reason).upper()
        if "MAX_TOKENS" in reason:
            raise GeminiResponseError("truncated")
        if any(value in reason for value in ("SAFETY", "BLOCKLIST", "PROHIBITED")):
            raise GeminiResponseError("refusal")
        return response.candidates[0].content

    def text(self):
        response = self.generate("Reply with the single word Hello.")
        self.content(response)
        if not response.text or not response.text.strip():
            raise GeminiResponseError("empty_response")

    def tool_call(self):
        response = self.generate(
            [self.request],
            tools=self.tools,
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY", allowed_function_names=["diagnostic_utc"]
                )
            ),
        )
        content = self.content(response)
        calls = [part.function_call for part in content.parts if part.function_call]
        if len(calls) != 1:
            raise GeminiResponseError("invalid_response")
        clock_result({"name": calls[0].name, "args": calls[0].args or {}})
        self.called = (content, calls[0])

    def continuation(self):
        if self.called is None:
            self.tool_call()
        content, call = self.called
        result = clock_result({"name": call.name, "args": call.args or {}})
        arguments = {"name": call.name, "response": result}
        if call.id:
            arguments["id"] = call.id
        reply = types.Content(
            role="user",
            parts=[types.Part(function_response=types.FunctionResponse(**arguments))],
        )
        response = self.generate(
            [self.request, content, reply],
            tools=self.tools,
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="NONE")
            ),
        )
        self.content(response)
        if not response.text or not response.text.strip():
            raise GeminiResponseError("empty_response")

    def structured(self):
        response = self.generate(
            "No monitoring capture is supplied. Return empty claims, explicitly state "
            "this missing evidence in uncertainties, and propose no action.",
            response_mime_type="application/json",
            response_json_schema=Conclusion.model_json_schema(),
        )
        self.content(response)
        Conclusion.model_validate_json(response.text or "")


async def adapter_probe(config):
    """Exercise the actual production adapter using only a real read-only clock."""
    provider = GeminiProvider(config, ClockRegistry())
    state = {
        "context": {"mode": "system", "session_id": "standalone-clock-diagnostic"},
        "capabilities": {"tools": ["diagnostic_utc"]},
        "evidence": [],
        "round": 0,
        "limits": {"rounds": 2, "tool_calls": 2},
    }
    # Force a function only for this capability probe; production remains AUTO.
    provider.selector = provider.client.bind_tools(
        gemini_tools(ClockRegistry.definitions()), tool_choice="diagnostic_utc"
    )
    for index in range(2):
        state["round"] = index
        decision = await provider.select(state)
        for call in decision["calls"]:
            result = clock_result(call)
            evidence = {"evidence_id": f"tool:{call['id']}", "tool": call["name"], **result}
            state["evidence"].append(evidence)
            provider.record_tool_result(call, evidence)
        provider.selector = provider.client.bind_tools(
            gemini_tools(ClockRegistry.definitions()), tool_choice="auto"
        )
    await provider.conclude(state)


async def run(config, stage, emit=print):
    redactor = Redactor([config.api_key.get_secret_value()])
    model = redactor.text(config.model)
    emit(
        json.dumps(
            {
                "model": model,
                "sdk_versions": sdk_versions(),
                "live_requests_requested": True,
            }
        )
    )
    native = None
    try:
        native = NativeProbes(config)
        probes = {
            "text": ("basic_text", native.text),
            "tools": ("native_function_call", native.tool_call),
            "continuation": ("tool_response_continuation", native.continuation),
            "structured": ("structured_output", native.structured),
        }
        failures = 0
        names = [*probes, "adapter"] if stage == "all" else [stage]
        for name in names:
            started = time.monotonic()
            phase = probes[name][0] if name in probes else "native_function_call"
            try:
                timeout = config.ai_timeout_seconds * (5 if name == "adapter" else 2)
                async with asyncio.timeout(timeout):
                    if name == "adapter":
                        await adapter_probe(config)
                    else:
                        await asyncio.to_thread(probes[name][1])
                result = {"stage": name, "status": "passed"}
            except Exception as exc:
                failures += 1
                failure = failure_for(exc, phase, config.model, redactor)
                result = {
                    "stage": name,
                    "status": "failed",
                    "diagnostic": failure.metadata,
                    "error": failure.public_message,
                }
            result["elapsed_seconds"] = round(time.monotonic() - started, 3)
            emit(json.dumps(result))
        return 1 if failures else 0
    except Exception as exc:
        failure = failure_for(exc, "initialization", config.model, redactor)
        emit(
            json.dumps(
                {
                    "status": "failed",
                    "diagnostic": failure.metadata,
                    "error": failure.public_message,
                }
            )
        )
        return 1
    finally:
        if native:
            try:
                native.client.close()
            except Exception as exc:
                failure = failure_for(exc, "initialization", config.model, redactor)
                emit(json.dumps({"status": "cleanup_failed", "diagnostic": failure.metadata}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--model")
    parser.add_argument(
        "--stage",
        choices=["all", "text", "tools", "continuation", "structured", "adapter"],
        default="all",
    )
    parser.add_argument("--versions-only", action="store_true")
    args = parser.parse_args(argv)
    if args.versions_only:
        print(json.dumps({"sdk_versions": sdk_versions(), "live_requests_requested": False}))
        return 0
    load_dotenv(args.env_file, override=False)
    config = AgentConfig.from_env()
    if args.model:
        config = config.model_copy(update={"model": args.model})
    if config.configuration_error or not config.api_key.get_secret_value():
        print(
            json.dumps(
                {
                    "status": "unavailable",
                    "live_requests_requested": False,
                    "reason": config.configuration_error or "GEMINI_API_KEY is missing",
                }
            )
        )
        return 2
    return asyncio.run(run(config, args.stage))


if __name__ == "__main__":
    raise SystemExit(main())
