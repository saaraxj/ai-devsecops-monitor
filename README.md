# AppMonitor AI

Windows-first application, system and network monitoring. Milestone 1 provides
process CPU/RSS/thread monitoring. Milestone 2 adds independent system sessions
with host CPU/RAM, network and disk measurements using the same FastAPI/SQLite/
psutil backend and React/Vite/Tailwind dashboard. Milestone 3 adds stored-session
analytics, configurable rule anomalies and separate Isolation Forest baselines
for application/system captures. Milestone 4 adds Gemini + LangGraph investigations,
validated diagnostics, evidence history and explicit read-only follow-up approvals.
Milestone 5 adds automatic PDF reports, raw metric CSV exports and a Reports view
for both monitoring modes. Connected flows use real data.

Monitoring measures **the machine running the backend**. Running in a cloud
workspace shows cloud-host processes; to monitor Windows applications, run the
backend on that Windows machine. No dummy monitoring data or AI credentials are
needed for monitoring and analytics. AI investigations require a backend Gemini key;
Reports remain available without Gemini. HTTP monitoring probes remain outside the
implemented scope.

## Reports (Milestone 5)

Reinstall backend requirements to add ReportLab and headless Matplotlib. Back up
SQLite before upgrading; startup creates additive report/artifact tables without
rewriting M1–M4 measurements. M4 is complete based on the user's successful local
Windows testing, including the latest Gemini fixes.

Stop either monitoring mode to queue a background report after analytics. The
capture is saved immediately; monitoring can continue while the report waits and
renders. Select **View reports for this capture**, or open **Reports** and choose
a completed Application or System & Network session. Preview an executive summary, readable KPI cards, interpreted graphs, anomaly
findings, saved AI hypotheses/recommendations and limitations. The technical appendix
retains short evidence references, model provenance and expandable redacted records.
Download **PDF** or **Export metrics CSV**. **Generate Report** supports historical
captures; **Regenerate Report** creates a new immutable version, preserving older
downloads. A report does not rerun existing completed analytics: rerun Analytics
first if thresholds/model availability changed, then regenerate.

When configured, reports reuse a session's latest M4 investigation or start a new
bounded Gemini investigation. This can send authorized, redacted evidence to Gemini
and consume provider quota after Stop. Set the following in backend/.env and restart
to disable new automatic/manual report investigations while retaining stored findings:

~~~dotenv
REPORTS_USE_AI=false
~~~

REPORTS_AUTOMATIC=false disables automatic jobs; manual generation still works.
The Reports checkbox can additionally disable new AI for an individual request.
Neither report generation nor regeneration approves a proposed action. Use the
existing AI Investigation approval flow for human decisions. Missing Gemini, failed
or incomplete investigations, and absent ML baselines are explicitly disclosed;
deterministic reports use stored measurements without simulated conclusions.

Artifacts and snapshots persist in SQLite, with immutable versions and SHA-256
integrity checks. Keep one backend worker and back up the database to retain them.
PDF/CSV exports are bounded to 32 MiB each; oversized CSV is explicitly unavailable
with a paginated metrics API fallback, never silently truncated. Graphs reuse M3's
at-most-1000-point series; statistics and ordinary CSV include all stored samples
within the existing 100,000-sample analysis bound. Reports disclose unavailable
sources and bounded anomaly/tool excerpts. Process CPU retains its one-logical-CPU
scope; system network/disk counters are never attributed to a process.

Existing PDF versions remain unchanged. Regenerate creates a new PDF using the
redesigned layout; legacy previews explain the difference. Presentation formatting
uses saved findings and makes no additional Gemini request.

See [M5 architecture, API, limits and exact Windows validation steps](docs/MILESTONE_5.md)
and [readable report design and real PDF example generation](docs/MILESTONE_5_REPORT_DESIGN.md).

## AI investigations (Milestone 4)

Reinstall backend requirements after upgrading to add LangGraph and the Gemini SDK.
Set `GEMINI_API_KEY` in `backend/.env`; `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`.
Restart the backend using `--env-file .env`. Keep the key out of Vite/frontend settings.
For a valid key that works in a basic request but fails in investigations, use the
[staged live Gemini diagnostics and exact PowerShell commands](docs/GEMINI_DIAGNOSTICS.md).
They separately test text, native tools, tool-response continuation, JSON output
and the application adapter without requiring a monitoring session.

