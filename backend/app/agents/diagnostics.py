"""Allowlisted failure metadata; never log exception text, payloads or tracebacks."""

import json
import logging
import re
from importlib.metadata import PackageNotFoundError, version

logger = logging.getLogger(__name__)

PACKAGES = ("google-genai", "langchain-google-genai", "langchain-core", "langgraph")
STAGES = {
    "initialization",
    "collecting_evidence",
    "native_function_call",
    "tool_response_continuation",
    "tool_response_handling",
    "tool_selection_validation",
    "structured_output",
    "structured_output_parse",
    "evidence_validation",
    "executing_tools",
    "verifying",
    "workflow",
    "basic_text",
    "native_tool_schema",
}
STATUSES = {
    "INVALID_ARGUMENT",
    "UNAUTHENTICATED",
    "PERMISSION_DENIED",
    "NOT_FOUND",
    "RESOURCE_EXHAUSTED",
    "UNAVAILABLE",
    "INTERNAL",
    "DEADLINE_EXCEEDED",
    "FAILED_PRECONDITION",
    "UNKNOWN",
}
HINTS = {
    "authentication": "Check the backend key and this model's project permissions.",
    "quota": "Check this model's quota/billing; retry after the provider limit clears.",
    "model_unavailable": "Check GEMINI_MODEL and model access with the diagnostic script.",
    "invalid_request": "Run tools/continuation/structured diagnostics; upgrade requirements.",
    "provider_unavailable": "The provider is unavailable; retry after checking its service status.",
    "timeout": "Check connectivity and AGENT_AI_TIMEOUT_SECONDS / AGENT_TIMEOUT_SECONDS.",
    "network": "Check backend proxy, TLS trust and Gemini API connectivity.",
    "truncated": "Increase AGENT_MAX_OUTPUT_TOKENS within its bound; reduce investigation scope.",
    "refusal": "The provider blocked this response; review the authorized input's scope.",
    "empty_response": "No usable model output; run the staged diagnostics and retry.",
    "invalid_response": "Run structured/tool diagnostics; check SDK versions and model support.",
    "validation": "Returned claims or tool data failed validation; inspect recorded evidence.",
    "internal": "Run the staged Gemini diagnostics with the same backend Python and .env.",
}


def sdk_versions():
    result = {}
    for package in PACKAGES:
        try:
            result[package] = version(package)
        except PackageNotFoundError:
            result[package] = "not-installed"
    return result


class GeminiResponseError(ValueError):
    def __init__(self, kind):
        self.kind = kind if kind in HINTS else "invalid_response"
        super().__init__(self.kind)


class GeminiFailure(RuntimeError):
    def __init__(self, metadata):
        self.metadata = metadata
        code = metadata["provider_code"] or metadata["provider_status"] or "not-reported"
        self.public_message = (
            f"AI investigation failed at {metadata['stage']} "
            f"(model={metadata['model']}, type={metadata['exception_type']}, "
            f"provider={code}, reason={metadata['kind']}). "
            f"{HINTS[metadata['kind']]}"
        )
        super().__init__(self.public_message)


def _token(value, fallback):
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:/-]{1,120}", value):
        return value
    return fallback


def failure_for(exc, stage, model, redactor):
    if isinstance(exc, GeminiFailure):
        return exc
    code, status, kind = None, None, None
    current, seen = exc, set()
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        candidate = getattr(current, "code", None)
        if (
            isinstance(candidate, int)
            and not isinstance(candidate, bool)
            and 100 <= candidate <= 599
        ):
            code = candidate
        candidate = getattr(current, "status", None)
        if isinstance(candidate, str) and candidate in STATUSES:
            status = candidate
        response = getattr(current, "response", None)
        candidate = getattr(response, "status_code", None)
        if isinstance(candidate, int) and 100 <= candidate <= 599:
            code = candidate
        names = {cls.__name__ for cls in type(current).__mro__}
        if isinstance(current, GeminiResponseError):
            kind = current.kind
        elif isinstance(current, TimeoutError) or names & {"ReadTimeout", "ConnectTimeout"}:
            kind = "timeout"
        elif names & {"ConnectError", "ConnectionError", "NetworkError", "TransportError"}:
            kind = "network"
        elif "ModelRefusalError" in names:
            kind = "refusal"
        elif names & {"ValidationError", "OutputParserException"}:
            kind = "invalid_response"
        current = current.__cause__ or current.__context__
    if code in (401, 403):
        kind = "authentication"
    elif code == 429 or status == "RESOURCE_EXHAUSTED":
        kind = "quota"
    elif code == 404 or status == "NOT_FOUND":
        kind = "model_unavailable"
    elif code in (400, 422) or status == "INVALID_ARGUMENT":
        kind = "invalid_request"
    elif code is not None and code >= 500:
        kind = "provider_unavailable"
    if kind is None:
        if stage == "structured_output_parse":
            kind = "invalid_response"
        else:
            kind = "validation" if stage.endswith("_validation") else "internal"
    metadata = {
        "stage": stage if stage in STAGES else "workflow",
        "model": _token(redactor.text(model), "redacted-model"),
        "exception_type": _token(redactor.text(type(exc).__name__), "Exception"),
        "provider_code": code,
        "provider_status": status,
        "kind": kind,
    }
    return GeminiFailure(metadata)


def log_failure(failure, investigation_id=None):
    # No exc_info: SDK/parser exceptions can embed keys, URLs, prompts and output.
    metadata = {**failure.metadata, "sdk_versions": sdk_versions()}
    if investigation_id and re.fullmatch(r"[a-f0-9-]{36}", investigation_id):
        metadata["investigation_id"] = investigation_id
    logger.error("Gemini diagnostic: %s", json.dumps(metadata, sort_keys=True))
