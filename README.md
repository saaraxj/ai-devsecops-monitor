# AppMonitor AI

AppMonitor AI is a Windows-first local performance monitoring and investigation
platform. Capture a running application or the whole system, review statistics
and anomalies, investigate with Gemini and validated diagnostic tools, then
download an evidence-based PDF report and the recorded metrics as CSV.

**Measurements describe the computer running FastAPI.** Run the backend on your
Windows machine to monitor its applications. Monitoring, analytics and reports
work without Gemini or a trained ML model. Missing evidence stays unavailable.

M1–M5, including the Gemini schema fixes and redesigned reports, are merged and
locally tested by the user. M6 adds final integration checks, reliability fixes,
security auditing and reproducible demonstrations. Current results and remaining
Windows/live-provider acceptance steps are in
[the consolidated validation notes](docs/README_NOTES.md#historical-validation-and-remaining-acceptance).
The master specification remains unchanged.

M7.1 adds a shared visual system across the seven existing pages, collapsible
navigation, persistent Light/Dark/System themes and interactive metric/history
charts. Appearance controls are in Settings and the header. Active captures survive
navigation and theme changes. See [interface notes](docs/README_NOTES.md#interface-and-design-contract).

Home is now the landing page. It shows transient read-only CPU/RAM/storage/network
snapshots, a disclosed deterministic headroom score, measured insights and recent
activity. It does not start or save a monitoring session. Choose a quick action to
record a capture explicitly. Change the optional greeting name in **Settings →
Dashboard Personalization**; existing device preferences are retained.
[Home methodology](docs/README_NOTES.md#home-and-headroom).

M7.3 extends investigations with full-capture temporal/cross-metric evidence,
original ML baseline comparisons, ranked hypotheses, measured next steps and
three transparent evidence-support scores. Optional workload context stays
unverified, and unsupported structured claims are withheld. See
[investigation methodology and live-provider limits](docs/README_NOTES.md#investigations-and-evidence-support).

## Features

- Application discovery/search and PID + creation-time identity validation.
  Start/Stop, live CPU, resident memory (RSS), threads and supported process I/O.
- Independent System & Network captures: overall/per-core CPU, RAM, network
  bytes/packets/errors/drops, upload/download rates, disk I/O and storage capacity.
- SQLite history and cursor-based WebSocket replay. Captures continue while
  navigating the dashboard or disconnecting the browser.
- Deterministic statistics, time-window moving means, trends, sampling-gap
  information and configurable rule anomalies. Separate saved Isolation Forest
  baselines for application and system data, with training-leakage protection.
- Gemini + LangGraph investigations with actual authorized metric, process, log
  and Bandit/Semgrep tools; evidence-linked hypotheses and recommendations.
  Backend validation and explicit human approval protect follow-up execution.
- Asynchronous automatic reports after Stop, historical generation/regeneration,
  immutable versions, readable dashboard/PDF presentation and raw-metric CSV.
  AI/model failures are disclosed without blocking deterministic reports.
- Consistent Application, System & Network, Analytics, Anomalies, AI Investigation,
  Reports and read-only Settings views, including loading/error/empty states.

## Architecture and technology

```mermaid
flowchart TD
    UI["React + TypeScript · Vite · Tailwind · Recharts"]
    API["FastAPI · REST + WebSockets · one Uvicorn worker"]
    Collect["psutil · application and system collectors"]
    DB[("SQLite · SQLAlchemy · stored evidence and immutable artifacts")]
    Analysis["NumPy / Pandas · rules · scikit-learn Isolation Forest · skops"]
    Agent["LangGraph · Gemini · validated native tool calls"]
    Tools["Allowlisted logs / process inspection / Bandit / Semgrep"]
    Approval["Explicit human decision · revalidation · read-only follow-up"]
    Reports["ReportLab + headless Matplotlib · PDF / PNG / CSV"]
    UI <--> API
    API --> Collect
    Collect --> DB
    DB --> Analysis
    Analysis --> DB
    Analysis --> Agent
    Agent <--> Tools
    Agent --> Approval
    Approval --> DB
    Agent --> DB
    DB --> Reports
    Reports --> DB
    API <--> DB
```

Stop commits terminal measurements before scheduling analytics and reports.
Numerical analysis and rendering run in worker threads; report jobs have bounded
waits for analytics and already-running investigations. Reports only reuse saved
investigations; generation, regeneration and formatting never request Gemini. Shutdown stops report producers before waiting for analytics,
and startup marks unfinished jobs interrupted instead of replaying actions.

Testing uses pytest, Vitest, Playwright/Chromium, Ruff, ESLint, Bandit, Semgrep,
pip-audit and npm audit in GitHub Actions. Python **3.12**, Node.js **22.12+**
(or 24 LTS) and a current Chromium are the supported development setup.

## Installation and startup on Windows

Use PowerShell and two terminals from the repository root. Activation and
PowerShell execution-policy changes are unnecessary. On an upgrade, stop the
backend and back up your configured SQLite database before installing updates.
Do not replace an existing .env or delete historical data. Startup creates
additive tables and the existing nullable process-I/O migration.

Terminal 1:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/).
Keep **one backend worker**; avoid --reload while measuring. Vite uses strict
port 5173 and proxies /api and /ws to FastAPI on 8000. npm run preview uses the
same port/proxy after npm run build; the backend must still run separately.
Production hosting requires equivalent proxy routes.

Linux/macOS backend equivalent:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# First setup only:
test -f .env || cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Frontend commands are the same. Semgrep is optional for operators; Bandit is
included with development requirements. Missing scanners remain explicitly
unavailable. M6 CI installs Semgrep separately to avoid changing runtime SDK
dependencies.

## Configuration

All secrets and authorized filesystem paths belong in **backend/.env**.
Never put a Gemini key in frontend variables, URLs or committed files.
Restart the backend after configuration changes. Settings shows configuration
and capabilities; “key configured” does not mean a live provider call succeeded.

| Variable | Default / purpose |
|---|---|
| DATABASE_URL | sqlite:///./data/appmonitor.db |
| FRONTEND_ORIGINS | http://localhost:5173,http://127.0.0.1:5173 |
| GEMINI_API_KEY | Empty; optional, backend only |
| GEMINI_MODEL | gemini-3.5-flash-lite; configurable |
| AGENT_AI_TIMEOUT_SECONDS / AGENT_MAX_OUTPUT_TOKENS / AGENT_AI_RETRIES | 30 / 8192 / 1 |
| AGENT_TIMEOUT_SECONDS / AGENT_TOOL_TIMEOUT_SECONDS | 150 / 20 |
| AGENT_LOG_SOURCES / AGENT_SCAN_ROOTS | Empty JSON alias maps; deny all log/source access |
| AGENT_SEMGREP_EXECUTABLE | Optional absolute path; otherwise PATH |
| REPORTS_AUTOMATIC | true; queue reports after terminal captures |
| REPORTS_USE_AI | Deprecated compatibility setting; reports never initiate investigations |
| REPORTS_ANALYSIS_WAIT_SECONDS / REPORTS_AI_WAIT_SECONDS | 60 / 60; bounded waits |

Use simple aliases and absolute paths, for example
AGENT_LOG_SOURCES={"app":"C:/AppMonitor/logs/app.log"}.
Authorize only sources you control and intend to send as bounded, redacted
evidence to Gemini. Explicitly started investigations can consume provider quota. Reports and Stop
do not start investigations.

REPORTS_USE_AI and the legacy request field use_ai remain accepted for compatibility;
neither can enable report-triggered AI work. Saved findings remain reusable. REPORTS_AUTOMATIC=false disables automatic reports, not manual reports.
Invalid optional AI/report configuration produces an availability reason while
monitoring remains usable.

For provider diagnosis, use the
[staged Gemini diagnostics](docs/GEMINI_DIAGNOSTICS.md). Text generation alone
does not verify native tools, continuation or structured conclusions. The latest
shared conservative Gemini schema and strict internal conclusion/evidence checks
are preserved.

## Monitoring, analysis, investigation and reports

1. In **Application Monitoring**, refresh/search processes and select a process
   owned by your account. Choose a 0.2–60 second interval and Start. The first
   periodic sample arrives after one interval. Stop records a final real sample;
   it does not terminate the application. An immediate Stop can yield only that
   short terminal interval.
2. In **System & Network Monitoring**, Start without a PID. Both modes can run
   concurrently; switching pages does not stop capture. View live measurements,
   counter totals, storage and collection warnings.
3. Stop, then open **Analytics** for the exact mode/session. Review statistical
   tables, sampling gaps, trends and historical charts. **Anomalies** distinguishes
   documented rule severity from model outliers, with measured evidence. Optional
   rule JSON overrides apply on Analyze / rerun; reruns replace findings atomically.
4. For ML, capture predominantly normal baseline sessions with at least **50
   usable, varying samples**. Confirm the selected sessions are normal, then
   Train baseline model. Application/system models are separate. Use a new,
   non-overlapping held-out session to evaluate; training/overlapping sessions
   are excluded. No suitable model means rules continue with an explicit reason.
5. In **AI Investigation**, choose a completed session and optionally an anomaly.
   Gemini autonomously selects validated tools using their returned evidence.
   Observations, hypotheses, uncertainty, recommendations and tool history are
   separate. Unavailable/denied/failed tools are not successful diagnostics.
6. If a proposal appears, review and explicitly approve or reject it. The only
   executable action captures **1–5 additional read-only samples** of the same
   authorized scope, after backend revalidation. No unrestricted shell, process
   termination or system changes exist. Report generation never grants approval.
7. Stop automatically queues a report after analytics. Follow the progress link
   or select a historical session in **Reports**. Preview the six-section intelligent report,
   download PDF or export raw CSV. Reports still complete with disclosed missing
   Gemini/ML/incomplete investigation data. To include later findings or approval
   results, **Regenerate Report**; previous versions remain unchanged. Rerun
   Analytics first when thresholds/model results should change.

New reports contain an Intelligent Executive Summary, AI Findings and Root Cause
Analysis, an earlier Prioritized Action Plan, Performance Trends and Anomaly
Timeline, Consolidated ML and Rule-Based Findings, and Key Statistics and Diagnostic
Limitations. Saved M7.3 scores, factors, support/counter-evidence and recommendations
are reused without new reasoning or scoring. Similar anomalies and baseline
comparisons are grouped with counts and source references. Related charts share
time/units; original metric PNGs and full-precision CSV remain downloadable.
Typical complete fixtures take 5–8 pages, with adaptive length for complex captures.
Full technical evidence remains expandable in the dashboard. Missing scores stay
unavailable, and older report versions retain their original layouts and bytes.
See [report implementation notes](docs/README_NOTES.md#reports-and-saved-artifacts).

History survives backend restarts. Graceful shutdown stops captures, cancels
outstanding report/investigation jobs and waits for analytics. An unclean restart
marks running captures/jobs interrupted with retry guidance.
A pending approval is never automatically executed after restart. Generate or
regenerate explicitly when needed.

## Metric accuracy, bounds and limitations

- Application CPU is percent of one logical CPU and can exceed 100% across cores.
  RSS means resident physical memory; bytes are formatted as MiB where labelled.
  Threads are counts. RSS growth alone is not proof of a memory leak.
- System CPU is host-wide 0–100%; RAM is physical memory. Network/disk counters
  and rates describe the whole host, **never an individual process's traffic**.
  Per-interface/device records are retained. Virtual adapters, bridges and
  layered devices can double count the same I/O.
- Rates use actual monotonic elapsed time. Deltas sum valid intervals from Start
  through Stop. Resets/wraps, device changes, missing counters and invalid
  intervals rebaseline and disclose partial coverage. Missing is not zero.
- Windows can deny protected process/volume access or omit disk/busy counters.
  Use an owned process; unsupported measurements stay unavailable. No automatic
  elevation or Windows configuration changes occur. Native event logs,
  virtual-memory measurements, function timings and application HTTP latency
  are not collected. The benchmark's API latency measures this monitor only.
- Sampling is not hard real time. Collect/storage overhead and slow volumes
  affect actual spacing, which is recorded. Live charts retain 300 samples;
  stored metrics remain paginated. At most 8 application sessions and one system
  session run in one backend worker.
- Analysis/report generation is bounded to 100,000 samples per session. Oversized
  jobs return an explicit error without loading the full capture on the API
  event loop; stored raw metrics remain available through paginated APIs.
  Report workers: 2; queue: 32 jobs. PDF/CSV artifacts: 32 MiB each; oversized CSV
  is explicitly unavailable rather than silently truncated.
- Report graphs have at most 1,000 points; statistics and ordinary CSV use the
  full stored capture within that bound. Reports disclose bounded anomaly/tool
  excerpts and source availability. Immutable versions increase SQLite size;
  no automatic pruning is implemented.
- P95 means the 95th percentile, not a worst-case guarantee. Isolation Forest
  identifies multivariate statistical outliers, not confirmed faults or root
  causes. Scores are comparable only within their compatible model/feature space.
  AI claims remain hypotheses unless supported by validated observations.
- This is a **local operator dashboard**, with browser-Origin checks but no
  multi-user authentication. Bind to loopback. Remote/public deployment requires
  an authentication and deployment design. Successful scanners do not establish
  that an application is free from vulnerabilities.

## Tests, security checks and demonstrations

From backend on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

From frontend (stop manual servers first for browser suites):

```powershell
npm run lint
npm test
npm run build
npm audit --audit-level=high
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
npm run test:integration-e2e
```

Run browser suites **sequentially**: all reserve ports 8000/5173 and start/stop
their own servers. Install backend/.venv first. An existing Chromium binary can
be selected with PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH. Tests must share the backend
host so its process API can find the real Node runner. Browser tests leave no
running Web Preview service.

Backend tests use isolated databases and bounded real subprocesses. Browser
monitoring uses actual psutil measurements. Test-only agent reasoning injection
exercises real log/scanner tools, approvals and reports without consuming a key;
it is not a live Gemini validation or a production provider option. Tests clear
inherited Gemini credentials.

M6 CI runs Linux **and Windows** backend tests, frontend lint/tests/build,
all three browser suites, real PDF example rendering/text-bounds checks, Bandit,
repository-local Semgrep rules and its actual agent adapter, pip check, resolved
Python vulnerability auditing and npm audit. Defining a workflow is not proof
of passing it: see [historical results and acceptance limits](docs/README_NOTES.md#historical-validation-and-remaining-acceptance).
pip check validates compatibility; pip-audit separately checks known advisories.

Bounded performance/restart and scenario validation, from backend:

```powershell
.\.venv\Scripts\python.exe -m scripts.validate_platform --capture-seconds 60
.\.venv\Scripts\python.exe -m scripts.validate_demonstrations
```

M6 CI uses --capture-seconds 180 for a longer bounded run. The first command
starts and stops its **own** backend, isolated temporary
database and two owned idle targets; no Gemini request or model training.
It measures concurrent capture, API latency, CPU/RSS, report time, crash recovery
and artifact preservation. Results go to a unique data/final-validation directory.
It does not test hours-long stability or establish a performance SLA.

The second command measures seven actual bounded scenarios with cleanup and saves
data/final-demonstrations.json. Threshold overrides are labelled as demonstration
settings; detector outputs and host activity are observations, not guaranteed
ground-truth classifications. See the complete
[Windows demonstration and acceptance guide](docs/DEMO_GUIDE.md) for normal/CPU/
memory/thread/network/disk/error commands, AI setup, approval and PDF/CSV review.
[The validation notes](docs/README_NOTES.md#historical-validation-and-remaining-acceptance) include isolated pip-audit
and optional Semgrep commands.

## Web Preview troubleshooting

Open the **running HTTP app on port 5173, path /**, not frontend/index.html as a
file. Vite transforms React/TypeScript; a file preview cannot do that. In a cloud
workspace, npm run dev:cloud binds Vite to 0.0.0.0 for port forwarding. FastAPI
must also run, with the /api and /ws proxy targeting its actual port; respect the
workspace's reserved-port rules. Local Windows commands above use 8000/5173.

If the backend is down, the dashboard still renders empty charts and a clear
connection error; no metrics are substituted. Restore FastAPI and Refresh
processes. Report progress retries transient status failures. HTML returned by an
API route displays a configuration error rather than crashing React. Check Vite's
terminal, browser console/network, and /api/health through the frontend origin.

The cloud executor was unavailable for M6. CI execution and artifacts do not imply
a running personal Web Preview or a native Windows/live Gemini check.

## API, storage and project layout

[API reference](docs/API.md) ·
[OpenAPI while running](http://127.0.0.1:8000/docs)

Existing session, metric, analytics, anomaly, model, investigation, approval,
report and WebSocket APIs remain compatible. Report status/history do not decode
full snapshots; exact-ID/kind artifact downloads check hashes and never accept
client filesystem paths. SQLite stores measurements, analyses, model provenance,
investigation/audit records and immutable PDF/CSV/PNG BLOBs.

```text
frontend/src/              components/, pages/, services/, hooks/
frontend/e2e/              monitoring, analytics, offline/report regressions
frontend/agent-e2e/        M4 agent browser cases
frontend/integration-e2e/  complete M6 workflow in both modes
backend/app/              api/, core/, monitoring/, db/, schemas/,
                          analytics/, agents/, reporting/
backend/sample_apps/      bounded normal/CPU/memory/thread/network/disk/error demos
backend/scripts/          real PDF examples, performance/restart/security/demo validation
backend/tests/            preserved M1–M5 regressions plus M6 integration cases
datasets/                 optional raw/, generated/, processed/ directories
docs/                     permanent specification, README source notes and demo guide
.github/workflows/        CI, security, browser, performance and report review
```

Local secrets, databases, dependencies, reports and user logs are ignored.
Keep backups of your configured SQLite database and locally owned ML artifacts.
See [implementation status](docs/README_NOTES.md#current-implementation-and-limits),
[master specification](docs/CODEX_PROJECT_SPEC.md),
[M3](docs/README_NOTES.md#analytics-and-baseline-methods), [M4](docs/README_NOTES.md#investigations-and-evidence-support),
[Gemini diagnostics](docs/GEMINI_DIAGNOSTICS.md),
[M5](docs/README_NOTES.md#reports-and-saved-artifacts) and
[report design](docs/README_NOTES.md#reports-and-saved-artifacts) for detailed contracts.
