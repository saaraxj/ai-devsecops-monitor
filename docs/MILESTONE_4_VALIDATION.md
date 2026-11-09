# Milestone 4 validation

Executed in the Linux cloud workspace, 7 November 2026 UTC, with Python 3.12,
Node 24 and system Chromium. Base `1e10541` includes merged M3. Native Windows
execution and live Gemini responses are not established by these local checks.

| Command/check | Directory | Actual result |
| --- | --- | --- |
| `.venv/bin/python -m pytest -q` | backend | **100 passed** (72 previous + 28 M4), final run 13.93 s |
| `.venv/bin/python -m ruff check app tests sample_apps` | backend | Passed |
| `.venv/bin/python -m ruff format --check app tests sample_apps` | backend | Passed; 46 files formatted |
| `.venv/bin/python -m bandit -r app sample_apps -q` | backend | Passed; no findings |
| `.venv/bin/python -m pip check` | backend | No broken requirements |
| `npm test` | frontend | **14 passed** (10 previous + 4 M4) |
| `npm run lint` | frontend | Passed |
| `npm run build` | frontend | TypeScript + Vite passed |
| `npm audit --omit=dev --audit-level=high` | frontend | 0 production dependency vulnerabilities reported |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | frontend | **9 passed** (8 previous + missing-key view), 40.1 s |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:agent-e2e` | frontend | **2 passed**, final run 19.5 s |
| Actual Bandit scan from both-mode multi-step workflow tests | backend | Parsed actual eval finding on dedicated temporary Python source |
| Actual isolated Semgrep 1.184.0 scan with bundled local rules | backend | Completed; one parsed `python-eval` finding at `sample.py:1`, no scanner errors |
| `git diff --check` | root | Passed |
| `git diff origin/main -- docs/CODEX_PROJECT_SPEC.md` | root | Empty; master unchanged |

## What was exercised

- Actual LangGraph orchestration for both mode namespaces, multiple Gemini selection
  rounds, prior-result-dependent tool selection, fixed tool budgets and transitions.
  Gemini responses are mocked exclusively in tests; production uses the real SDK.
- Actual selected-session metrics, M3 analytics/anomalies, authorized log reads,
  real Bandit invocation, evidence IDs, structured hypotheses and persisted history.
  Anomaly snapshots survive M3 delete/recreate reruns.
- Real process inspection denial/exit/reuse handling; malformed/extra tool arguments,
  unauthorized aliases/paths/actions, source symlinks, oversized files, missing scanner,
  secret redaction, scanner environment isolation, timeouts and output caps.
- Approval/rejection in both modes, no pre-approval execution, backend argument/action
  revalidation, expiry, duplicate/conflicting decisions, actual bounded follow-up,
  pending-approval persistence across restart and history reopening.
- Missing/invalid configuration, provider exceptions/timeouts/malformed results,
  fabricated evidence references, queue/tool bounds and origin restrictions.
- SDK adapter construction with native tool binding + structured output, without
  making a paid/external Gemini request or requiring a real API key.
- React configuration/error states, mode/selection, evidence links, qualified
  hypotheses, approval/expiry controls and actual-result rendering.
- Browser regressions capture actual process/system samples, train the M3 baseline,
  evaluate held-out data, render charts, Stop/replay and recover backend failures.
  The additional test-only provider browser entry point verifies multi-step
  investigations, explicit approval/rejection, actual follow-up, SQLite history after
  reload, no browser runtime errors and desktop/mobile rendering.

## Issues found during validation

- Large real host disk inventories initially exhausted the tool payload before its
  CPU/RAM/network samples. System evidence now retains aggregate measurements and
  caps/omits detailed inventories explicitly; a 500-device regression and the real
  system browser flow both pass. Original capture records remain complete.
- Real Semgrep progress on stderr initially invalidated the combined JSON output.
  Machine-readable stdout and progress stderr are now drained separately under a
  combined output cap. A regression test and the actual scanner smoke test pass.
- Default sandbox permissions prevented local test networking; backend/browser
  suites were rerun with the environment's permitted runtime access. A stalled
  sandbox-only pytest process was stopped; the reported results are completed runs.

For the optional scanner smoke test, Semgrep was installed in a separate temporary
venv, outside application dependencies. The application venv called
`scan_source(owned_source, "semgrep", AgentConfig(semgrep_executable=absolute_path))`
using a dedicated temporary `sample.py` containing `value = eval(input())`. It did
not execute that file. Local rules/metrics-off settings and parsed file/line/rule
were verified. This temporary installation is not required by the regular tests.

## Remaining limits

- No Gemini key is configured in this cloud environment, and the current network
  allowlist does not include the Gemini API host. No live response, quota or model
  availability is claimed. The configured production adapter is real; missing-key
  behavior and deterministic provider failure paths were verified. Configure the
  backend key and permitted connectivity to perform the documented live demo.
- Native Windows process permissions, optional counters, junction handling and
  scanner cleanup require native validation. CI retains Windows/Linux backend
  jobs, but local Linux success is not a Windows result. Native Windows Semgrep
  availability varies; missing/incompatible scanners fail honestly. Bandit and
  normal monitoring remain usable without it.
- Vite retains the existing non-failing >500 kB bundle warning (charts are bundled).
  No bundle-size suppression was added. Dependency compatibility and the npm
  production audit passed; this is not an exhaustive vulnerability assessment.
- AI evidence references establish source provenance, not factual entailment or
  causation. Pattern-based redaction cannot identify every private datum. Active
  investigations are interrupted on restart; only pending approvals are resumable
  through durable revalidation, and approved actions are never automatically replayed.

M1–M3 APIs/tests remain preserved. No M5 report/PDF or M6 feature was implemented.

## PR browser-check follow-up — 9 November 2026

The browser job on original head `45ad450` failed at the analytics completion
assertion. Selecting the already auto-selected session cleared its analysis without
changing the effect's session dependency, so the UI stayed on `Analysis: loading`.
A new unit regression reproduced this failure before the fix. The selection handler
now preserves the loaded result for an unchanged session. The real-data browser test
explicitly waits for auto-selection/loading before reselecting the same ID, covering
the CI ordering without increasing timeouts. Its mobile assertion also waits for
Recharts' asynchronous resize while preserving the original no-overflow condition.

Fresh frontend validation: **15 unit tests passed**, lint/build passed, all
**9 regression browser tests passed** (39.3 s), and **2 agent browser tests passed**
(15.0 s). The original run's Linux/Windows
backend and frontend CI jobs passed; the browser failure was isolated to this UI
flow. No backend, scanner, dependency or master-spec changes were needed.
