# Milestone 4 — autonomous investigations

M1–M3 capture, analytics and anomaly detection remain independent of AI. M4 is
explicitly started for a completed process/system session, optionally scoped to
one of its persisted anomalies. No automatic paid AI call runs on Stop.

## Workflow and durable state

`app/agents/workflow.py` builds a real LangGraph `StateGraph`:

```mermaid
flowchart TD
  Capture[Completed capture / optional anomaly] --> Collect[Actual metrics + anomalies]
  Collect --> Select[Gemini tool selection]
  Select --> Execute[Validate and execute selected tools]
  Execute --> Select
  Select --> Analyze[Gemini structured evidence-linked findings]
  Analyze --> Approval{Follow-up proposed?}
  Approval -->|No| Integrity[Fixed evidence-integrity check]
  Approval -->|Yes| Pending[Persist proposal; wait for explicit decision]
  Pending -->|Reject| Rejected[Record rejection; execute nothing]
  Pending -->|Approve| Revalidate[Revalidate backend authorization, expiry and identity]
  Revalidate --> Followup[LangGraph continuation: real bounded telemetry]
  Integrity --> Record[Persist verification and final status]
  Followup --> Record
```

Each selection receives the results of previous tools, scope, capabilities and
remaining limits. Gemini uses native function/tool schemas and structured output;
this is not a single recommendation prompt. Only short visible decision summaries
are stored, not private chain-of-thought. The production entry point is
`app.main:app`; there is no production switch for mocked reasoning.

SQLite adds `investigations`, `agent_tool_calls`, `investigation_events` and
`agent_approvals` through existing repeatable table initialization. Original session
tables/history remain intact. An anomaly snapshot survives an M3 analysis rerun
that replaces anomaly IDs. Tool inputs/results, evidence IDs, qualified findings,
transitions, proposals, decisions, timestamps, errors and verification persist.

Investigations run as bounded async background jobs (two workers, up to eight
queued/running investigation jobs). Pending approvals do not occupy workers. One
backend process/worker is required, as for existing monitoring. During a restart,
active jobs become `interrupted`; active actions are never automatically replayed.
Pending proposals survive and can be decided before expiry, even without a Gemini
key. The continuation reconstructs and revalidates durable state. Mid-node execution
is not resumed; there is no claim of transparent LangGraph checkpoint replay.

## Backend permissions and evidence

The model and REST clients cannot supply arbitrary paths, PIDs, programs or action
parameters. A closed registry and Pydantic schemas reject unknown tools, extra
arguments and unsafe values before execution. These restrictions do not depend on
prompt compliance.

| Tool | Actual scope and limits |
| --- | --- |
| `get_session_metrics` | Selected capture only; M3 summary and latest 20 process / 5 system samples. System aggregate CPU/RAM/network/disk fields retained; per-core list capped at 16, volumes/warnings at 8, detailed device inventories/baselines omitted with counts. Full capture APIs retain original data. |
| `get_session_anomalies` | Selected anomaly snapshot plus first 20 persisted findings for this session/mode and total count. |
| `inspect_process` | Application mode only; selected PID + creation time checked before live RSS/thread/name/status reads. Exit, reuse and access denial are unavailable evidence. |
| `read_authorized_log` | Operator-configured file alias only; last 16 KiB, at most 200 lines (80 default). Missing/denied logs remain explicit. Windows text diagnostics may be configured by alias; native Event Log API collection is not implemented. |
| `run_security_scan` | Operator-configured directory alias only; Bandit or Semgrep fixed argv, no shell or code execution. See scanner coverage below. |
| `verify_session_integrity` | Fixed checks for capture ended, samples present and M3 analysis complete; does not prove a cause or remediation. |

Files must be regular and stay inside configured boundaries; links/junctions and
traversal are denied, with identity checks at open. Credential/database log files
and credential directories are denied even if mistakenly configured. Logs/source
content is untrusted evidence. Known Gemini keys, common secret assignments,
bearer tokens, private keys, credential URLs and key formats are redacted before
tool persistence and model calls. Redaction is pattern-based and cannot identify
every private datum: authorize only sources appropriate to share with Gemini.
External LangSmith tracing is disabled for both workflow paths.

Tool outputs are capped at 20,000 encoded characters; oversized output is explicitly
marked with an excerpt. Findings must cite successful recorded tool evidence IDs;
invented/unavailable references fail the investigation. This validates provenance,
not semantic truth. UI labels distinguish raw records, AI interpretations and
hypotheses. Confidence is AI-provided, not calibrated statistical confidence.

