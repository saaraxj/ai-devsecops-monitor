# Live Gemini diagnostics

These probes primarily validate runtime investigation/provider stages. The
DevSecOps audit review reuses the provider with a separate cited-remediation
schema; successful text/tool probes do not establish every review stage. See
[security auditing](SECURITY_AUDITING.md) for opt-in review and deterministic
operation without Gemini. Probe commands can consume provider quota.

A valid key and a successful text-only request do not establish native tool or JSON
schema compatibility. Use the **same backend Python environment and .env** as
FastAPI. Never paste your key, raw provider exception, prompt, logs or monitoring
evidence into an issue.

## Findings and scope

The previous adapter discarded native model messages at every selection round and
replaced tool responses with a fresh evidence prompt. It did not preserve the
original tool-call IDs/signatures or return native function responses. That is a
confirmed protocol gap, corrected by retaining original AI messages in memory and
adding matching ToolMessages after backend validation. Calls skipped by the
execution budget receive explicit denials; they are not successful evidence.

No-argument declarations now omit empty parameter objects explicitly, rather than
depending on SDK normalization. Modern LangChain already normalizes some such
schemas, so this is **not established as the cause of the reported failure**.
The final conclusion uses an explicitly selected native JSON-schema request,
separate from diagnostic tool selection, and checks raw completion/blocked/truncated
metadata before parsing. Provider errors and parsing errors now identify different
stages. Ambient Vertex settings cannot silently select a different backend from
the API-key Developer API used in a standalone request.

These changes fix confirmed implementation gaps. The exact exception behind the
reported Windows failure is still unknown until the new sanitized log or live
diagnostic identifies it. Automated protocol tests use mocked SDK responses;
live compatibility requires staged probes in the actual backend environment.

## Model and SDK compatibility

The configurable default is now **gemini-3.5-flash-lite**. Existing .env files are
not rewritten; update GEMINI_MODEL yourself if they contain an older default.
No automatic model fallback hides errors. The application requires native function calling
and structured output; verify those stages for your configured model/account. The application keeps model sampling and
thinking defaults instead of forcing a legacy thinking budget.

Backend compatibility floors are langchain-google-genai 4.5.4, langchain-core
1.8.5 and google-genai 3.3.0 (each bounded below its next major). These use the
consolidated google-genai SDK. They are a compatibility baseline, not evidence that
your installed environment or project has working model access. The diagnostic
reports actual installed versions. Upgrade the **backend venv**, not a different
global Python. Keep LangGraph and all current monitoring requirements installed.

