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

Milestone 4 agents/approvals, Milestone 5 reports
and exports, Milestone 6 final integration. Do not change the master specification.

## Milestone 3 — implemented, awaiting review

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