Default investigation limits: four Gemini selection rounds, eight diagnostic calls
(including initial evidence and final integrity check), 150 seconds overall, 30
seconds per Gemini call, one provider retry, and 20 seconds per scanner. Tool
cleanup has a bounded grace period; queued jobs wait for a worker. Provider output
is capped at 8,192 tokens per request by default (`AGENT_MAX_OUTPUT_TOKENS`, validated
256–32,768). Model sampling/thinking defaults are preserved. Rate limits, malformed responses, timeouts
and SDK failures produce sanitized failures, not fabricated findings.

## Approval and verification

The only action is `capture_followup`: 1–5 read-only samples at 0.2–1 second
intervals, with an action deadline of 15 seconds and proposal expiry after one hour.
It cannot change its session, process identity or monitoring mode. Backend decision
and execution paths both validate the stored action/authorization/expiry; process
identity is checked again when sampling. Repeated identical decisions are
idempotent; conflicting decisions are rejected. The API accepts only the decision,
never replacement action arguments. No tool can invoke this action without approval.

The UI displays proposed reason, expected impact and risks, then separate explicit
Approve/Reject buttons. Reject executes nothing. Approved follow-up results have
their own tool record and evidence ID; original capture intervals/metrics remain
unchanged. A vanished or inaccessible target fails clearly. No action terminates
the monitored process, deletes user files, changes settings or deploys software.
Scanner timeout cleanup terminates only scanner-owned subprocesses.

## Configuration and Windows setup

Use the README Python 3.12 / Node 22.12+ setup, reinstall `requirements-dev.txt`,
and back up SQLite before upgrading. Edit `backend/.env` (never commit the key):

```dotenv
GEMINI_API_KEY=your-backend-only-key
GEMINI_MODEL=gemini-3.5-flash-lite
AGENT_AI_TIMEOUT_SECONDS=30
AGENT_MAX_OUTPUT_TOKENS=8192
AGENT_AI_RETRIES=1
AGENT_TIMEOUT_SECONDS=150
AGENT_TOOL_TIMEOUT_SECONDS=20
AGENT_LOG_SOURCES={"demo":"C:/AppMonitor/authorized-logs/demo.log"}
AGENT_SCAN_ROOTS={"demo":"C:/AppMonitor/authorized-source"}
AGENT_SEMGREP_EXECUTABLE=
```

Replace example absolute paths with existing authorized locations. Alias names use
letters, digits, `_` and `-` (1–64 characters). Empty `{}` maps deny access. Windows
forward slashes avoid JSON backslash escaping. Invalid optional configuration
disables AI with a clear reason while monitoring remains available. Model/timeouts
and retries are configurable within validated bounds; round/call budgets are fixed
defaults in environment configuration. The key never enters Vite or browser storage.

Start from `backend` in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Start `npm run dev` in `frontend`, open http://127.0.0.1:5173 and choose
**AI Investigation**. `/api/investigations/status` reports configuration and installed
capabilities, not a successful live Gemini probe. Model access/quota/network errors
appear when an investigation runs. Without a key, existing history remains visible
and Start is disabled with an explicit unavailable message; capture and analytics
continue normally. Run as the same ordinary user as the selected target. Protected
Windows processes, vanished PIDs and optional counters may be unavailable.

Bandit is a development requirement; minimal runtime-only installs can report it
missing. Semgrep is optional and deliberately isolated from application SDK
dependencies. On Linux/WSL, install it in a separate environment and set the absolute
executable path, e.g. `AGENT_SEMGREP_EXECUTABLE=/path/to/scanner-venv/bin/semgrep`.
Native Windows Semgrep support depends on its distribution; an incompatible/missing
executable is an unavailable/error result, not a clean scan. For WSL scanning, run
the backend/scanner together in WSL and authorize Linux paths; those measurements
describe WSL, not native Windows applications. Bandit and monitoring do not require
Semgrep. Native Windows execution must be verified separately.

Scanner snapshots include only `.py/.js/.jsx/.ts/.tsx`, at most 128 files / 1 MiB
total / 64 KiB per file, and 1,000 visited directories. `.git`, environments,
`node_modules`, data/reports and links are skipped. Coverage/skipped/truncated counts
are explicit. Scanners use a private temporary working/home directory and a small
environment without Gemini/cloud credentials. Semgrep uses bundled local rules
for eval and Python shell calls, with metrics/version checks disabled; no remote
rule download. JSON stdout is separated from progress stderr. Output is limited
to 2 MiB combined and findings to 100. This is a bounded static check, not a full
security audit; scanner findings do not establish performance causation.

