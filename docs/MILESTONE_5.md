# Milestone 5 — AI-powered report generation

## Human-readable report refinement

PDF and dashboard reports now share a deterministic presentation document with ten
sections: Executive Summary; Monitoring Overview; Key Performance Indicators;
Performance Analysis with Graphs; Anomaly Detection Findings; AI Root Cause
Analysis; Security and Diagnostic Findings; Actionable Recommendations;
Verification, Uncertainty and Limitations; Technical Appendix.

KPI cards, human-readable labels, binary memory/transfer units, UTC dates, readable
precision, graph interpretations and short evidence references replace raw fields
and serialized objects in the main narrative. Technical metadata and full bounded
redacted records remain available in the dashboard appendix. This formatting
requires no additional Gemini request. Existing validated AI findings are reused
verbatim, with source references and explicit hypothesis/confidence qualifications.

Existing completed artifacts and snapshots are not rewritten. Their preview can
derive the readable layout from saved evidence, with an explicit legacy-PDF notice.
Regenerate creates a new immutable version with the new PDF layout. Source metrics,
CSV values, redaction, M4 validation, approvals and artifact hashes are preserved.

See [report design, traceability, examples and review steps](MILESTONE_5_REPORT_DESIGN.md).

## Scope and data flow

M5 extends the existing process and system session lifecycle. After terminal
measurements commit, Stop schedules M3 analysis then one deduplicated report job.
Stop does not await PDF generation. Two asynchronous workers share a bounded
32-job queue; numerical snapshot/render work runs in worker threads. Matplotlib
uses Agg and a rendering lock, with TeX disabled. Keep one backend worker, as for
M1–M4. No M6 probes, deployment or automatic remediation are introduced.

Reports wait for the current M3 job up to REPORTS_ANALYSIS_WAIT_SECONDS (default
60). If analysis is unavailable/incomplete, the same deterministic M3 statistics
functions summarize the actual stored capture; the limitation is recorded. Rules
and Isolation Forest results come from persisted M3 findings, not invented events.
A trained baseline is optional. Existing completed analysis is reused. To apply
new thresholds/models, rerun Analytics first, then regenerate the report.

A report reuses the latest investigation for its exact mode/session, including an
incomplete or failed one. If none exists, REPORTS_USE_AI=true and configured M4
credentials permit a new genuine investigation. Its bounded wait defaults to
60 seconds (REPORTS_AI_WAIT_SECONDS). Incomplete investigations continue separately;
regenerate later to capture newer findings. Awaiting human approval never triggers
an automatic action. The report records available findings, evidence IDs, sanitized
tool results, qualified hypotheses, recommendations, uncertainties and approval/
verification state. M4 tool selection, schema checks and human safeguards are unchanged.

No key/provider: deterministic report still completes with an explicit AI limitation.
No trained ML model: statistics and available rule findings remain available.
Empty capture: metadata, availability notices and CSV header; no fabricated charts.

## Formats, semantics and storage

- ReportLab produces paginated PDF with repeated table headers, embedded Unicode
  fonts supplied by Matplotlib, statistics, actual measurement plots, anomaly
  markers, counter deltas, last telemetry/storage, AI evidence and limitations.
- Matplotlib PNG graphs use M3's at-most-1000-point series. Full-capture statistics
  and CSV use actual stored samples within M3's 100,000-sample bound. Missing
  measurements remain unavailable; no interpolation replaces missing values.
- Application CPU is percent of one logical CPU (can exceed 100%); RSS is bytes,
  threads are counts, process I/O is separately scoped. System CPU/RAM are host
  measurements; network and disk rates/counters are system aggregates. Network
  bytes/packets never imply per-process traffic. Byte graphs use MiB/MiB/s labels;
  tables preserve original units. Known counter deltas retain coverage caveats.
- CSV includes each raw sample column, including JSON interface/device/storage
  fields for system sessions. Null is blank; string formula prefixes are escaped
  for spreadsheet safety without changing numeric negative values. UTF-8 BOM
  assists Windows spreadsheets. Empty captures contain only the common header.
- Additive reports/report_artifacts SQLite tables store status, mode/session links,
  version, AI linkage, immutable snapshot, BLOB artifacts and SHA-256 references.
  No client-controlled file paths, HTML fetching or external PDF resources.
  Existing M1–M4 tables/data remain intact. Back up SQLite before upgrading.
- One active report per mode/session; repeated Generate/Stop reuses the report.
  Regenerate creates a new immutable version, never overwrites an older download.
  Active jobs interrupted by shutdown/restart become interrupted with retry guidance.
  There is no distributed queue or automatic restart retry. Retained report versions
  increase database size; M5 does not automatically prune historical reports.
