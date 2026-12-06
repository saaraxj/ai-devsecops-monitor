# Implementation plan

## Milestone 1 — complete

Process discovery, PID/creation-time validation, Start/Stop, CPU/RSS/thread sampling,
SQLite, live charts and history are implemented and locally Windows-tested by the
user. Preserve the existing API, tables and regression tests.

## Milestone 2 — complete, merged

Base: main at 0fae128, including the revised master specification. Inspection found
a single FastAPI session manager, SQLite/SQLAlchemy, REST/WS replay, Axios, a reusable
session stream hook and Recharts. Reuse these without rebuilding Milestone 1.

1. Add system sessions and samples with additive, repeatable table initialization;
   preserve all existing process tables and historical data.
2. Extend lifecycle/query/stream mechanics, adding /api/system/info,
   /api/system/sessions and /ws/system/sessions/{id}.
3. Collect real overall/per-core CPU, RAM, network counters, disk I/O and storage.
4. Prime on Start; calculate rates from monotonic elapsed time. Persist baseline,
   raw counters, known session deltas, and coverage errors. Null means unavailable.
   Reset/wrap/device changes rebaseline instead of inventing amounts. Capture a
   final sample on Stop. Repeated Start/Stop remain safe.
5. Add a separate System & Network mode using the existing charts/stream hook,
   with rates, cumulative counters, session totals, interfaces and storage states.
6. Add calculation, lifecycle, migration, Windows-error, frontend and browser tests;
   run existing regressions and all quality checks; document actual results.
7. Prepare a separate PR. Stop for review before Milestone 3.

Completed: additive system tables, baseline/counter deltas, real collectors,
mode-specific endpoints/history, shared WS replay, system dashboard and graceful
degradation. All 30 existing backend tests remain unchanged and pass alongside
16 new cases (46 total). Frontend: 7 unit tests and 6 real Chromium tests pass,
including the original process flow. Lint/build/security/dependency checks pass;
see MILESTONE_2_VALIDATION.md for commands and platform limits. No new dependencies
or master-specification edits. Windows M2 verification remains pending.

## Decisions and limits

- All measurements describe the backend host. Aggregate interfaces/devices are
  never labeled per-process; virtual adapters/bridges may double-count traffic.
- Invalid/missing intervals do not become zero. Totals sum known valid intervals
  and are marked partial after coverage loss. Unknown wrap widths are not guessed.
- Optional Windows disk counters may be unavailable. Recoverable collection errors
  are persisted and shown; other metric sources continue.
- Keep a single backend worker. Preserve the process concurrency limit; reuse one
  active system session on repeated Start. No AI keys/new services required.
- Linux cloud tests cannot establish native Windows success; include deterministic
  platform edge cases, Windows instructions and CI coverage.

## Deferred

Milestone 6 final integration. Milestone 5 is implemented below.
Do not change the master specification.

## Milestone 3 — complete, merged

User authorizes analytics/anomaly detection for both modes (uploaded task read in
full). Base main at 92db72a; M1/M2 are merged and must not be rebuilt. Reuse stored
metrics, additive migrations, session lifecycle hooks, shared navigation/charts.

- Add time-aware statistics, moving averages/trends and counter semantics.
- Add configurable rules with evidence, duration/gap handling and episode dedupe.
- Add separate process/system Isolation Forest pipelines; explicit predominantly
  normal completed baseline selection, no evaluation/training overlap, persistent
  safe model artifacts, preprocessing metadata and honest readiness/fallback.
- Persist analysis status and deduplicated anomalies, expose mode-consistent APIs,
  and schedule analysis automatically after terminal capture/Stop.
- Add Analytics/Anomalies views, historical selection, charts/markers, baseline
  training/readiness, and optional process I/O for future samples. Migrate legacy
  process rows additively; never invent old I/O measurements.
- Add deterministic calculation/rule/ML/API/UI tests, bounded CPU/memory/network/
  disk demonstrations, Windows instructions, and execute full regressions/checks.
- Prepare a new PR. Master specification remains unchanged; M4/M5 are excluded.