Open **AI Investigation**, choose Application or System & Network and a completed
capture, optionally select an anomaly, then **Start Investigation**. The asynchronous
LangGraph workflow retrieves stored measurements, lets Gemini select further tools
based on their actual results, and records evidence-linked interpretations,
hypotheses, recommendations, uncertainty and verification in SQLite. Source evidence
is displayed separately from AI claims. A performance anomaly alone is no proof of
a security vulnerability or a root cause.

Logs and source scans are disabled until their absolute paths are explicitly
allowlisted in backend `AGENT_LOG_SOURCES` / `AGENT_SCAN_ROOTS` JSON alias maps.
Bandit is installed with development requirements; Semgrep is optional. Missing
configuration, inaccessible sources, scanners and provider failures remain visible.
There is no production mock-provider switch or fabricated monitoring data.

If Gemini proposes a bounded follow-up, review its reason, impact and risks, then
approve or reject explicitly. The sole action collects 1–5 new read-only samples of
the selected process identity or system scope. Backend checks enforce authorization,
expiry and limits; the agent cannot execute arbitrary commands or remediation.

See [M4 architecture, APIs, Windows setup and reproducible demonstration](docs/MILESTONE_4.md)
and [validation results and platform limitations](docs/MILESTONE_4_VALIDATION.md).

## Performance Analytics & Anomalies (Milestone 3)

After upgrading, reinstall backend requirements with the same setup command below
to add NumPy, Pandas, scikit-learn and skops. Stop the backend and back up SQLite
before upgrading. Startup creates analysis/anomaly/model tables and adds nullable
process I/O columns without deleting or fabricating historical measurements.

1. Capture an application or the system, then Stop. Analytics and rule detection
   run automatically in the backend after measurements are committed. Capture
   state remains independent of analysis success.
2. Open **Analytics**, choose Application or System & Network, and select a
   completed session. Older history is paginated. The view shows sample counts,
   duration, interval gaps, statistics, trends, counter deltas and historical charts.
3. Choose a historical metric to plot observed values and its time-window moving
   mean. Red markers correspond to anomalies on the current anomaly page.
   **Anomalies** shows methods, severity, timestamps, explanations and measured
   evidence. Missing data stays unavailable; growth is not a memory-leak diagnosis.
4. For old sessions or changed thresholds, enter optional JSON rule overrides and
   select **Analyze / rerun**. Results replace the session's previous findings
   atomically, so repeat analysis does not multiply alerts.
5. To enable ML, capture predominantly normal completed baseline runs with at least
   50 usable, varying samples. Select those runs in the multi-select baseline
   control, confirm they are normal training data, and choose **Train baseline
   model**. Training status and failures persist and are visible. Models are
   separate by mode; no Gemini key or external dataset is required.
6. Capture a **new** evaluation session after baseline capture has ended. Analysis
   now adds Isolation Forest findings if scored outliers exist. Training sessions
   and overlapping capture windows are excluded from ML evaluation to prevent
   leakage. Training a model does not automatically rewrite old analysis; rerun a
   compatible held-out session explicitly when appropriate.

Without a usable model, deterministic rules and analytics still work. No anomaly
does not establish that an application is problem-free. Statistical scores are
specific to their model/mode and are not root-cause conclusions.

See [Milestone 3 methods, thresholds, APIs and Windows demonstrations](docs/MILESTONE_3.md)
and [actual validation results](docs/MILESTONE_3_VALIDATION.md).

## Windows setup (PowerShell)

Install Python **3.12** and Node.js **22.12+** (or 24 LTS), then clone/open this
repository. Use two terminals. Virtual environment activation is unnecessary,
so PowerShell execution-policy changes are unnecessary.