- Each artifact is limited to 32 MiB. If CSV exceeds the bound, PDF/preview remain
  available with an explicit CSV limitation; use existing paginated metric APIs
  for full exports. An artifact exceeding its bound otherwise fails the job safely.
- Reports include up to 500 persisted anomalies (total and limitation disclosed),
  100 bounded tool records, 32 last-observed storage volumes. PDF non-scanner tool
  result excerpts are limited to 5000 characters; preview retains bounded records.
  All limits are visible; M3/M4 paginated APIs retain the original records.
- Renderer/provider failures never log raw evidence, keys or exception text.
  Credentials are backend-only; existing M4 redaction is applied to snapshots and
  CSV. Filesystem access/path traversal is avoided by exact database artifact lookup;
  content hashes are verified before downloads. Existing browser-origin restrictions
  apply. As before, this is a local operator dashboard, not multi-user authentication.

## Configuration

Add to backend/.env as needed; restart the backend with --env-file .env:

~~~dotenv
REPORTS_AUTOMATIC=true
REPORTS_USE_AI=true
REPORTS_ANALYSIS_WAIT_SECONDS=60
REPORTS_AI_WAIT_SECONDS=60
~~~

Wait limits are validated (analysis 0.1–180s; investigation 0–180s). Invalid report
configuration disables automatic/new-AI jobs with a status reason, allowing safe
manual reports. REPORTS_USE_AI=false disables *new* investigations, including manual
report requests, while still reusing stored findings. REPORTS_AUTOMATIC=false
disables automatic reports only. New Gemini investigations may consume quota and
send configured, redacted evidence after Stop. Provider/model setup and live tests:
[GEMINI_DIAGNOSTICS.md](GEMINI_DIAGNOSTICS.md).

## API

Mode is process or system, never interchangeable for a session.

| Method | Path | Purpose |
|---|---|---|
| GET | /api/reports/status | Configuration and wait limits |
| POST | /api/reports | Queue or reuse; body mode, session_id, regenerate=false, use_ai=true |
| GET | /api/reports?mode=process&session_id=ID&offset=0&limit=25 | History (optional session, max limit 100) |
| GET | /api/reports/{id} | Status/metadata/artifact references |
| GET | /api/reports/{id}/preview | Completed immutable JSON snapshot |
| GET | /api/reports/{id}/pdf | PDF attachment |
| GET | /api/reports/{id}/csv | Raw metric CSV attachment |
| GET | /api/reports/{id}/figures/{name} | Stored PNG |

Generation is asynchronous. Poll metadata for queued, waiting_for_analysis,
waiting_for_investigation, generating, completed, error or interrupted. Preview/
downloads return 409 until complete; unavailable artifacts return 404; integrity
failure returns 409. Generation on a running session is rejected. Queue capacity
and concurrent conflicts return retry guidance. Unknown body fields are rejected.

## Windows local verification (PowerShell)

Python 3.12 and Node 22.12+; from repository root, first stop existing servers and
back up backend/data/appmonitor.db (or the configured database). Do not overwrite
an existing .env/key when upgrading.

~~~powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# Only for first setup:
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests scripts
.\.venv\Scripts\python.exe -m bandit -q -r app
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
~~~

Second terminal, repository root:

~~~powershell
cd frontend
npm ci
npm run test
npm run lint
npm run build
npm audit --audit-level=high
npm run dev
~~~

Open http://127.0.0.1:5173. For offline fallback set REPORTS_USE_AI=false in .env,
restart backend, capture an owned process for several seconds and Stop. Open
Reports using the post-Stop control; verify summary numbers against Analytics,
process scope/units, graphs and explicit AI/ML availability. Download/open PDF and
CSV; compare sample count and values with stored metrics. Select Regenerate with
new AI disabled; confirm version 2 and that version 1 downloads remain identical.

Repeat with System & Network Monitoring. Verify CPU/RAM, network byte/packet
deltas, upload/download rates, disk rates and storage where available. Protected
Windows processes and unsupported counters remain unavailable, never zero-filled.
Performance reports reflect the backend host, not the browser's host.

For AI integration, configure the existing backend Gemini key/model and permitted
source aliases, restart, and capture/Stop a new session (or generate for an old one
without an investigation). Check AI findings/evidence and M4 history. If it needs
approval, confirm the report leaves it pending. Finish/reject explicitly in AI
Investigation, then regenerate to capture the updated state. Report completion
does not establish a live Gemini success; check actual investigation status.

Browser tests start their own servers; stop both manual servers before:

