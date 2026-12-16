# Windows demonstration and acceptance guide

This guide demonstrates AppMonitor AI using actual measurements. Record native
Windows and live Gemini acceptance separately; successful CI is not a substitute.
Do not present test-only provider reasoning as a live Gemini demonstration.
The [v1.0.0 acceptance record](RELEASE_VERIFICATION.md#user-confirmed-final-acceptance)
contains all 10 user-confirmed passes, including clean-machine testing. The detailed
procedures below are for source-based demonstrations and future regression work,
not outstanding v1.0.0 release blockers. End users can follow the
[Windows executable quick start](../README.md#windows-quick-start) without developer tools.

## 1. Prepare the local installation

Use Python 3.12, Node 22.12+ (or 24 LTS), PowerShell and three terminals.
Follow README installation first. Stop the backend and back up the configured
SQLite database before upgrading. Keep the existing backend/.env and historical
data. Install requirements-dev.txt, which includes the patched pytest floor,
Bandit and report-rendering dependencies. No administrator rights are needed
for owned processes.

Backend terminal, from repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Frontend terminal, from repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173/. Both services must remain running. Use one backend
worker and no --reload. Settings shows backend configuration read-only: verify
the model, report flags, aliases and scanner availability without exposing credentials.
Appearance and local personalization controls remain editable.
A configured key does not establish provider connectivity.

Baseline offline demonstration: reports never start Gemini investigations.
The legacy REPORTS_USE_AI flag cannot enable new AI work. Missing Gemini and ML must remain explicit; statistics, rules, charts,
PDF and CSV still work. To demonstrate a genuinely absent ML model without
deleting existing models/data, use a dedicated new SQLite database via
DATABASE_URL in a separate backend terminal, then restore the original setting.

## 2. Establish a normal baseline in both modes

In the workload terminal from backend:

```powershell
.\.venv\Scripts\python.exe sample_apps/workloads.py normal --warmup 10 --seconds 70
```

The program prints its PID and scenario label. During warmup, refresh processes
and select that PID in Application Monitoring. Start at 0.5 seconds. Also start
System & Network at 0.5 seconds. Navigate between modes, Analytics and Settings:
the captures must continue. The normal workload has bounded, small memory
variation and light computation; “normal” is a known workload label, not a
promise of zero anomalies on a shared host.

Stop both captures near the end of the 70 active seconds while the target is
still alive. Stop commits a final actual sample and queues analysis/report work.
Do not confuse the collector's first interval with the terminal partial interval.
Record each capture ID and timestamp from history.

In Analytics select each exact mode/session. Check sample count (at least 50
usable, varying samples for training), scope, units, min/mean/peak/P95, sampling
gaps, trends and time-window moving means. P95 is the 95th percentile of recorded
values. Review anomalies even when the list is empty; no detections is not proof
of an issue-free system.

For each mode separately, choose the predominantly normal session in the
multi-select baseline control, check the normal-data confirmation and Train
baseline model. Wait for complete or a precise validation reason. Do not train
on anomaly sessions. Start evaluation captures **after** training captures end:
training/overlapping sessions are excluded from inference. Isolation Forest
finds statistical outliers, not confirmed failures; no particular outlier count
is guaranteed. Do not compare scores across different mode/model feature spaces.

## 3. Bounded anomaly and diagnostic scenarios

Run one command at a time from backend. During each warmup start Application
Monitoring for the printed PID and, when relevant, System & Network. Stop before
the target exits if you want to approve a later live process follow-up.

```powershell
# Roughly one logical CPU, bounded active window:
.\.venv\Scripts\python.exe sample_apps/workloads.py cpu --warmup 10 --seconds 40

# Allocation grows by at most 64 MiB; RSS behavior still depends on the OS:
.\.venv\Scripts\python.exe sample_apps/workloads.py memory --warmup 10 --seconds 40 --mib 64

# Twelve temporary waiting threads; finally signals and joins owned workers:
.\.venv\Scripts\python.exe sample_apps/workloads.py threads --warmup 10 --seconds 30 --threads 12

# One sequential loopback HTTP client/server; no remote target:
.\.venv\Scripts\python.exe sample_apps/workloads.py network --warmup 10 --seconds 30

# Reuses one owned 1 MiB temporary file; closes and cleans it:
.\.venv\Scripts\python.exe sample_apps/workloads.py disk --warmup 10 --seconds 30
```

All commands have bounded durations (active 1–120s, warmup 0–60s). Memory is capped
at 1–64 MiB; threads at 1–16. Ctrl+C invokes cleanup. No important user files are
modified. A real process exit changes capture state to terminated; follow-up
approval may then be unavailable. Do not restart/kill an unrelated process.

Default rules intentionally avoid calling every brief change critical.
In Analytics, expand Rule threshold overrides, insert suitable **demonstration**
overrides and Analyze / rerun for the relevant completed session:

| Scenario | Example overrides | What can actually be concluded |
|---|---|---|
| CPU process | {"cpu_high_percent":50,"cpu_sustained_seconds":2} | Recorded CPU exceeded this threshold; not a root cause |
| CPU system | {"cpu_high_percent":20,"cpu_sustained_seconds":2} | Overall host load; depends on core count and other workloads |
| Memory | {"memory_growth_bytes_per_second":1048576,"memory_sustained_seconds":5,"memory_net_growth_bytes":4194304} | Recorded growth, not proof of a memory leak |
| Threads | {"thread_change_count":4} | Observed count change; requires capture before workers start |
| Network system | {"bandwidth_bytes_per_second":65536,"rate_sustained_seconds":0.2,"baseline_multiplier":1} | Aggregate host transfer observation, never per-process traffic |
| Disk system | {"disk_bytes_per_second":65536,"rate_sustained_seconds":0.2,"baseline_multiplier":1} | Visible host disk activity; caching/device coverage affects results |

Threshold overrides are saved with analysis and shown in reports. They are not
changes to production defaults or fabricated evidence. Missing/reset counters,
virtual interfaces, cache effects and unrelated host activity can change results.
If no event qualifies, show the measurements and reason; do not manufacture one.
Rerunning Analytics replaces current findings; existing report versions remain
unchanged. Regenerate to reflect updated analysis.

## 4. Structured errors and authorized security evidence

These are source/log diagnostics used as runtime investigation context. They are
separate from the dedicated development-time audit workflow and shared severity
gate. Use [security audit acceptance](SECURITY_AUDITING.md#local-acceptance-checklist)
for project authorization, dependency inventories, scanners and manual re-scans.

Create a unique directory containing only demo-owned logs and source text. From
the workload terminal in backend:

```powershell
New-Item -ItemType Directory -Force .\data | Out-Null
$demoRoot = Join-Path (Resolve-Path .\data).Path ("demo-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory $demoRoot | Out-Null
$demoLog = Join-Path $demoRoot "application.log"
$demoSource = Join-Path $demoRoot "source"
New-Item -ItemType Directory $demoSource | Out-Null
Set-Content -Encoding utf8 (Join-Path $demoSource "example.py") 'value = eval(input())'
.\.venv\Scripts\python.exe sample_apps/workloads.py errors --warmup 10 --seconds 30 |
    Tee-Object -FilePath $demoLog
# Print only the two non-secret alias maps for backend/.env:
@{demo=$demoLog} | ConvertTo-Json -Compress
@{demo=$demoSource} | ConvertTo-Json -Compress
```

The workload handles a deliberate exception and emits timestamped JSON ERROR
events to stdout; Tee-Object preserves them as an actual application log. It does
not crash the host or prove a performance fault. The source file is a static scan
fixture: **never execute it**. Merely writing/scanning source does not execute eval.

Use the printed maps as AGENT_LOG_SOURCES and AGENT_SCAN_ROOTS in backend/.env.
The ignored data directory is excluded from recursive production scans by design.
Authorize only the dedicated log and source subdirectory, not backend/data as a
whole. Forward slashes or properly JSON-escaped backslashes work.
Restart the backend. Data/log/source files are operator-owned demonstration
evidence, not production configuration templates; retain for review, then remove
only that unique directory when no longer needed.

Bandit is installed by requirements-dev.txt. Semgrep is optional. On Linux/WSL
install it into a separate environment and point AGENT_SEMGREP_EXECUTABLE to that
binary. Native Windows support depends on its distribution. If using WSL, run
the backend and scanner together there with Linux allowlist paths; its metrics
describe WSL, not native Windows applications. Never label a missing scanner a
successful scan.

## 5. Genuine Gemini investigation and human approval

Configure GEMINI_API_KEY only in backend/.env, retain the desired
GEMINI_MODEL (default gemini-3.5-flash-lite), and restart. Investigations start
only through an explicit investigation request; reports reuse saved findings. No browser key or test provider.

Optional actual provider diagnostics, from backend:

```powershell
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --versions-only
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --model gemini-3.5-flash-lite --stage all
```

The second command makes real provider requests and can consume quota. Record
each text/tools/continuation/structured/adapter outcome; a successful Hello is
not sufficient. See GEMINI_DIAGNOSTICS.md for incremental structured-schema
probes and sanitized workflow-stage errors. Do not paste keys or raw private
evidence into a validation record.

For a target that remains alive, cpu --warmup 10 --seconds 120 gives time to
capture about 20 active seconds, Stop, investigate and decide. In AI Investigation
select the exact mode/session and optionally an actual anomaly, then explicitly
Start an investigation. Reports do not start one automatically. Inspect progress, real tool
arguments/results, findings, supporting evidence, possible causes, confidence,
recommendations and uncertainty.

Tools are chosen autonomously from actual returned evidence. A live model may
choose logs/scanners or correctly omit them; selection is not guaranteed.
Unavailable/denied/failed diagnostics remain separate. Static scanner findings
are not proof of the performance cause. Credentials and unrestricted filesystem
paths must not appear in UI, reports, logs or diagnostics.

If a proposal appears, inspect reason, impact and risks. Explicitly approve or
reject. Reject must execute nothing. Approval permits only the existing bounded
capture_followup action (1–5 new read-only samples of the same process identity
or system scope), after backend permission/expiry revalidation. Follow-up evidence
is separate from original capture data. Inspect its recorded outcome; successful
sampling does not establish remediation success.

An expired proposal, changed/vanished process or invalid stored action must fail
safely. No shell, arbitrary termination or configuration changes are available.
If the model proposes nothing, document that outcome; do not invent an approval
demonstration. The test suites independently verify both decision paths.

## 6. Automatic and historical reports

After Stop in either mode, inspect post-Stop progress and View reports for this
capture. Verify queued/waiting/rendering/completed states, then the preview:

1. Intelligent Executive Summary, saved score gauges and prominent scoped KPIs.
2. Ranked root cause comparison, supporting/contradictory evidence and uncertainty.
3. Event timeline, anomaly-duration bands and readable graphs; secondary graphs and detailed statistics remain in the appendix.
4. Actual rule/Isolation Forest findings, methods, evidence and documented severity.
5. Available AI hypotheses/recommendations, diagnostic outcomes and uncertainty.
6. Approval/verification state and short evidence references to the appendix.

Download/open PDF and CSV in Windows. Compare statistics/sample count/timestamps
to Analytics and the raw metrics API. Check explicit UTC timestamps and memory/
rate units. Verify system-wide network/disk data is not attributed to a process.
Readable PDF formatting adds no Gemini request.

The report may finish while investigation or human approval remains incomplete.
Complete/reject the proposal separately, then Regenerate Report to capture newer
findings. Compare versions: old PDF bytes/hash stay identical; raw capture and
CSV stay unchanged unless original data itself differs (this workflow never edits
it). For changed thresholds/model results, rerun Analytics before regeneration.

Select an older completed capture, Generate or Regenerate, reload the dashboard,
restart the backend and reopen history. Verify saved versions, actual downloads,
approval state and evidence links. No key, failed provider, no model and empty/
missing metrics must produce explicit limitations instead of simulated findings.

## 7. Reliability, offline and recovery acceptance

- Run one application and system capture concurrently; Stop the application and
  verify system collection continues. Rapid duplicate Start/Stop requests must not
  create duplicate sessions/reports. Stop does not terminate the target.
- Close the browser briefly, reopen and use history. Captures continue; WebSocket
  cursor replay restores committed measurements. A disconnected browser is not
  a completed capture.
- Stop only your demo target or let its bounded window end. Verify terminated
  state, retained history and automatic report generation. Protected Windows
  processes may be unavailable; do not elevate to hide permission handling.
- Stop the local backend, then load/refresh the dashboard. It must show a useful
  connection error and empty/unavailable data rather than a blank page. Restore
  the backend and refresh. Post-Stop report status retries transient failures.
- Ctrl+C stops collectors, cancels outstanding report/investigation jobs with an
  interrupted state, and waits for analytics. For a reproducible
  **unclean** restart, use the owned-server validator below, which kills only its
  own subprocess, never your running operator service. Interrupted work is marked
  interrupted on restart; explicit retry does not overwrite completed versions.
  Pending human approval never auto-executes.

From backend, after installing development dependencies:

```powershell
.\.venv\Scripts\python.exe -m scripts.validate_platform --capture-seconds 60
.\.venv\Scripts\python.exe -m scripts.validate_demonstrations
# Longer bounded capture (also used in CI):
.\.venv\Scripts\python.exe -m scripts.validate_platform --capture-seconds 180
```

The validator owns its ephemeral backend port, temporary database and two bounded
idle Python targets. It records the requested 60- or 180-second concurrent capture (two application
and one system sessions at 0.2s), CPU/RSS, endpoint latency, actual sampling,
report time, PDF/CSV validity and real crash/restart preservation. Results:
data/final-validation/<unique-run>/performance.json. No Gemini requests or model
training. It cleans only its subprocesses; no API access to operator captures.
The scenario validator records seven short real workloads, labelled threshold
overrides, actual process/system findings and cleanup in
data/final-demonstrations.json. These tests do not establish hours-long stability,
an anomaly classifier accuracy score or a production performance SLA.

## 8. Regression commands and acceptance record

From backend:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

From frontend, stop manual servers first and run sequentially:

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

Agent/integration browser suites inject **test-only reasoning** while collecting
real measurements and executing actual authorized logs/Bandit, explicit decisions,
follow-up sampling and report artifacts. They require no live Gemini key and do
not validate native provider behavior. Production startup remains app.main:app.

Record acceptance date, Windows version, Python/SDK versions, commit, mode/session
IDs, relevant screenshots, PDF/CSV hashes, test counts, workload settings,
performance manifest, actual Gemini stage outcomes and remaining limitations.
Do not include the key or private evidence. This extended checklist is for future
revalidation; it is separate from the ten user-confirmed v1.0.0 acceptance results:

- [ ] Install/upgrade preserves historical sessions, reports and Gemini configuration.
- [ ] Both modes capture/Stop correctly; live charts and unsupported counters are clear.
- [ ] Normal baseline and held-out anomalies show actual evidence and correct scopes.
- [ ] Actual live Gemini stages and autonomous tool results are recorded separately.
- [ ] Approval/rejection and vanished-target failure are safe; no automatic approval.
- [ ] Both automatic reports preview and open as PDF/CSV with readable seven-section intelligent layout.
- [ ] Regeneration preserves old artifacts; history survives reload/restart.
- [ ] Offline/provider/model failures remain useful and honest.
- [ ] Windows tests, benchmark and seven bounded scenarios are recorded.
- [ ] Optional Semgrep limitations and all remaining gaps are disclosed.
