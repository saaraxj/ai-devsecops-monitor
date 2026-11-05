# Implementation plan

## Milestone 1 — complete

Process discovery, PID/creation-time validation, Start/Stop, CPU/RSS/thread sampling,
SQLite, live charts and history are implemented and locally Windows-tested by the
user. Preserve the existing API, tables and regression tests.

## Milestone 2 — implemented, awaiting review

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

Milestone 3 analytics/anomalies, Milestone 4 agents/approvals, Milestone 5 reports
and exports, Milestone 6 final integration. Do not change the master specification.
