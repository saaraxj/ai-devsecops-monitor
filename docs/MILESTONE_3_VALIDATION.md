# Milestone 3 validation

Linux cloud workspace, 5 November 2026. Python 3.12, Node 24, system Chromium.
Native Windows M3 execution is not established by these checks. Existing M1/M2
tests and the user's Windows setup remain preserved.

| Command | Directory | Actual result |
| --- | --- | --- |
| `.venv/bin/pytest -q` | backend | 72 passed (46 previous + 26 new) |
| `.venv/bin/ruff check app tests sample_apps` | backend | Passed |
| `.venv/bin/ruff format --check app tests sample_apps` | backend | Passed |
| `.venv/bin/bandit -r app sample_apps -q` | backend | Passed, no findings |
| `.venv/bin/python -m pip check` | backend | No broken requirements |
| `npm test` | frontend | 10 passed (7 previous + 3 new) |
| `npm run lint` | frontend | Passed |
| `npm run build` | frontend | TypeScript and Vite passed |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | frontend | 8 passed (6 previous + 2 new), 43.1 s |
| `git diff --check` | root | Passed |
| `git diff origin/main -- docs/CODEX_PROJECT_SPEC.md` | root | Empty; master unchanged |

## Evidence

- Deterministic fixtures test sample/time-weighted statistics, p95/peaks, nulls,
  time-window means, insufficient short captures, counter resets and elapsed rates.
- Both mode rule pipelines test CPU spikes/sustained episodes, severity and
  deduplication, measured memory growth, scope-specific thread/network/disk rules,
  missing sources and irregular interval breaks.
- Both ML pipelines train independent 100-tree forests on fixed-seed normal
  fixtures, cold-load persisted artifacts and score held-out anomalies. Tests
  reject source/window overlap and known high-severity training sessions, handle
  insufficient baselines and missing features, and refuse corrupt artifacts.
- API tests persist mixed rule/ML evidence and scores, validate namespace/config,
  paginate findings, and prove stable identical results on repeated analysis.
  Training confirmation/status and asynchronous failures are exercised.
- Real process/system Stop tests wait for automatic completed analysis. Legacy
  migration runs twice, preserves original fields, and leaves old I/O columns null.
- All five bounded workloads execute in short automated tests using only owned
  temporary files/fixed loopback traffic, verify cleanup, and reject unsafe limits.
- Frontend tests verify historical summaries, anomalies, model fallback, config
  reruns, explicit baseline training, mode selection and backend failure states.
- Chromium captures >=50 actual process samples, trains through the UI, evaluates
  a new non-overlapping capture, and checks scores/readiness, charts and mobile
  layout. A separate real system capture supplies historical analytics and rate
  graphs. Original process/system capture and error-state flows still pass.

## Issues found and resolved

- skops requires explicit numpy.dtype and sklearn Tree type trust for these
  internally generated forest artifacts. Added a fixed allowlist and SHA-256
  integrity validation, with no external model import endpoint. Failed/incompatible
  artifacts fall back to rules; trusted types are never taken from client input.
- Browser tests initially found old preview services occupying their strict ports.
  Stopped the prior services (no active captures) and tested the new code using
  isolated Playwright-managed services.
- Cumulative process I/O remains optional and is measured only for new samples;
  old sessions are not retroactively given invented values.

## Limits

- Native Windows verification and GitHub Actions results are separate. Optional
  counters, file caching and loopback visibility can differ; demonstration thresholds
  are examples and do not guarantee a flag on every machine.
- Baseline normality still requires user judgment. High/Critical rule screening,
  source/window exclusion and deterministic seeds reduce misuse but do not establish
  ML accuracy. No precision/recall benchmark is claimed. Scores are model-specific.
- Analysis/training limits are explicit (100,000 samples/corpus); charts downsample
  over 1,000 points. No missing value becomes a fabricated measurement.
- Existing non-failing Starlette TestClient deprecation and Vite >500 kB chart
  bundle warnings remain. No Gemini agent, approvals or PDF/report feature was added.