Terminal 1, from the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Terminal 2, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open [the dashboard](http://127.0.0.1:5173). Search for a process, select its
name/PID, choose the interval (default 1 second), and press **Start monitoring**.
The first sample arrives after one interval. **Stop** stops collection and commits
the terminal session state; it does not terminate the monitored application.
Session history lets you reopen measured samples and reconnect to a running run.

If needed, launch a bounded, idle Python target in another terminal:

```powershell
py -3.12 -c "import os,time; print('Target PID:', os.getpid(), flush=True); time.sleep(120)"
```

Monitoring it should show real memory/thread measurements and near-zero CPU.
Closing the target should change the session to `terminated`. Protected Windows
processes may be inaccessible: select a process owned by your account; the UI
reports permission denial. No administrator privileges are required for ordinary
user processes.

## System & Network Monitoring (Milestone 2)

Use the same two-terminal setup above; no new dependency or environment variable
is required. Select **System & Network Monitoring** in the sidebar. Select a
sampling interval (default 1 second), then **Start system monitoring**. No PID is
needed. **Stop system monitoring** commits a final measurement and its counter
deltas. Session history reopens persisted charts and counters. You can switch
between application and system modes while either capture continues.

The system view displays:

- Overall/per-core CPU (0–100%) and physical RAM total/used/available/percentage.
- Network bytes, packets, errors and drops; upload/download charts in KiB/s.
- Disk bytes/operations read and written; read/write charts in KiB/s, and average
  device busy percentage where supported.
- Mounted storage total/used/free capacity, with usage percentage clearly separate
  from disk I/O activity. Available interface names and their initial up/down state.
- Raw cumulative counters and session deltas, collection warnings and coverage gaps.

Counters are system-wide aggregates of visible interfaces/devices, **not traffic
attributed to a selected process**. Virtual adapters, bridges and layered disk
devices can count the same I/O more than once. Per-interface/device snapshots are
retained in the API for evidence. CPU is calculated from primed CPU-time deltas
to avoid thread-local psutil CPU-percent state; process CPU retains M1 semantics
and can exceed 100% across cores.

Rates use counter differences divided by **actual monotonic elapsed time**, not
the configured interval. Baseline counters are captured at Start. Session deltas
sum known valid intervals through the final Stop sample. Missing counters, invalid
elapsed time, resets/wraps and interface/device changes produce unavailable rate
intervals, rebaseline the source and mark its session totals as partial. Unknown
counter widths are not guessed. Gaps never become invented zeros; an observed
unchanged counter correctly yields a zero rate. Warning history and totals persist
in SQLite. These capture deltas feed the Milestone 3 statistical analytics.

Windows may not expose disk I/O or busy-time counters on every configuration.
Unready/removable/protected volumes and unavailable interfaces are handled without
stopping the other collectors. Unsupported metrics are shown as **Unavailable**.
No Windows counter settings, administrator permissions or optional diagnostics are
changed automatically. A slow mounted volume may delay a sample; actual intervals
remain recorded and rates use that elapsed time. Native Windows verification of
these additions is separate from Linux cloud tests; the backend CI matrix includes
Windows and deterministic tests cover permission/drive-not-ready failures.

Linux/macOS equivalent backend setup:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

The frontend commands are identical. Keep a **single backend worker**. Avoid
`--reload` during measurement because restart interrupts sessions. Both services
bind to loopback by default. Vite proxies `/api` and `/ws` to port 8000, so browser
code contains no backend secrets or machine-specific URLs. Both `npm run dev`
and `npm run preview` use port **5173** with strict port selection and proxy
`/api` and `/ws` to FastAPI on **8000**. `npm run preview` requires `npm run build`
first. Vite preview serves the frontend and forwards API requests; FastAPI must
still run separately. A production deployment needs equivalent reverse-proxy routes.

## Cloud Web Preview

Web Preview must open the **running HTTP application**, not `frontend/index.html`
as a file. Vite transforms TypeScript/React modules; an entry-file preview cannot
do that. From `frontend` in the cloud workspace:

```sh
npm ci
npm run dev:cloud
```

Select/open **port 5173** in Web Preview, with path `/`. This command explicitly
binds Vite to `0.0.0.0` for cloud port forwarding; the ordinary `npm run dev` stays
on loopback for local Windows use. Keep the frontend terminal alive. Start FastAPI
in a second terminal using the backend command above (port **8000**, still loopback).
Forward the frontend port; it proxies backend HTTP and WebSocket traffic.

With FastAPI stopped, the dashboard still renders empty charts, disables Start,
and displays **Cannot reach the backend. Check that it is running.** Start FastAPI
and click **Refresh processes** to retry discovery and session history. An API route
returning HTML or an invalid response displays a configuration error rather than
crashing React. No metrics are substituted for failed requests.

If the preview address says only `index.html`, switch to the browser/HTTP preview
at `http://127.0.0.1:5173/` (or its cloud-forwarded URL). If loading fails, check
the frontend terminal for the Vite startup message, verify that the selected port
is 5173, and inspect `/api/health` through that same origin. Browser developer tools
should show transformed `/src/main.tsx` in dev mode and API JSON when FastAPI runs.
Browser integration tests start temporary services and stop them on exit; running
the tests does not leave a Web Preview server running.

## Tests and checks

In `backend` on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

On Linux/macOS replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.
Backend tests use isolated temporary databases and real bounded subprocesses;
unit tests stub permission failures and PID reuse to cover OS edge cases.

In `frontend`:

```sh
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
```

Stop dev servers before the browser test: it starts its own services on 8000/5173,
uses `backend/data/e2e.db`, monitors its actual Node runner, and verifies persistence
and desktop/mobile rendering. Install backend `.venv` first. An existing Chromium
binary can be selected with `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. Browser tests
must run on the same host as the backend to find the runner process. UI unit-test
fixtures are isolated from the application; connected flows always use psutil.
The agent browser suite starts a separate test-only provider entry point and uses
`backend/data/agent-browser.db`: Gemini reasoning is mocked, while capture, tools,
approvals and persistence use the actual backend. No live Gemini key is required.

CI defines backend checks for Windows/Linux, frontend tests/build/lint, and
Chromium integration tests. See [Milestone 4 validation](docs/MILESTONE_4_VALIDATION.md),
[Milestone 3 validation](docs/MILESTONE_3_VALIDATION.md),
[Milestone 2 validation](docs/MILESTONE_2_VALIDATION.md)
and the [Milestone 1 record](docs/VALIDATION.md) for actual executed checks;
defining CI does not establish that GitHub Actions has run.

## API and measurement contract

See [API documentation](docs/API.md) or [interactive OpenAPI](http://127.0.0.1:8000/docs).
Data initialization uses SQLAlchemy `create_all` for `monitored_processes`,
`sessions`, and `metric_samples`. It creates the parent data directory automatically.
The default database is `backend/data/appmonitor.db`; `DATABASE_URL` in backend
`.env` may override it. M2's automatic, repeatable **additive migration** creates
`system_sessions` and `system_metric_samples` plus their indexes. It leaves all
M1 tables/columns and historical process data intact. Stop the backend and back up
your database before upgrading; then start the updated backend normally. Do not
delete your database or reset historical sessions. Future column changes require
an explicit migration rather than relying on `create_all` to alter columns.

CPU is psutil per-process percent, primed before the first sample, and may exceed
100% for multicore workloads. Memory is resident bytes (MiB in the chart), threads
are a count, and timestamps are UTC ISO-8601. Interval is configurable from 0.2 to
60 seconds. Actual spacing includes collection/storage overhead; this is not a
hard real-time profiler. Charts show at most 300 latest samples; the database and
paginated API keep every recorded sample. Application monitoring does not claim
per-process network attribution or function-level timings. RSS changes alone do
not establish a memory leak.

Process identity includes PID and creation time; stale selection is rejected.
Start returns an existing running session for the same identity (retaining its
original interval); Stop is idempotent. Exits and permission failures become
visible terminal states. Graceful backend shutdown stops runs; on an unclean
restart previously running rows become `interrupted`. WebSocket reconnection
replays committed samples using a cursor. Sampling continues when the browser
disconnects. At most 8 simultaneous process sessions and one system session are
supported. Repeated system Start reuses the active run and its original interval.
Process and system history endpoints remain separate, with the system response
explicitly identifying `mode: "system"`.

## Project structure

```text
frontend/src/           components/, pages/, services/, hooks/
frontend/e2e/           real browser integration test
backend/app/           api/, core/, monitoring/, db/, schemas/
                       analytics/, agents/, reporting/ (reserved)
backend/sample_apps/   bounded normal/CPU/memory/network/disk workloads
backend/tests/         lifecycle/API/psutil/WebSocket tests
datasets/              raw/, generated/, processed/ (empty; no invented data)
docs/                  specification, implementation plan, API, validation
.github/workflows/     Windows/Linux, frontend, browser checks
```

Keep secrets in `backend/.env` only; the example has an empty optional Gemini key.
Databases, dependencies, reports, user logs, and local environment files are
ignored. Browser origins are explicitly allowed (default localhost/127.0.0.1:5173)
for HTTP and WebSockets. This local development API has no authentication; remote
exposure requires a later authentication/deployment design. Process names and
usernames can be sensitive. Starting an AI investigation transmits bounded,
redacted authorized evidence to Gemini; review your source allowlists first.

Review scope and later gates: [implementation plan](docs/IMPLEMENTATION_PLAN.md)
and [full project specification](docs/CODEX_PROJECT_SPEC.md).