The API retains the existing loopback/origin restrictions and local trust model;
it has no authentication. Keep it local. Starting an investigation intentionally
sends authorized redacted evidence to the configured Gemini service.

## Reproducible demonstrations

### Real Windows capture with configured Gemini

1. Optionally create a dedicated authorized log with an ordinary timestamped event
   and a small source directory. For scanner demonstration, a text file containing
   `value = eval(input())` produces a static finding; do not execute that source.
   Configure only these dedicated paths, then restart the backend.
2. In another PowerShell terminal from `backend`, run a bounded real workload:

   ```powershell
   .\.venv\Scripts\python.exe sample_apps/workloads.py cpu --warmup 10 --seconds 120
   ```

3. Select the printed PID in Application Monitoring. Start at 0.5 seconds; collect
   about 20 seconds after warmup, then Stop while the target remains alive. Wait
   for M3 analysis in Analytics. Choose an actual anomaly if one was detected, or
   investigate the completed capture directly. Host CPU scheduling affects rules;
   do not manufacture an anomaly if none is observed.
4. In AI Investigation choose this session and Start. Inspect the recorded graph
   transitions, selected tools and actual evidence, then qualified hypotheses and
   recommendations. Logs/scans depend on Gemini's selection and availability;
   their use is not guaranteed on every run. Missing evidence should be identified.
5. If Gemini proposes a follow-up, inspect and approve it while the target is
   alive, then inspect the separately measured verification samples. On another
   investigation reject a proposal and confirm no follow-up tool appears. A model
   may correctly omit a proposal; use deterministic tests below to reproduce both
   approval paths without relying on a particular live model response.
6. Repeat with System & Network Monitoring. For measured traffic/disk activity,
   use `workloads.py network --seconds 30` or `disk --seconds 30`, Stop and investigate
   that system capture. Compare persisted aggregate rates/counters and limitations;
   no per-process network attribution is claimed. Reopen history or restart the
   backend to inspect durable completed records.

### Deterministic no-key workflow and browser demonstration

Backend tests use mocked Gemini selection/conclusions with real LangGraph and
validated tools. Both modes call an authorized log, use its returned evidence to
select an actual Bandit scan, then finish with evidence-backed findings. Tests also
exercise real approved follow-up collection, rejection, restart persistence,
unauthorized requests and provider failures:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests/test_agents.py
```

Stop normal dev servers before browser tests. They start isolated services and
collect real Node-runner/system samples; only reasoning is mocked in
`backend/tests/agent_browser_app.py`. That test entry point is never used by the
normal startup command. No live key is needed:

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
```

The first suite includes existing M1–M3 workflows and the missing-key UI. The agent
suite verifies both modes, live progress/evidence, approval/rejection, actual
follow-up, persisted history after reload, and desktop/mobile layout. Browser tests
must run on the same host as the backend to discover their actual Node process.

## Live Gemini troubleshooting

See [the staged Gemini diagnostic guide](GEMINI_DIAGNOSTICS.md) for SDK compatibility,
exact PowerShell commands, sanitized failure stages and known protocol fixes. The
selection conversation preserves original native model messages and opaque thought
signatures in memory, followed by a matching native tool response for every call.
Budget-skipped calls receive an explicit denial, never fabricated evidence. Final
findings use a separate, explicit native JSON-schema request with strict backend
validation. Missing keys and failures remain honest; live success requires actual
provider requests.

## APIs

| Method/path | Purpose |
| --- | --- |
| `GET /api/investigations/status` | Configuration, capability aliases and budgets; no keys/paths or live connection claim. |
| `POST /api/investigations` | `{ "mode": "process" or "system", "session_id": "...", "anomaly_id": optional }`; returns a durable record while background work runs. |
| `GET /api/investigations?mode=process&session_id=...&offset=0&limit=25` | Mode/session-filtered history (limit up to 100). |
| `GET /api/investigations/{id}` | Status, conclusion, transitions, approval and verification. |
| `GET /api/investigations/{id}/tools?offset=0&limit=25` | Ordered actual tool execution history (limit up to 100). |
| `POST /api/approvals/{id}/decision` | Only `{ "decision": "approve" }` or `"reject"`; revalidation occurs on the backend. |

See [actual validation and limits](MILESTONE_4_VALIDATION.md). M5 reports/PDFs and
M6 final integration are outside this implementation. The master spec is unchanged.
