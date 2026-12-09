# Milestone 7.2 — Personalized Home Dashboard

## Base and scope

Prepared on 8 December 2026 (client timezone Asia/Calcutta) on
`feature/home-dashboard-m7-2`, created directly from freshly fetched `origin/main`
**3dddfb88ed4b0049054c06030a33d5dbbd54640f**. Verified M1–M6 implementations,
M5 reporting and M6 integration records, and that M7.1/PR #10 is merged before
starting. Reviewed the master specification, implementation plan, M7.1 design and
navigation, existing monitoring hooks, system collectors, schemas, history,
analytics/anomaly and report APIs, and all browser suites.

Home becomes the default landing page and first sidebar destination. It follows
M7.1's semantic navy/violet and light palettes, controls, cards, help, contrast,
reduced-motion support and shared shell. All work and commits use the feature
branch; delivery is an open pull request to `main`, without merging.

## User experience

- Time-based greeting uses the browser's local hour. Its optional name is now
  configured in **Settings → Dashboard Personalization**, with Save and Cancel;
  Home shows the saved greeting without an editing button. The name is saved
  locally as `appmonitor.displayName`, up to 40 characters, with explicit temporary
  storage messaging if persistence is denied. No login/OS user identity is guessed
  or transmitted to an AI provider.
- Bento cards show actual host CPU, physical RAM, mounted-volume capacity and
  upload/download rates. Gauges and counters use M7.1 motion preferences; Recharts
  sparklines show at most 60 snapshots from the current Home visit. A trend needs
  two measurements; a single point is not replaced with a synthetic history.
- Each snapshot has a measurement timestamp, live/stale/disconnected status and
  age. Storage has its own age. CPU/RAM/network values refer to the backend
  computer, which may differ from the browser's computer. Rates are not an internet
  speed test or per-process attribution. Mounted volumes are not summed because
  they may refer to the same underlying device.
- A volume selector inspects real capacity. Contextual help explains scope, units,
  freshness, missing values, the score and the difference between capacity and I/O.
- Quick actions select existing Application Monitoring, System & Network,
  AI Investigation and Reports pages. They do not start captures or investigations.
- Active captures show actual status, duration and sampling interval, including
  long-running captures outside recent history. Clicking opens the exact session
  through the existing monitoring view and stream/replay hook. Other captures
  continue; viewing one never stops another.
- Recent activity has functional All/Sessions/Findings/Reports filters and direct
  detail navigation. A report opens its exact saved version, not merely the newest
  report for that capture. Findings open the correct mode/session in Anomalies.
  Existing monitoring views remain mounted across Home and theme navigation.

## Read-only snapshot endpoint

`GET /api/home/snapshot` is necessary because existing live CPU/RAM/network samples
are attached to persisted monitoring sessions. Opening Home must not create one.
The new endpoint is additive; existing APIs and response schemas are unchanged.

`HomeSnapshotService` is independent of session collectors. It starts no thread,
loop or sampling task: construction only allocates state. A GET runs in FastAPI's
synchronous worker pool, uses a lock and shares at most one host collection per
five seconds across clients. It never invokes Start/Stop, training, analysis,
investigations, report generation, or writes to SQLite. Storage uses the existing
M2 `storage_info` reader and is cached separately for 30 seconds. No database table,
migration, dependency, provider, model, agent or existing monitoring algorithm is
changed. `main.py` only wires the additional service/router.

CPU uses differences in aggregate `psutil.cpu_times` counters, with M2's semantics:
exclude guest/guest_nice already included in user/nice; count iowait as idle. The
result is whole-host 0–100%. Network rates reuse M2's `CounterTracker` and visible
per-interface counters, divided by the actual monotonic interval. First samples,
missing sources, counter resets/wraps, network-interface changes and idle gaps longer than
15 seconds leave interval metrics unavailable and rebaseline. Observed unchanged
counters correctly yield zero. Missing measurements never become zero.

The payload includes timestamps, actual interval, CPU/RAM/rates, mounted storage,
availability notices, and existing-schema metadata for up to eight active process
captures and one active system capture (the existing supported limits). Active
metadata is queried with read-only SELECTs on every GET, separately from the
five-second metric cache, so it does not depend on recent-history pagination.
The endpoint sends `Cache-Control: no-store` and retains the existing browser-Origin
boundary. No snapshot or sparkline is persisted as capture data.

Home requests snapshots every five seconds, waiting for each request to complete;
failures back off to ten seconds. Requests time out after ten seconds. Visibility
changes pause polling, and returning resumes it. Leaving Home clears timers,
ignores old responses and aborts its current snapshot HTTP request. History polling
has its own 30-second interval and waits for its batch; navigation disposes it.
Existing bounded history clients retain their own timeouts. Refresh is a manual
retry, and old generations cannot replace the current view.

## Transparent performance score

This is a deterministic **resource-headroom heuristic**, not a scientific hardware,
security, temperature, battery or reliability diagnosis. It uses only valid real
measurements and never calls Gemini or a model.

For each factor, with percentage `u`, threshold `t`, and weight `w`:

```
points_lost = w * max(0, (u - t) / (100 - t))
score = round(100 - sum(points_lost))
```

| Factor | Weight / maximum loss | No penalty through | Full penalty at |
|---|---:|---:|---:|
| Whole-host CPU usage | 40 | 60% | 100% |
| Physical RAM percentage | 40 | 70% | 100% |
| Highest used percentage among discovered volumes | 20 | 80% | 100% |

The result is bounded to 0–100 and rounded once, after adding unrounded penalties.
80–100 is **Comfortable headroom**, 50–79 **Under load**, and 0–49 **High resource
pressure**. Thresholds/weights are explicit UX policy, not claimed universal fault
limits. A brief busy period can lower the score without establishing a problem.
Example: CPU 80%, RAM 85%, storage 90% lose 20 + 20 + 10 points: score **50**.
The in-app disclosure shows observations and individual losses so the result is
reviewable. Changing the selected storage card does not change the scoring rule.

