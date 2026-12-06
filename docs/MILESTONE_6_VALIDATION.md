# Milestone 6 — Final integration and validation

## Scope and evidence

M6 continues from main d504c5a7a9b8652b9a2e59681af4277a238d6681 on
feature/final-integration-validation, preserving M1–M5, the Gemini native
protocol/shared conservative structured schema and the readable M5 report layout.
The master specification is unchanged. M1–M5 local Windows completion is based on
the user's confirmation, including the latest Gemini/report fixes.

The selected cloud executor could not provision (executor configuration capability
query failure). Repository changes use GitHub; **actual execution is GitHub
Actions**, not an unavailable local shell. No running personal Web Preview,
new live Gemini request or manual native Windows UI/PDF verification is claimed.
Hosted Windows backend tests are explicitly identified below.

Review: [PR #9](https://github.com/saaraxj/ai-devsecops-monitor/pull/9).
The PR remains subject to review and the Windows acceptance checklist; no merge.

## Integration fixes and their regression coverage

| Issue | Fix | Evidence |
|---|---|---|
| Immediate application Stop could leave no sample before the first interval | Capture one actual terminal sample, as system mode already does; no repeated-Stop duplicate | Real short-capture test, RSS > 0, persisted WebSocket replay and idempotency |
| Report work can still produce/await analysis during shutdown | Stop/cancel report producers before waiting for analytics, after both collectors stop | Lifecycle ordering regression plus actual-server crash/restart check |
| Analysis/report enqueue decoded up to 100,000 metric JSON records on the API event loop | Validate scope/completion and count rows before enqueue; load full measurements only in worker work | Both-mode oversized-bound tests; no measurement deletion |
| Status/history/PDF downloads hydrated entire saved report snapshots | Select metadata columns only; download checks completion without preview construction | SQL query listener verifies no reports.snapshot read; existing artifact hash/binding tests |
| Unexpected analytics exception text could expose private evidence | Log exception class and job key, expose sanitized guidance; preserve known backend-authored baseline validation errors | Regression injects private text and asserts it is absent from API/logs |
| M4 tool:<UUID> and raw stored tool UUID became different short report references | Alias both forms to the same D reference; replace longer known identifiers first | Both-mode real investigation/report test checks saved tool traceability |
| Transient post-Stop status failure stopped polling permanently | Retry with cleanup-safe timer and visible unavailable state | Fake-timer failure/recovery unit test |
| Reselecting the active Application report mode emptied capture options without reloading | Same-mode changes are a no-op | New two-mode unit regression and browser reload/history workflow |
| Obsolete Settings placeholder and inconsistent history/home navigation | Add read-only existing-API configuration/capability view; correct anchors and preserve mounted captures | Configuration/offline/home unit cases, mobile/browser review |

No new provider, hardcoded production conclusion, metric substitution, permission
bypass or action type. Existing APIs, raw measurements, CSV values and completed
artifact versions are preserved.

## Executed regression and quality checks

The first complete passing integration run is
[47688468067](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/47688468067)
at 3bb8c4d28153401ca210ce2b1bdf039690a5322d.
This records the actual counts below; later final-review runs retain those checks.

| Check | Actual result |
|---|---|
| Backend pytest, Ubuntu / Python 3.12 | **197 passed** (45.53s in that run) |
| Backend pytest, hosted Windows / Python 3.12 | **197 passed** (79.56s in that run) |
| Ruff check and format, app/tests/sample_apps/scripts, both platforms | Passed |
| Bandit app scan and pip check, both platforms | Passed; no broken requirements |
| Frontend Vitest | **34 passed**, 8 test files |
| ESLint and TypeScript/Vite production build | Passed |
| Chromium original monitoring/analytics/offline/report suite | **11 passed** |
| Chromium M4 agent suite | **2 passed** |
| Chromium complete M6 workflow, application and system | **2 passed** |
| npm audit --audit-level=high | Passed; zero reported vulnerabilities |
| Resolved Python application/development pip-audit | Passed; no known vulnerabilities |
| Semgrep application source, three repository-local rules | Passed; 74 targets, zero findings in that run |
| Actual Semgrep agent adapter against owned unsafe source text | Passed; one real eval finding, no scanner errors |
| Real application/system PDF example capture, rendering and text-bound checks | Passed |
| Concurrent capture/report/restart benchmark and seven scenario validator | Passed; measurements below |

All **182** prior backend cases remain; M6 adds 15 (11 final-integration cases and
4 workload cases). The prior 28 frontend cases remain, with 6 additions. Existing
11 + 2 browser cases remain, with 2 new complete-flow cases. Tests were not weakened
to obtain these results.

New integration cases use real application/system collectors and SQLite;
automatic M3 analysis, report jobs, PDF/CSV, explicit approved follow-up and
restart persistence are exercised end to end. Browser integration additionally
selects an actual authorized log and uses its returned evidence to request a real
Bandit scan, verifies pending human approval, approves real read-only sampling,
regenerates and confirms the old PDF bytes and raw capture remain unchanged.

Only provider reasoning is injected through **test-only** entry points. Production
Gemini selection, continuation, structured validation, provenance and approval
code are unchanged. No live Gemini validation is implied by these tests.
Existing regressions cover application exit/PID reuse/access denial, absent and
invalid counters, reset coverage, irregular sampling, missing metrics, no model,
model training/leakage/inference, provider failures, denied/malformed tools,
approval rejection/expiry/tampering, report fallback, CSV formula escaping,
path/origin restrictions, redaction and artifact integrity.

### Dependency advisory resolution

Initial pip-audit output contained two duplicate entries for the **same** pytest
8.4.2 advisory: PYSEC-2026-1845 / CVE-2025-71176 /
GHSA-6w46-j5rx-g56g, concerning predictable Unix temporary directories.
Its reported fixed version was 9.0.3. requirements-dev.txt now requires
pytest>=9.0.3,<10. No advisory is ignored; Linux/Windows tests run on the patched
development dependency. Production Gemini SDK requirements are unchanged.

The audit freezes the actual resolved application/development environment, then
runs pip-audit from an isolated tool environment. Semgrep is separately installed
to avoid scanner dependency conflicts with runtime SDKs. These checks cover the
resolved CI application/development set and committed npm lock; they are not
proof against undisclosed vulnerabilities or every optional scanner dependency.
Semgrep's three local rules are intentionally bounded, not a comprehensive audit.

## Performance and resource measurements

Actual three-minute run:
[47688764221](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/47688764221),
commit 5bb1db354c78ea4261b5cfe1d56fb817fd3f703d. Linux x86-64, two logical CPUs,
Python 3.12.16, psutil 7.2.2, FastAPI 0.165.2,
ReportLab 4.5.1 and Matplotlib 3.11.2.

| Observation | Actual value |
|---|---|
| Requested concurrent capture | 180 seconds; two application + one system sessions |
| Stored samples | 893 / 893 application; 887 system |
| Mean recorded spacing | 0.2018s / 0.2018s application; 0.2034s system |
| Gaps > three configured intervals | 0 in all three sessions |
| Baseline backend CPU, health polling only | 0.66% of one logical CPU |
| Quiet concurrent monitoring CPU | 3.60%; observed difference 2.94 percentage points |
| Interactive monitoring CPU, frequent status/metrics polling | 8.22% |
| Mean backend RSS: baseline / quiet / interactive | 309.6 / 310.3 / 311.7 MiB |
| Peak backend RSS during report phase | 385.5 MiB |
| Interactive thread count peak | 12 |
| Session-status latency P95 (2,466 requests) | 2.53ms |
| Metrics-first-page latency P95 (2,466 requests) | 3.17ms |
| Health latency P95 (852 requests) | 2.43ms |
| Health during rendering P95 / maximum (21 requests) | 37.79 / 191.44ms |
| Stop latency mean / maximum (3 requests) | 133.23 / 299.46ms |
| Report completion including queue | 1.46s / 2.67s application; 3.51s system |
| PDF sizes | 135,143 / 134,675 bytes application; 299,919 system |
| CSV sizes | 91,557 / 91,556 bytes application; 2,854,418 system |
| Actual backend restart/startup | 4.09s |
| In-flight state at crash → recovery | capture running → interrupted; report generating → interrupted |
| Previously completed PDF hashes after restart | All identical |

The raw performance.json preserves individual session IDs, sample-spacing min/
max, request counts, complete latency summaries, artifact sizes/hashes and crash
state. Sub-0.2s final intervals are real terminal Stop measurements, not padding.
The earlier 60-second smoke run also passed; the 180-second record above is the
longer final integration measurement.

The validator starts an owned Uvicorn server on an ephemeral loopback port with
a temporary SQLite database, two owned idle Python targets and one system session.
The sampling interval is 0.2s. It measures baseline health polling, quiet concurrent
collection, interactive status/metric polling, Stop, actual report completion and
downloads, then kills only its own backend during running capture/report work
and starts it again on the same database.

CPU values are percent of **one logical CPU**, not whole-host percent. Quiet-minus-
baseline is an observed difference that includes API/host noise, not a causal
microbenchmark of psutil alone. RSS includes Python, SDK, analytics and renderer
libraries. Report timing includes queue waits. Small Stop/download sample counts
are descriptive, not percentile guarantees. No provider or training in the
benchmark. Actual sampling jitter is recorded, never corrected with invented rows.

A three-minute run is bounded integration/performance evidence, **not hours-long
soak validation, a production SLA or proof of constant memory at arbitrary scale**.
Repeat the same command on the intended Windows machine before accepting native
performance characteristics. Hardware, active workloads and slow mounted storage
can change the results. Supported limits remain one worker, eight application
captures, one system capture and 100,000 samples per analysis/report job.

## Controlled demonstrations

The same successful run executed all seven scenarios with one-second warmup,
three active seconds and a 0.2s collector loop:

| Scenario | Process samples | Process events | System events | Structured errors | Cleanup |
|---|---:|---:|---:|---:|---|
| normal | 20 | 0 | 0 | 0 | Passed |
| cpu | 20 | 2 | 2 | 0 | Passed |
| memory | 20 | 6 | 0 | 0 | Passed |
| threads | 20 | 1 | 0 | 0 | Passed |
| network | 22 | 0 | 2 | 0 | Passed |
| disk | 20 | 0 | 2 | 0 | Passed |
| errors | 20 | 0 | 0 | 30 | Passed |

Raw process/system statistics, known counter changes, rule configuration and
full detector findings are saved in final-demonstrations.json. Counts are
observations from this run, not promised outcomes on another host.

Scenario labels are known input conditions; detected events still come exclusively
from the recorded samples. The normal scenario uses production rule defaults.
Target-specific short-duration threshold overrides are saved as demonstration
configuration, not applied to production. Host network/disk findings may include
other CI activity; loopback visibility and cached disk reads vary by OS.

Memory allocation is capped at 64 MiB, helper threads at 16, CPU at one bounded
Python worker, network at sequential loopback requests, and disk at one reused
owned 1 MiB file. Structured-error events are real handled demo exceptions in
the child output. No source fixture is executed. Temporary resources are checked
for cleanup; child processes have bounded waits and owned-process cleanup.

## UI and report review

All dashboard sections have actual browser coverage, explicit units/scopes and
retained loading/empty/error behavior. Monitoring views stay mounted across
navigation. Settings uses existing status APIs and exposes neither credentials
nor secret values; a configured key is not labelled a verified live connection.

Actual Chromium screenshots from
[47689018015](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/47689018015)
were visually inspected for application monitoring, system monitoring, Analytics,
Anomalies, AI Investigation, both redesigned report previews and mobile Settings.
The reviewed views retain clear navigation, hierarchy, real chart values, scoped
labels, distinct diagnostic states and readable evidence references. Wide
technical tables use contained horizontal scrolling; mobile Settings has no
document-width overflow. Full screenshots are retained in the browser artifact;
log review images show the top 1,400 pixels, not the whole long report.

Visual review also identified cramped checkbox labels caused by global unlayered
label styles overriding utility layout. A small shared CSS rule restores flex
spacing and readable text for report/analytics preference checkboxes, preserving
the existing colors and report document layout.

The reviewed report summaries correctly identify observed statistics, stored AI
hypotheses, actual static-scan evidence and limitations. The test-only reasoning
source is disclosed in this record; screenshots are layout/workflow evidence,
not live Gemini results.

The PDF example job independently captures real process/system measurements,
generates PDFs/CSVs, rasterizes all pages and checks text bounds. M5's ten-section
layout, fonts, table pagination, interpreted graphs and immutable legacy artifacts
remain intact. M6 changes only evidence alias traceability, not report formatting
or the shared internal Conclusion schema. These checks do not substitute for
opening PDFs in a native Windows viewer.

Artifact names in the corresponding successful CI runs (14-day retention unless
noted): milestone-6-performance-and-demonstrations (raw performance and scenario
JSON), milestone-6-security (dependency audit and scanner smoke JSON),
milestone-6-integration-browser (screenshots/downloaded PDFs), and
milestone-5-readable-reports (real examples, PNG pages/contact sheets, CSVs and
layout-review.json). The original browser suite also keeps
milestone-5-report-previews for 7 days. Download before expiration; rerun commands
generate fresh actual measurements.

## Specification audit: Sections 14–18

| Requirement | Result / boundary |
|---|---|
| 14 — seven controlled scenario types | Bounded normal/CPU/memory/thread/network/disk/structured-error helpers, measured validator, cleanup tests and Windows commands |
| 15 — monitoring, analytics, anomalies, agent, reporting and frontend tests | Preserved regressions plus complete two-mode backend/Chromium flow; test-only reasoning explicitly distinguished from provider validation |
| 16 — Actions, Bandit, Semgrep, dependency vulnerabilities, configuration/secrets/tools | Executed checks above; optional native Windows Semgrep remains distribution-dependent; local-only trust model disclosed |
| 17 — final integration, reliability, performance, demos and documentation | Implemented and exercised in CI; manual Windows/live-provider acceptance remains a review gate |
| 18 — real measurements, actual diagnostic tools, qualified findings | Actual psutil collectors/tools/artifacts; strict internal evidence/action validation preserved, no simulated production monitoring |

Definition-of-Done coverage:

| Item | Implemented / verified path |
|---|---|
| 1. Launch dashboard | Vite/production build; startup/offline/HTML-error browser regressions |
| 2. Select either mode | Both real browser capture flows and mode-switch cases |
| 3. Select running process | Actual Node/owned-child discovery with PID + creation identity |
| 4. Start capture | Real collectors; duplicate-Start concurrent regression |
| 5. View live metrics | Recharts, persisted WebSocket data/replay; no dummy fallback |
| 6. Supported CPU/memory/network/disk | Separate scope/units, counter calculations and null/reset coverage; storage where available |
| 7. Stop capture | Terminal actual sample, idempotency, independent other-mode capture |
| 8. Review analytics | Automatic M3 plus historical browser selection and summary checks |
| 9. View anomalies | Rules/model tests and Anomalies UI; no required fabricated event |
| 10. Review AI findings | M4 browser + integrated report snapshots; live provider requires local acceptance |
| 11. Tool execution evidence | Actual log/Bandit and separate Semgrep adapter, validated provenance and short report references |
| 12. Recommendations | Validated saved conclusion and readable report/dashboard sections; hypotheses remain labelled |
| 13. Approval before actions | No disruptive actions exposed. Sole bounded read-only follow-up still requires explicit decision, backend revalidation and expiry; no replay |
| 14. PDF download | Actual generated PDF, text/page/PNG checks, hash binding and immutable-version regressions |
| 15. CSV export | Actual original rows/scopes, formula/redaction/bounds checks, browser export and download validation |
| 16. Historical sessions | SQLite reload/restart, both histories, report regeneration and preserved original hashes |

Unsupported optional measurements are disclosed rather than fabricated: native
Windows Event Log collection, virtual-memory measurements, function profiling and
application HTTP latency are not provided. Host network/disk are never per-process
network attribution. SQLite and in-memory task limits assume a single local
operator worker, not distributed orchestration. No authentication is claimed;
Origin checks do not make this a public multi-user service.

## Exact Windows regression and security commands

Use README setup, then from backend:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m scripts.validate_platform --capture-seconds 180
.\.venv\Scripts\python.exe -m scripts.validate_demonstrations
```

Audit the **resolved** backend/development packages without installing auditor
dependencies into the application environment:

```powershell
$taskAuditRoot = Join-Path $env:TEMP ("appmonitor-audit-" + [guid]::NewGuid().ToString("N"))
$taskResolved = $taskAuditRoot + "-requirements.txt"
.\.venv\Scripts\python.exe -m pip freeze | Set-Content -Encoding ascii $taskResolved
py -3.12 -m venv $taskAuditRoot
$taskAuditPython = Join-Path $taskAuditRoot "Scripts\python.exe"
& $taskAuditPython -m pip install pip-audit
New-Item -ItemType Directory -Force .\data | Out-Null
& $taskAuditPython -m pip_audit --disable-pip --no-deps -r $taskResolved --format json --output .\data\final-dependency-audit.json
if ($LASTEXITCODE -ne 0) { throw "Dependency audit failed; review the saved advisories." }
```

For a compatible optional native Semgrep installation, replace the example path:

```powershell
$taskSemgrep = "C:\YourSupportedScanner\Scripts\semgrep.exe"
& $taskSemgrep scan --config app/agents/semgrep_rules.yml --metrics=off --disable-version-check --no-git-ignore --error app ../frontend/src
if ($LASTEXITCODE -ne 0) { throw "Semgrep scan failed or found an issue; inspect its output." }
.\.venv\Scripts\python.exe -m scripts.validate_security --semgrep-executable $taskSemgrep
```

The last script scans only a dedicated owned unsafe source-text fixture, asserts
one real finding and saves data/final-security-smoke.json. It never executes that
source. Native Windows Semgrep has not been validated in this task; an unsupported
distribution is unavailable, not a clean scan. Linux/WSL installation and local
path boundaries are documented in MILESTONE_4.md.

From frontend, stop normal servers before browser suites, then run sequentially:

```powershell
npm ci
npm run lint
npm test
npm run build
npm audit --audit-level=high
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
npm run test:integration-e2e
```

Actual provider diagnostics, separately from backend, require an operator-owned
key in .env and can consume quota:

```powershell
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --versions-only
.\.venv\Scripts\python.exe -m app.agents.diagnose_gemini --env-file .env --model gemini-3.5-flash-lite --stage all
```

The production build retains Vite's existing >500 kB JavaScript chunk advisory;
TypeScript compilation and the production build pass.

## Remaining local Windows acceptance

Follow [DEMO_GUIDE.md](DEMO_GUIDE.md) and attach actual outcomes to the PR:

- [ ] Installation/upgrade, historical database and existing Gemini configuration preserved.
- [ ] Both capture modes, concurrency, process exit, unsupported counters and offline recovery.
- [ ] Normal baseline training and new non-overlapping evaluation with actual rule/ML results.
- [ ] Live Gemini text/tools/continuation/structured/adapter outcomes and autonomous tool evidence.
- [ ] Explicit approval/rejection, expiry and vanished-target outcomes, with no automatic execution.
- [ ] Readable native PDF viewer/CSV checks in both modes; regeneration preserves original artifacts.
- [ ] Reload/restart/history and locally measured resource/API/report timings.
- [ ] Seven bounded workload scenarios complete and clean owned resources.
- [ ] Optional native Semgrep availability/limitations recorded.

No new live Gemini calls were made here. Hosted Windows backend CI passes, but
native Windows browser/PDF viewing, native performance, optional Semgrep and
hours-long stability remain unverified until those checks are actually performed.
