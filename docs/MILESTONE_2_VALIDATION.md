# Milestone 2 validation

Executed on 5 November 2026 in the Linux cloud workspace using Python 3.12 and
Node 24. Windows execution is not available here. The user's Windows verification
of Milestone 1 is preserved; these results concern the extension and regressions.

| Command | Directory | Actual result |
| --- | --- | --- |
| `.venv/bin/pytest -q` | backend | 46 passed (30 original + 16 new), 3.70 s |
| `.venv/bin/ruff check app tests` | backend | Passed |
| `.venv/bin/ruff format --check app tests` | backend | Passed, 25 files |
| `.venv/bin/bandit -r app -q` | backend | Passed, no findings |
| `.venv/bin/python -m pip check` | backend | No broken requirements |
| `npm run lint` | frontend | Passed |
| `npm test` | frontend | 7 passed (4 original + 3 new) |
| `npm run build` | frontend | TypeScript and Vite passed |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | frontend | 6 passed (4 original + 2 new), 15.2 s |
| `git diff --check` | root | Passed |
| `git diff origin/main -- docs/CODEX_PROJECT_SPEC.md` | root | Empty: master specification unchanged |

## Coverage

- All existing process-discovery, creation-time, collection, permissions, lifecycle,
  persistence, WS, shutdown and restart tests remain intact and pass.
- Deterministic multi-interface counter fixtures verify actual elapsed-time rates,
  sums, reset/wrap handling, changed devices, missing counters, invalid intervals,
  zero activity and recovery without invented deltas.
- CPU fixtures verify priming, guest-time exclusion, idle/iowait semantics and RAM
  fields. Unsupported Windows busy-time values remain null.
- Permission-denied/unimplemented sources and a simulated drive-not-ready condition
  preserve accessible volumes/other sources. API tests persist warnings and nulls.
- A pre-M2 database containing process sessions and metrics is initialized twice.
  Its columns/data are unchanged, while the new system tables are created.
- Real psutil/SQLite/WS system tests verify Start reuse, cursor pagination/replay,
  final Stop capture, repeatable Stop, namespace isolation, durable deltas, immediate
  Stop, graceful shutdown and interrupted-session recovery.
- Frontend tests cover PID-free system controls, unavailable measurements, backend
  errors/recovery and mode selection. Existing application tests remain unchanged.
- Chromium drives both real services and verifies host CPU/RAM/network/disk charts,
  capture continuing across mode changes, Stop persistence, historical replay,
  backend failure states, and responsive layout at 390 px. No fabricated telemetry
  is fed to connected browser flows. Isolated failure tests explicitly abort requests.

## Issues resolved during verification

- SQLAlchemy reflection produces distinct type objects: migration assertions compare
  complete column metadata with normalized type names, rather than object identity.
- Mounted views initially caused the new system interval label to match an existing
  process test's partial label selector. The system label is now distinct; the
  original process test and assertion were not changed.

## Limits and follow-up

- Native Windows Milestone 2 testing is pending. Existing CI runs backend tests on
  Ubuntu and Windows, but local success does not establish a CI result.
- Windows disk counters/busy time and unready drives may be unavailable. The
  application persists nulls/warnings, continues other collection, and changes no
  Windows configuration. Optional Event Logs/Performance Monitor are not required.
- Visible network adapters and layered disk devices can double-count physical I/O.
  All aggregates are explicitly system-wide, never attributed to a selected PID.
- Unknown reset/wrap amounts and intervals with missing/changed devices are not
  reconstructed. Totals are known-interval sums, marked partial after coverage loss.
- Slow mounted storage can increase capture overhead. Rates use monotonic elapsed
  time and the actual interval is persisted. Keep one backend worker.
- Existing non-failing warnings remain: Starlette's httpx TestClient deprecation
  and the Vite chart bundle exceeding 500 kB (~681 kB uncompressed).
- Milestone 3 analytics/anomalies and all subsequent agent/report work are deferred.