All three factors must be finite percentages in [0,100]. Every discovered volume
must have a valid used percentage, with at least one volume. CPU/RAM timestamp must
be at most 15 seconds old and storage at most 45 seconds old. Disconnection,
missing data, invalid values or stale timestamps withhold the overall score;
available factors remain disclosed. A timestamp over five seconds in the future
also withholds it to expose clock mismatch. Network activity is shown but has no
penalty: traffic volume cannot establish pressure without a reliable capacity
baseline. Unsupported metrics therefore do not become arbitrary score deductions.

## Insights and recent-history bounds

Current insight templates use fresh measured values. CPU at/above 85%, RAM at/above
85% and storage at/above 90% produce conditional resource-pressure observations
and cautious recommendations to inspect workloads or storage first. Lower observed
CPU and measured transfer rates are reported with their actual values. These rules
do not change anomaly thresholds or claim a root cause, memory leak or security
finding. Current insights are withheld on stale data or disconnection.

Historical insights use existing persisted anomaly records and retain timestamps,
mode, detector, explanation and navigation. They explicitly say a stored finding
does not establish a current problem. Home neither reruns analysis nor trains ML.

Recent history reuses existing clients: 10 capture starts and 25 report versions
per mode. It checks the first 100 findings for each of the four most recent
completed captures within that window, merges by timestamp, and displays up to
eight items for the selected activity filter. These bounds are disclosed in Home;
empty results are not an all-clear or proof of complete anomaly coverage. Failed
history sources are disclosed independently while successful sources remain usable.
The full historical workflows and pagination are retained on their original pages.

## Validation

Executed on the Linux Cloud workspace with Python 3.12.14, Node 24.22.1 and system
Chromium. Tests use the existing configurations; browser suites run sequentially
on their own 8000/5173 services with `MPLCONFIGDIR=/tmp/appmonitor-mpl` and
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium`.

| Check | Actual result |
|---|---|
| Frontend `npm run lint` | Passed |
| Frontend `npm test` | 73 passed, including all prior 46 cases |
| Frontend `npm run build` | Passed TypeScript + Vite |
| Backend `.venv/bin/python -m pytest -q` | 204 passed, including all prior 197 cases; 73.02 s |
| Backend Ruff lint / format checks | Passed; 69 files formatted |
| `npm run test:e2e` | 17 passed, 2.0 min; 14 prior + 3 Home cases |
| `npm run test:agent-e2e` | 2 passed, 18.1 s |
| `npm run test:integration-e2e` | 2 passed, 31.8 s |
| `git diff --check` | Passed |

New tests cover score boundaries/weights/monotonicity, missing/invalid/stale/future
values, worst-volume coverage, no network penalty, cautious insights, greeting,
Home metrics/freshness/empty/disconnected states, personalization, every quick
action, active durations, activity filters and exact report versions. Hook tests
cover sequential requests, cached sample deduplication, hidden-tab pause, cleanup,
backoff and retry. API history tests establish read-only reuse and partial failures.

Backend tests cover real RAM/storage, null priming, measured zero, shared cache
under concurrent requests, separately cached storage, actual elapsed time, CPU
semantics, idle gaps/resets/unavailable sources, real active sessions and Origin
rejection. Counting all database tables before/after GETs and checking collector
tasks establishes no new persistent work. Existing regressions are retained.

Browser coverage includes the new default landing page, passive Home with no POSTs
or session-count changes, actual snapshot values, name persistence, both themes at
1440/768/390/320 px, no overflow, real simultaneous captures continuing through
Home/theme navigation, direct finding/report/session details, and failure/recovery.
The finding demonstration uses bounded real CPU work in the owned Node runner and
explicit capture-local test thresholds; it inserts no metric rows and changes no
production defaults. Existing suites retain monitoring, baseline ML/held-out
inference, AI evidence/approvals and PDF/CSV/integration assertions; tests that need
Application Monitoring now navigate there explicitly from the new landing page.
The former brand-home unit assertion now expects Home rather than Application.

A first browser run passed 16/17 cases; the new passive-Home case used an ambiguous
partial accessibility label shared by a metric card and its help button. It was
corrected to the exact region name. Visual review refined mobile history navigation
and the truthful two-sample sparkline warmup message. Fresh captures are retained
under `/tmp/m7-2-review/` (runtime review artifacts, not tracked measurements).
The full integration replay also caught ambiguous accessible names between the
Reports navigation button and the Home activity filter. Filter buttons now announce
“Show recent reports/findings/sessions”, preserving the original navigation
assertions and improving keyboard/screen-reader context. The final 17 + 2 + 2
browser cases all pass with these corrections.

## Limitations

- This score describes sampled resource headroom, not overall PC health. Brief
  spikes and demanding intentional work can lower it. Thresholds are heuristic.
- First/long-idle CPU and network observations require another valid snapshot.
  Slow/protected mounted storage can delay a snapshot; the UI exposes timestamp
  age and timeout/disconnection instead of inventing measurements. Optional
  counters remain unavailable. Frontend/backend clocks should be synchronized.
- History is deliberately bounded as disclosed above; live snapshots are transient
  and sparklines start again on a new Home visit. No automatic persistent capture.
- Native Windows/manual assistive-technology checks and new live Gemini responses
  were not performed here. Agent browser fixtures use test-only reasoning while
  actual tools/approval/follow-up/reporting remain real.
- The existing Vite >500 kB main-chunk advisory remains. No dependencies were added.
- Simple/Advanced modes (M7.3) are not implemented.
