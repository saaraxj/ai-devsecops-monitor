# First milestone validation

## Web Preview repair (4 November 2026)

The reported preview address was `index.html`. At investigation start neither
5173 nor 8000 had a listening service (both HTTP probes returned connection
refused). The previous Playwright-managed servers had exited with their test run;
they were not persistent development services. An entry-file view cannot replace
Vite's HTTP transformation of the React/TypeScript entry point.

Changes remain within Milestone 1:

- Added explicit `npm run dev:cloud` on `0.0.0.0:5173` for cloud forwarding.
  Ordinary development stays on loopback. Dev and built preview both pin 5173,
  reject silent port fallback, and proxy HTTP/WebSockets to 8000.
- The entry HTML now shows startup instructions before JavaScript mounts, rather
  than containing an entirely empty root when opened without the Vite runtime.
- Added API response-shape validation. During diagnosis an HTML response from an
  incorrectly routed API request reproduced an empty root and the browser error
  `processes.find is not a function`; it now displays a configuration error.
  This was a separately reproduced failure mode, not an observed response from
  the user's original preview, which had no running server.
- Refresh retries discovery and session history after backend recovery. Failed
  discovery clears selectable processes so Start cannot use an unavailable list.
- Documented the HTTP preview URL/port, service lifetime, and recovery steps.
- Added the missing favicon after the console check identified its 404; the final
  connected browser check has no resource or console errors.

Relevant checks after this repair:

| Check | Result |
| --- | --- |
| `npm run lint` | Passed |
| `npm test` | 4 unit tests passed |
| `npm run build` | TypeScript and Vite passed; existing bundle-size warning remains |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | 4 browser tests passed in 8.0 s |
| `git diff --check` | Passed |

Browser regressions cover entry guidance with JavaScript disabled, refused API
connections followed by recovery, an HTML API response, and genuine live sampling.
There are no fabricated monitoring samples in connected flows. Additionally,
Chromium was run against the persistent cloud dev server with FastAPI actually
stopped: the complete dashboard and connection alert rendered, Start was disabled,
and the only failed requests were the expected API 500 proxy responses. No
JavaScript runtime errors occurred. Both services were then started and kept
running independently of the test harness at frontend 5173/backend 8000; the live
browser check verified health, real processes, charts, and Stop with no console
errors or failed requests. No monitoring environment variables or API key are
required, and installed dependencies resolve successfully.

The requested browser tab is `http://127.0.0.1:5173/`, not a file preview of
`index.html`. Services remain available while this cloud workspace is running;
restart them after an environment restart using the README commands. Later
milestones have not been started by this repair.

## Original milestone validation

Executed in the Linux cloud workspace on 4 November 2026. Runtime: Python 3.12.14,
Node 24.22.1, npm 11.9.0, system Chromium. This change covers M1/M2 and the explicitly
requested live dashboard. Later analytics/agent/report milestones remain pending.

| Command (working directory) | Result |
| --- | --- |
| `.venv/bin/pytest -q` (`backend`) | **17 passed**, 2.15 s |
| `.venv/bin/ruff check app tests` (`backend`) | Passed |
| `.venv/bin/ruff format --check app tests` (`backend`) | 19 files formatted |
| `.venv/bin/bandit -r app -q` (`backend`) | Passed; no findings |
| `.venv/bin/python -m pip check` (`backend`) | No broken requirements |
| `npm run lint` (`frontend`) | Passed; zero warnings |
| `npm test` (`frontend`) | **4 passed**, one test file |
| `npm run build` (`frontend`) | TypeScript + Vite passed |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` (`frontend`) | **1 passed**, 8.6 s |
| `git diff --check` (root) | Passed |

## Evidence covered

- Process discovery sees an actual bounded Python subprocess.
- Start creates a durable identity/session; repeated Start reuses it. Invalid
  intervals, huge/negative PIDs, missing processes, and stale creation time fail
  with defined HTTP errors.
- The collector primes CPU sampling and emits real positive RSS/thread counts
  with UTC timestamps; WebSockets replay committed samples by cursor.
- Stop is repeatable, persists final state and metrics, and prevents later samples.
  Independent SQLAlchemy reads verify the on-disk data.
- Process exit, permission loss, PID reuse, graceful shutdown, and unclean restart
  have explicit behavior. Permission/reuse cases use isolated unit-test stubs.
- UI tests exercise selection, Start/Stop, duplicate stream messages, empty search,
  unavailable backend, and permission denial. Fixtures stay in test files.
- Chromium starts both real servers, monitors its live Node test runner, receives
  CPU/RSS/thread charts, stops collection, then reads persisted samples from REST.
  It checks for browser runtime errors and mobile horizontal overflow at 390 px.

## Fixes during validation

- Corrected a TypeScript test-selector option and added Node type definitions.
- Fixed a narrow-screen grid minimum-width issue exposed by the browser test.
- Bounded PID input to prevent integer overflow and made replay tests tolerant
  of legitimate additional samples on slower hosts.
- Verified terminal stream ordering: state is read before sample history so a
  terminal state can only follow the sampler's final committed metrics.

## Limitations and non-failing warnings

- Windows execution is not available in this Linux workspace. PowerShell commands
  are documented; a Windows/Linux backend CI matrix is configured but has not
  been executed by this local validation.
- Starlette warns that its httpx-based TestClient is deprecated in favor of httpx2;
  the currently installed httpx client passes all tests. No production path uses it.
- Vite warns about the single ~668 kB JavaScript bundle (~205 kB gzip), largely the
  chart stack. The production build succeeds; chunk optimization can follow.
- Default sandbox restrictions prevented local socket/test-client startup and
  proxy access. Tests and network commands succeeded with explicit tool network
  permission, preserving the configured proxy and TLS checks.
- GitHub remote read and push dry-run succeed through the configured git transport.
  The `gh` CLI authentication check fails, so any PR operation must be verified
  independently. A dry-run alone does not mean source changes were pushed.
- Database growth is not yet capped; this milestone targets local, bounded runs.
  Use one backend worker and up to eight simultaneous sessions. Monitoring shows
  the backend host, not another computer's processes.

## Review scope

Review the process identity/CPU semantics, session commit ordering, SQLite schema,
typed replay stream, dashboard state handling, and Windows instructions. The full
folder layout is present; analytics/agents/reporting and sample dataset folders
are reserved without fabricated measurements or findings. No Gemini credentials
or local databases are tracked. Stop for review before implementing later gates.