Sources: [Google GenAI SDK](https://github.com/googleapis/python-genai),
[LangChain Google GenAI integration](https://github.com/langchain-ai/langchain-google/tree/main/libs/genai),
[upstream integration dependencies](https://github.com/langchain-ai/langchain-google/blob/main/libs/genai/pyproject.toml).
The 4.5.4 floor also handles current Developer API reroutes of older 2.5 model IDs.
Access, rate limits, endpoints and availability remain project-specific.

## Exact Windows PowerShell commands

From the repository root, stop the backend before upgrading:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install --upgrade -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --versions-only
```

Edit backend/.env locally; keep your existing valid GEMINI_API_KEY there:

```dotenv
GEMINI_MODEL=gemini-3.5-flash-lite
AGENT_AI_TIMEOUT_SECONDS=30
AGENT_AI_RETRIES=1
AGENT_MAX_OUTPUT_TOKENS=8192
AGENT_TIMEOUT_SECONDS=150
```

Each command below makes actual provider requests and may incur normal usage.
No key appears on the command line. Existing environment variables take precedence
over .env, as with the normal dotenv setup. The --model option explicitly overrides
only the model for a probe:

```powershell
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage text
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage tools
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage continuation
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage structured
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage adapter
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --model gemini-3.5-flash-lite --stage all
```

Exit codes: 0 means all requested probes passed; 1 means a probe failed; 2 means
configuration/key is unavailable. Versions-only performs no provider request.
The first metadata record's live_requests_requested means a live test was requested,
not that it passed. Read each subsequent status.

- **text**: direct google-genai generate_content with a short Hello instruction.
- **tools**: direct native function request containing the application's actual tool
  declarations plus a fixed read-only UTC-clock diagnostic. Only the diagnostic
  function is allowed/forced for this capability test; it reads the actual clock.
- **continuation**: first obtains a real native call, then sends its exact original
  model Content, signatures and call ID with the actual clock result. No reconstructed
  model message, simulated monitoring data or source-file access is involved.
- **structured**: requests the shared compatibility schema used by the production
  adapter, then validates the returned JSON against the complete internal Conclusion model. With no monitoring capture supplied it requests explicit
  uncertainty and no action, rather than inventing measurements.
- **adapter**: uses the actual LangChain GeminiProvider and the same compatible JSON
  schema for two tool-selection rounds,
  real clock results and its JSON conclusion path. Only the first capability call
  is forced here; production investigations retain autonomous AUTO tool selection.

The script does not start FastAPI, open SQLite, read authorized logs/source roots,
execute scanners, change system settings or approve anything. Output contains stage
statuses/timing and sanitized diagnostic metadata, never raw messages, function
arguments/results, signatures, provider exception text or API keys.

Restart FastAPI from the same terminal/environment and reproduce one investigation:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Inspect the backend's "Gemini diagnostic" line and the investigation's actionable
error. GET /api/investigations/status also reports installed SDK versions, with no
live-connection success claim.

## Structured-output 400 follow-up: incremental schema probes

The user's live Windows results with google-genai 3.7.0, langchain-google-genai
4.5.4, langchain-core 1.9.1 and langgraph 1.2.25 establish that text, native tool
selection and tool-response continuation work for gemini-3.5-flash-lite. The old
full-Pydantic structured request returns 400 INVALID_ARGUMENT in both SDK paths.
Those are user-reported live results, not a live run in this Cloud environment.

The original schema contains nested $defs/$ref, nullable anyOf, const, default,
additionalProperties:false, string minLength/maxLength, array minItems/maxItems
and numeric bounds. A 400 without field diagnostics does not establish a single
offending keyword: support and complexity limits differ by request path/model.
The working native selection and continuation code is preserved.

The [current generation API contract](https://github.com/googleapis/googleapis/blob/master/google/ai/generativelanguage/v1beta/generative_service.proto)
lists a JSON Schema subset. The old model emits const, default, minLength and
maxLength, which are outside that declared list. It does list references, anyOf,
additionalProperties, array limits and numeric bounds; those should not be called
universally unsupported. The feature probes distinguish unsupported keywords,
model-specific limits and interactions instead of guessing which caused this 400.

The production writer now receives provider_conclusion_schema(), a projection of
the original model using only type/properties/required/items/enum. References are
inlined, the nullable proposal union becomes an optional non-null object, and
single-value constants become enums. All nested object fields are explicit. When
there is no proposed action, omit proposal rather than emitting an empty object.
Every internal field remains represented, including hypotheses, evidence IDs,
recommendations, uncertainty, full action arguments, reason, impact and risks.

Only the provider-facing generation schema is simplified. Conclusion itself is
unchanged: unknown fields, invalid/oversized claims, missing evidence IDs, invalid
confidence, unsafe actions and out-of-bounds action parameters remain rejected.
Session-scoped evidence validation and explicit approval still execute afterward.
There is no fallback to text-only output, invented conclusions or another model.

From the repository root, after updating your checkout:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install --upgrade -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema --schema-probe minimal
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema --schema-probe production
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage structured
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage adapter
```

Keep GEMINI_MODEL=gemini-3.5-flash-lite in .env. The same --model override remains
available. No key is passed on the command line or included in diagnostics.
To isolate the incompatible element, run the complete independent comparison:

```powershell
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema
```

This intentionally makes **17 actual provider requests** and can incur usage.
It is separate from --stage all, which retains its five normal capability checks.
Run individual probes if project quota is limited; a 429, timeout or network error
is not evidence of an unsupported schema feature.

| Probe | Schema change |
| --- | --- |
| minimal | One required summary string; no production nesting. |
| observations | Adds an array of claim objects with text and evidence-ID arrays. |
| hypotheses | Adds confidence enum to the next claim section. |
| recommendations | Adds the recommendation claim array. |
| uncertainties | Adds the uncertainty string array. |
| production | Adds the optional full proposal/arguments object; this is the exact corrected production schema. |
| closed_objects | Production plus additionalProperties:false on objects. |
| constraint_minLength / constraint_maxLength | Production plus only that original string constraint category. |
| constraint_minItems / constraint_maxItems | Production plus only that original array constraint category. |
| constraint_minimum / constraint_maximum | Production plus only that original numeric bound category. |
| nullable_proposal | Production plus only the nullable anyOf proposal union. |
| references | Production plus only a local $defs/$ref for the proposal. |
| const_action | Production with the action enum expressed as a single-value const. |
| legacy_full | Original unmodified Pydantic schema as an explicit diagnostic comparison only. |

For example, run one suspect feature at a time:

```powershell
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema --schema-probe constraint_maxItems
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema --schema-probe nullable_proposal
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --stage schema --schema-probe legacy_full
```

Each record includes the probe name, static schema fingerprint/size/keyword list,
status and sanitized failure metadata. Later probes continue after a failure.
The summary lists all failed probes and the first failure. Exit 1 can be expected
when an intentionally incompatible legacy/feature probe fails even if production,
structured and adapter pass. If production passes and one independent feature
returns 400, that implicates the feature for this configuration. If independent
features pass but legacy_full fails, the combination/complexity needs investigation.
If minimal also fails, inspect structured request/API configuration before blaming
nested Conclusion fields. There are no raw provider bodies or evidence in output.

The corrected production paths do not call the legacy probes automatically.
Live success remains unclaimed until these corrected requests succeed locally.

## Interpreting the sanitized diagnostic

Fields are allowlisted: workflow stage, exception class, model ID, numeric provider
code, recognized provider status, error category, SDK versions and investigation ID.
Nested SDK exception causes are inspected for codes; their messages, URLs, traceback,
request/evidence payloads and response bodies are never logged by this handler.
Do not enable verbose SDK/HTTP tracing to obtain these diagnostics.

| Stage / result | Meaning and next check |
| --- | --- |
| initialization | SDK/configuration or request setup; compare installed versions and backend environment. |
| native_function_call | First native request failed; if text passed, inspect tools probe and schema/model capability. |
| tool_response_continuation / tool_response_handling | Multi-turn tool exchange failed; inspect continuation and adapter probes, IDs/signature support and SDK versions. |
| structured_output | Native JSON generation/provider request failed; compare the full schema probe. |
| structured_output_parse | Empty, blocked, truncated or malformed JSON; no invalid conclusion is accepted. |
| evidence_validation | Claims reference missing/unavailable evidence; backend validation remains enforced. |
| provider 400/422 | Invalid request; run tools/continuation/structured separately and upgrade backend requirements. Raw provider text is deliberately omitted. |
| provider 401/403 | Key/project/model permissions; text-only access can differ from other capabilities. |
| provider 404 | Model/endpoint/access mismatch; inspect the exact configured model. |
| provider 429 | Model-specific quota/billing; wait for the provider limit to clear. |
| provider 5xx / network / timeout | Availability, proxy/TLS or latency; check connectivity and bounded timeout settings. |
| truncated | Raise AGENT_MAX_OUTPUT_TOKENS within 256–32768 or reduce scope; no partial action is executed. |

Opaque native model messages live only in the per-investigation provider instance,
not SQLite, backend logs or frontend results. Previously collected, redacted tool
evidence remains durable after any failure. Approvals, parameter validation, source
allowlists, execution budgets and monitoring behavior stay enforced.

## Regression checks and limits

The new tests exercise the installed SDK's actual wire conversion without network
calls, original message/signature preservation, matching tool responses, parallel
budget denials, explicit JSON mode, malformed/truncated/refused output and chained
provider errors with secret/evidence markers. Workflow/API tests check safe logs and
continued monitoring availability. Diagnostic tests check native call/response
construction, independent stages and no-key/versions-only behavior.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe -m bandit -r app -q
```

CI's mocked-provider tests establish request construction and safeguards, not live
Gemini compatibility for a particular account. Run the above probes locally before
claiming live integration success.