Implemented: summaries/trends/time-window means and counter semantics for both
modes, persisted rule/ML episodes, async automatic analysis, idempotent reruns,
separate baseline feature spaces with explicit normal-source confirmation and
train/evaluation window exclusion, safe internal artifacts/checksums and persisted
training status. Added nullable process I/O with repeatable legacy migration,
Analytics/Anomalies UI with historical charts/markers, and bounded workloads.
Actual validation and remaining Windows limits: MILESTONE_3_VALIDATION.md.

## Milestone 4 — complete, merged and locally Windows-tested

Base main 1e10541 includes merged M3 and the user's frontend dependency updates. Uploaded
M4 request and master agent/security/API/UI sections read. Preserve M1–M3 and the
master specification; reporting/final integration remain outside this task.

- Add bounded LangGraph evidence → Gemini selection → validated tool execution →
  iterative selection → hypotheses/recommendations → approval → verification flow.
- Persist investigations, transitions, redacted tool calls/results, proposals,
  decisions and follow-up verification. Link both session namespaces and optional
  anomaly provenance. Async workers must not block capture/analytics.
- Enforce a closed tool/action registry, schema validation and execution budgets.
  Logs and scan targets are operator-configured aliases only; no client paths,
  shell, deletion, deployment or arbitrary process termination. Scan bounded source
  snapshots with fixed Bandit/Semgrep commands and local Semgrep rules.
- Gemini credentials stay backend-only. Missing config/tools/provider failures are
  explicit unavailable/error states. No simulated production reasoning.
- Initial approved action is bounded, read-only follow-up telemetry for the selected
  session's identity/scope; no invented disruptive remediation capability.
- Reuse navigation/history styling for an AI Investigation page with real progress,
  evidence, hypotheses, approvals and verification. Add deterministic provider-mock,
  boundary/API/persistence/UI tests and preserve all existing regressions.
- Update setup, environment example, Windows demo/limitations and validation record;
  run tests/lint/build/security/dependency checks and prepare a new review PR.

Implemented: bounded LangGraph/Gemini multi-step investigations for both modes,
real validated metrics/anomaly/process/log/Bandit/Semgrep/verification tools,
backend-enforced alias/schema/identity/timeout limits, redacted SQLite evidence,
durable proposals and explicit approval/rejection with revalidated read-only
follow-up. Added AI Investigation view with source evidence, qualified hypotheses,
progress/history/verification and honest unavailable/error states. M1–M3 tests and
master spec are unchanged. Actual checks: 100 backend, 14 frontend, 9 regression
browser + 2 agent browser tests pass; Ruff/Bandit/dependency/lint/build checks pass.
Actual Semgrep local-rule smoke scan also passes. No live Gemini key/native Windows
verification in this workspace. Details: MILESTONE_4.md and MILESTONE_4_VALIDATION.md.


## Milestone 4 live Gemini compatibility follow-up

Preserve M1–M4 and the master specification. Fix native tool-history/response pairing,
explicit no-argument declarations, JSON-output selection/parsing and sanitized
stage-specific diagnostics. Update the configurable default to gemini-3.5-flash-lite
and SDK compatibility floors. Add no-key regressions and a standalone live diagnostic
for text, native functions, tool-response continuation, full Conclusion JSON schema
and the production adapter. No M5 work. The Cloud executor failed to provision for
this task: code and validation are handled through the repository/CI; no local or
live provider success is assumed. See GEMINI_DIAGNOSTICS.md for Windows commands.


### Structured-output schema follow-up on PR #7

User live Windows diagnostics confirm text/tools/continuation succeed and the old
full Conclusion schema is rejected with 400 in both structured paths. Keep the
working native protocol/model and the internal strict Conclusion model unchanged.
Use one shared conservative provider schema, add incremental and independent
schema-feature probes, and validate every generated conclusion internally before
the existing evidence/approval checks. The user subsequently confirmed successful local Windows testing, including the
latest Gemini fixes. M4 is complete; this change preserves that adapter/protocol.
See GEMINI_DIAGNOSTICS.md for exact commands.


## Milestone 5 — complete, ready for review

Base main 65e2d33 includes merged PR #7 and Gemini schema/protocol fixes. Read the
master specification (especially section 10), README, plan and M4 architecture
before extending the existing lifecycle, analytics and investigation services.
M4 completion is based on the user's local Windows confirmation, not a new live
provider claim from this environment.