~~~powershell
cd frontend
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
~~~

Regression tests clear inherited Gemini keys; browser report tests explicitly disable
new AI investigations. Provider-mocked tests exercise the real M4 workflow and tools;
only the separate live diagnostics perform intentionally configured provider requests.

Do not run two browser suites concurrently: they reserve the same local ports.
No admin rights, Linux-specific fonts, shell rendering or external PDF binaries
are required.

## Validation record

Cloud provisioning failed for this task. Execution uses the repository's existing
GitHub Actions matrix (Linux/Windows backend, frontend checks and real Chromium
suites). M4 is complete based on the user's confirmed local Windows testing.
M5 manual Windows UI/PDF verification and new live Gemini requests have not been
performed in this environment.

Actual CI results (December 6, 2026; [PR checks](https://github.com/saaraxj/ai-devsecops-monitor/pull/8/checks)):

| Check | Result |
|---|---|
| Backend pytest, Ubuntu / Python 3.12 | 159 passed |
| Backend pytest, Windows / Python 3.12 | 159 passed |
| Ruff lint and format (both platforms) | Passed |
| Bandit and pip check (both platforms) | Passed |
| Frontend unit tests | 24 passed |
| Frontend ESLint and TypeScript/Vite production build | Passed |
| Chromium regression and report flows | 11 passed |
| M4 agent browser regression flows | 2 passed |
| npm audit --audit-level=high | Passed, zero vulnerabilities |

The 135 existing backend cases are preserved with 24 M5 cases. Existing frontend
monitoring assertions remain intact; the new post-Stop component has separate unit
coverage. New cases cover both scopes, automatic Stop, nonblocking new captures,
PDF text/page validity and PNG signatures, actual CSV values, empty/no-model states,
AI reuse/failed/incomplete/retrieval-failure paths, real authorized Bandit/log tool
evidence with mocked reasoning, pending approvals, SQLite restart recovery,
regeneration, deduplication, redaction, spreadsheet formulas, origin validation,
artifact binding/hash integrity and explicit export bounds.

The audit initially identified existing cross-spawn, ws and minimatch dependencies.
The committed npm lock updates within existing declared ranges resolve all reported
advisories; CI audits the committed lock without changing it. No runtime monitoring
dependency or Gemini adapter rewrite was used to hide a failure.

CI's milestone-5-report-previews artifact contains actual generated PDF/CSV examples
and mobile Reports screenshots, retained for seven days. Download it from the
successful workflow run for review. Browser checks verify graph image loading,
downloads, original-version preservation and mobile overflow. They do not establish
manual native Windows visual/PDF rendering or live Gemini success. The Vite build
retains the existing advisory about the main JavaScript chunk exceeding 500 kB.


### Readability refinement validation

The refinement preserves all 159 prior backend cases and adds 23 tests for readable
units/precision, timezone formatting, evidence references, missing/empty data,
diagnostic outcomes, detector severity/duration, ML feature units, read-only legacy
previews, PDF sections/traceability, saved AI confidence and unchanged approvals.
The new UI component adds four cases; original dashboard assertions remain.

Actual revised CI results: 182 backend tests pass on Linux and Windows; 28 frontend
unit tests, 11 Chromium regression/report tests and 2 agent browser tests pass.
Ruff lint/format, Bandit, pip check, frontend lint/build and npm audit pass; zero
npm vulnerabilities. The report-review job separately passes example-script lint/
format, real process/system capture, PDF rasterization and text bounds checks.

Visual review used generated first-page images and complete contact sheets from
both actual capture modes. It identified and corrected long appendix numbers,
lazy-image sizing/loading and excessive first-page whitespace from table grouping.
Reviewed pages have clear hierarchy, scoped KPI values, readable UTC timestamps,
titled/interpreted graphs and explicit AI/ML unavailability; all PDF text lies within
the checked page bounds. Empty end-page area is normal where the document ends;
graph/caption blocks stay together and continued tables repeat their headers.

[Review artifacts](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/47680413394/artifacts/16000134191)
contain actual application/system PDFs, page images, contact sheets, raw CSVs and
the manifest (14-day retention). Fresh CI runs regenerate example measurements,
so sample counts/values/page counts vary; layout-review.json is authoritative for
each artifact. The latest PR description links the final reviewed examples.

The selected cloud executor was unavailable; validation and capture ran in CI.
Rendered PDF pages were visually inspected here; native Windows PDF viewers and
new live Gemini responses were not tested in this environment. No AI was simulated
in the example reports and formatting required no provider call. The final Vite
bundle still emits its existing >500 kB chunk advisory. No M6 work or main merge.