- Queue reports automatically after a terminal capture/Stop in both modes.
  Wait for M3 analysis and bounded M4 findings asynchronously, using actual stored
  data and deterministic fallback when AI/ML/analytics is unavailable.
- Reuse the latest session investigation, or start the genuine M4 LangGraph flow
  when configured. Do not modify tool selection, evidence validation or approvals.
- Persist immutable versioned report snapshots, metadata, status and hash-checked
  PDF/CSV/PNG artifacts in additive SQLite tables; unique active keys deduplicate.
- Render ReportLab PDF and Matplotlib charts, scoped statistical tables, counter
  deltas, rule/Isolation Forest findings, redacted AI/tool/security evidence,
  qualified hypotheses/recommendations, approval status and explicit limitations.
- Add generation/regeneration/history/status/preview/download APIs without client
  filesystem paths. CSV contains original recorded metrics, not chart downsampling.
- Add Reports selection/history/progress/preview/download controls and post-Stop
  progress access while preserving running monitoring views.
- Test both modes, real Stop flows, AI reuse/failure/incomplete/approval safeguards,
  empty/no-model cases, artifact validity, redaction, integrity, persistence,
  duplicate jobs and regeneration. Preserve existing M1–M4 regression assertions.
- Update Windows setup and validation instructions. Master specification unchanged;
  no M6 work. See MILESTONE_5.md for bounds and actual validation record.

The selected Cloud executor failed provisioning. Repository edits use the GitHub
connector on feature/report-generation; actual execution is through GitHub Actions.
Native Windows manual UI testing and new live Gemini validation are not assumed.


Actual M5 validation: 159 backend tests pass on both Linux and Windows (all 135
existing regressions plus 24 M5 cases), 24 frontend unit tests, 11 real Chromium
regression/report tests and 2 agent browser tests pass. Ruff lint/format, Bandit,
pip check, frontend lint/build and npm audit pass (zero npm vulnerabilities).
Patched the existing cross-spawn/ws/typescript-eslint transitive dependency tree
within declared ranges after audit exposed existing advisories. CI retains M5
PDF/CSV examples and dashboard screenshots as review artifacts. Backend tests clear
inherited Gemini credentials; browser report tests disable new AI investigations,
so local regression runs cannot accidentally spend a real provider key.
The master specification and Gemini adapter/protocol are unchanged. M6 is deferred.


### M5 report readability refinement

Continue on feature/report-generation / PR #8 after the user's confirmation that
PDF generation/download works locally. Replace backend-dump presentation with the
requested ten-section stakeholder/engineer report in PDF and dashboard.

- Share a deterministic presentation document: executive summary, KPI cards,
  human labels/units/UTC times, graph interpretations, readable detector/AI/security
  findings, source confidence and practical next steps.
- Keep UUIDs, full model metadata, raw diagnostic evidence and exact audit precision
  in the appendix/detail view. Short report-local evidence references preserve links.
- Preserve old report snapshots/artifacts and CSVs; legacy previews are read-only,
  and Regenerate produces a new immutable PDF version.
- Add formatter, evidence-reference, missing-data, detector-severity, PDF and UI
  coverage; retain and rerun all prior regressions.
- Produce actual application/system captures and PDFs with rendered page images,
  automated bounds checks and visual review. Formatting adds no Gemini request.
- Follow docs/MILESTONE_5_REPORT_DESIGN.md for design, Windows commands and limits.
  Update actual validation results after CI. M6 and merging main remain excluded.


Refinement validation: all 159 existing backend regressions plus 23 new cases pass
on Linux and Windows (182 total). Frontend: 28 unit cases; Chromium: 11 regression/
report and 2 agent cases. Ruff lint/format, Bandit, pip check, frontend lint/build
and npm audit pass (zero vulnerabilities). CI generates actual application/system
PDFs and CSVs, rasterizes every page, checks text bounds and retains page images/
contact sheets for review. Visual inspection corrected numeric wrapping, graph
loading and table pagination. Formatting uses stored evidence without a new AI
request; examples disclose AI/ML unavailability. Native Windows visual checks and
new live Gemini validation remain local verification steps. Details and artifact
links: MILESTONE_5.md and MILESTONE_5_REPORT_DESIGN.md. Main remains unmerged.
