# Monitoring API

Analytics adds `/analytics`, `/anomalies`, and POST `/analyze` to both session
namespaces, plus model readiness/training at `/api/analytics/models/{process|system}`.
See [API and measurement methods](TECHNICAL_REFERENCE.md#analytics-and-baseline-methods) for request
bodies, asynchronous states, limits and model provenance.

## Analytics and baseline training

Replace `{prefix}` with `/api/sessions` for application mode or
`/api/system/sessions` for system mode. A record cannot cross mode namespaces.

| Method / route | Contract |
| --- | --- |
| GET `{prefix}/{id}/analytics` | Analysis status, applied configuration, summary/series, ML state/reason and errors |
| POST `{prefix}/{id}/analyze` | Optional rule-override JSON; asynchronously creates/replaces analysis for a terminal capture |
| GET `{prefix}/{id}/anomalies?offset=0&limit=100` | Saved findings; limit 1–1,000 |
| GET `/api/analytics/models/{mode}` | Current model readiness, metadata and latest training status |
| POST `/api/analytics/models/{mode}/train` | Explicit normal-source training; mode `process` or `system` |

Example training request (replace the placeholder with a real completed source ID):

```json
{"session_ids":["normal-capture-id"],"confirm_normal":true,"contamination":0.05,"seed":42}
```

Select 1–20 source IDs. Confirmation must be true; contamination is 0.001–0.1 and
seed is an integer from 0 through 2^32−1. Training is asynchronous; poll model status.
A concurrent same-mode training request or analysis of a running capture returns
409. Unknown records return 404; invalid inputs return 422. See technical methods
for usable-row, source-normality, sample-bound and overlap exclusions.

Example analysis override (all omitted keys retain defaults):

```json
{"cpu_high_percent":80,"cpu_sustained_seconds":5}
```

## System endpoints

Existing process endpoints and response schemas below are unchanged. System
sessions use their own identity, history and metric tables; no synthetic PID is
assigned. All browser-origin restrictions apply equally to both modes.

| Method / route | Behavior |
| --- | --- |
| GET `/api/system/info` | System-wide scope, visible interfaces/up state, mounted storage and availability warnings |
| POST `/api/system/sessions` | Start/reuse system session; body `{"sample_interval_seconds":1}` (0.2–60); no PID |
| GET `/api/system/sessions?offset=0&limit=50` | Paginated system history, same bounds as process history |
| GET `/api/system/sessions/{id}` | Mode, interval, timestamps/state/error, baseline_counters, counter_totals and counter_coverage |
| POST `/api/system/sessions/{id}/stop` | Capture/commit final sample, then mark stopped; idempotent |
| GET `/api/system/sessions/{id}/metrics?after_id=0&limit=200` | Persisted system samples, same cursor contract and limits |
| WS `/ws/system/sessions/{id}?after_id=0` | Shared typed metric/session_status/error replay contract |

System samples contain UTC timestamp, actual elapsed_seconds, overall/per-core CPU
percent, RAM total/used/available bytes and percent, network bytes/packets/errors/
drops, upload/download bytes per second, disk read/write bytes/operations and bytes
per second, optional disk_busy_percent, raw interface/device maps, storage capacity,
session_deltas and warnings. All unavailable numeric fields are null. Storage
used_percent measures capacity, not I/O utilization. Disk busy is an average of
visible device busy-time deltas when every device supports them.

Session baseline_counters retains initial raw interface/device values. counter_totals
and each sample's session_deltas contain `network` and `disk` dictionaries of known
counter deltas (bytes, packets, errors/drops or operations). counter_coverage records
missing/reset/changed/invalid intervals. After a gap, totals are partial sums of
observed valid intervals, not exact full-session traffic claims. Rates are null
across gaps; unavailable totals stay null until a valid baseline is observed.
Counters use nowrap=False so resets/wraps are detected, not guessed. Windows
unavailable counters/volumes add warnings without failing the other sources.

The two system tables are initialized additively without changing existing tables.
System shutdown commits a final sample; unclean restart marks running system rows
interrupted while preserving previously persisted measurements and deltas.
Stop queues analysis and automatic reports when configured; investigations require
an explicit request.

## Process endpoints

Base: `http://127.0.0.1:8000`. Interactive schemas: `/docs`. Intended for local use
with a single backend worker; no authentication. Browser origins other than
`FRONTEND_ORIGINS` are rejected. Requests without Origin support local CLI clients.

| Method / route | Behavior |
| --- | --- |
| GET `/api/health` | Service liveness |
| GET `/api/processes` | Visible processes: pid, name, creation time (Unix seconds), nullable username |
| POST `/api/sessions` | Start or reuse active identity; returns session, HTTP 200 |
| GET `/api/sessions?offset=0&limit=50` | Newest first; items/total/offset/limit; limit 1–200 |
| GET `/api/sessions/{id}` | Identity, interval, UTC timestamps, state, nullable error |
| POST `/api/sessions/{id}/stop` | Wait for sample commit and terminal state; repeatable |
| GET `/api/sessions/{id}/metrics?after_id=0&limit=200` | Ascending persisted samples; items/next_after_id/limit; limit 1–1000 |
| WS `/ws/sessions/{id}?after_id=0` | Replay then live updates, ordered by committed sample ID |

Start request:

```json
{"pid":1234,"process_create_time":1700000000.25,"sample_interval_seconds":1}
```

PID must be positive and fit in 32 unsigned bits; the platform may impose a lower
limit. Interval defaults to 1 and must be 0.2–60. Pass creation time
from discovery to reject stale selection; the backend captures/validates identity
even if the optional field is omitted. Unknown fields are rejected. Repeated Start
for a running identity returns its existing interval/session.

Metric units: cpu_percent = psutil process percent (can exceed 100 across cores),
rss_bytes = resident bytes, threads = count. process_status is the OS/psutil status.
Each sample has id, session_id, and timestamp in UTC ISO-8601. First CPU sample is
emitted after the priming interval. Sample spacing includes collection overhead.

WebSocket envelopes:

```text
{"type":"metric","data":<MetricInfo>}
{"type":"session_status","data":<SessionInfo>}
{"type":"error","data":{"message":"Session not found"}}
```

Initially sends committed historical samples followed by current state. Terminal
state follows all samples, then normal close (1000). Missing sessions send error
then close 1008; disallowed origins are rejected before acceptance. The stream
reads SQLite every 250 ms, bounded to 200 records per batch; it does not create
additional measurements. Reconnect with the last metric ID to avoid duplicates.
Analysis and investigation status are retrieved through their separate APIs.

States: `running`, `stopped`, `terminated` (exit/PID reuse), `error` (access denied
or collection failure), `interrupted` (unclean backend restart). Stop returns only
after pending sample persistence and state update, then analysis and automatic
reports are queued when configured.

Errors use FastAPI `detail`: 403 permission denied/browser origin, 404 unknown
process/session, 409 stale PID/concurrency limit, 422 invalid request/query.
Inaccessible processes can be omitted from discovery; null usernames indicate
unavailable metadata. Permissions may change between discovery and collection.


## Home live snapshot

| Method / route | Contract |
| --- | --- |
| GET `/api/home/snapshot` | Read-only transient host measurements and active-session metadata; no capture or persistent job is created |

`GET /api/home/snapshot` returns `scope: "system-wide"`, UTC `timestamp`, separate
`storage_timestamp`, actual `interval_seconds`, nullable `cpu_percent`, `ram_percent`,
`ram_used_bytes`, `ram_total_bytes`, `upload_bytes_per_second`,
`download_bytes_per_second`, mounted `storage`, availability `warnings`, and
`active_process_sessions` / `active_system_sessions` using the existing session
metadata schemas. CPU/network are unavailable until two valid observations occur
within 15 seconds. Null never means zero.

This additive GET reads the backend host, creates no monitoring session or job,
and never starts analysis, training, AI or reports. Host sampling is shared/cached
for five seconds; storage for 30 seconds. Active-session SELECTs run on each GET.
The response sends `Cache-Control: no-store`; existing Origin checks apply. No
snapshot is stored in SQLite. See [Home notes](TECHNICAL_REFERENCE.md#home-and-headroom) for polling, timestamps, scoring
and bounded historical activity assembled from existing endpoints.


## Saved-evidence reports

The existing `POST /api/reports` body remains `{mode, session_id, regenerate?, use_ai?}`.
`use_ai` is deprecated and accepted for compatibility; neither value initiates an
investigation. `GET /api/reports/status` always returns `new_ai_investigations: false`.
To obtain new findings, explicitly use `POST /api/investigations`, then regenerate
a report. A report can await an already-running investigation within its existing
bounded wait; it never starts or approves one.

New snapshots use presentation schema 4: six concise sections, nullable saved
scores/factors, consolidated event/baseline tables, saved hypotheses and an earlier
prioritized action plan. No saved evidence score is calculated again. Missing/legacy scores
are null, not zero. Stored v2/v3 presentations stay unchanged. A missing-presentation
preview is read-only; downloading a PDF never regenerates it.

Existing metadata/history/preview and PDF/CSV/figure routes are unchanged. The
`event_timeline`, `resource_summary`, `network_rates`, `process_io_rates` and
`disk_rates` figures use the existing artifact route where relevant. Individual
metric PNG names and raw CSV columns/values remain available. Full technical
records/reference mappings remain expandable in the dashboard, outside the concise
PDF. See [report notes](TECHNICAL_REFERENCE.md#reports-and-saved-artifacts) for source and layout bounds.

| Method / route | Behavior |
| --- | --- |
| GET `/api/reports/status` | Configuration, waits and saved-evidence-only capability |
| POST `/api/reports` | Queue/reuse a report; body `mode`, `session_id`, optional `regenerate` and deprecated `use_ai` |
| GET `/api/reports?mode=process&session_id=ID&offset=0&limit=25` | History, optional session filter, maximum limit 100 |
| GET `/api/reports/{id}` | Status, metadata and artifact references |
| GET `/api/reports/{id}/preview` | Completed saved JSON snapshot |
| GET `/api/reports/{id}/pdf` | Original PDF attachment |
| GET `/api/reports/{id}/csv` | Original raw metric CSV attachment |
| GET `/api/reports/{id}/figures/{name}` | Stored PNG |

Generation is asynchronous and rejects running captures. Poll metadata until
completed, error or interrupted. Preview/downloads require a completed report;
missing artifacts return 404 and integrity failures return 409. `mode` is
`process` or `system` and must match the session namespace.

## Investigations and approval

| Method / route | Behavior |
| --- | --- |
| GET `/api/investigations/status` | Configuration, aliases and budgets; no keys, paths or live connection claim |
| POST `/api/investigations` | Start explicitly with `mode`, `session_id`, optional `anomaly_id` and `workload_context` |
| GET `/api/investigations?mode=process&session_id=ID&offset=0&limit=25` | Filtered history, maximum limit 100 |
| GET `/api/investigations/{id}` | Status, conclusion, transitions, approval and verification |
| GET `/api/investigations/{id}/tools?offset=0&limit=25` | Ordered tool history, maximum limit 100 |
| POST `/api/approvals/{id}/decision` | Only `{"decision":"approve"}` or `{"decision":"reject"}`; backend revalidates stored authorization |

See [investigation notes](TECHNICAL_REFERENCE.md#investigations-and-evidence-support)
for evidence, bounds, human approval and privacy limitations. The running backend's
`/docs` is the complete generated schema reference.

Example explicit investigation request:

```json
{"mode":"process","session_id":"completed-capture-id","workload_context":"A bounded CPU task followed by idle recovery"}
```

`anomaly_id` is optional and must belong to the selected capture. Workload context
is limited to 2,000 characters and remains unverified user input. Provider/key
unavailability is reported by the status endpoint; a configured key is not a
successful connection probe. No report request can start this investigation for you.

Example report request:

```json
{"mode":"process","session_id":"completed-capture-id","regenerate":true,"use_ai":false}
```

`regenerate` defaults to false. Existing active work is deduplicated; generating
without regeneration can return the latest existing report. `use_ai` is accepted
only for compatibility. Status/history responses are metadata; full saved content
is retrieved separately through preview/artifact endpoints. Figure names must match
the report's stored artifact references. Downloads never accept a filesystem path.

## Development-time security audits

These routes are independent of performance sessions, investigations and report
generation. The backend accepts only configured project aliases and explicit
read-only consent; it never accepts an arbitrary path, command or fix operation.
See [security auditing](SECURITY_AUDITING.md) for prerequisites and policy.

| Method / route | Behavior |
| --- | --- |
| GET `/api/security/status` | Authorized aliases, launcher availability, threshold, configuration reason, AI configuration and limits; not a live scanner/provider health check |
| POST `/api/security/audits` | Queue one authorized audit; default HTTP 200 with its ID/status; poll that ID |
| GET `/api/security/audits?offset=0&limit=25` | Newest-first metadata history; nonnegative offset, limit 1–100 |
| GET `/api/security/audits/{id}` | Detailed coverage, scanner outcomes, findings, gate, optional AI advice and comparison |

```json
{"project":"project","authorized":true,"use_ai":false,"threshold":"high"}
```

`project` is a configured alias (1–64 letters/digits/underscore/hyphen).
`authorized` must be true; `use_ai` defaults false. `threshold` is optional and
defaults to backend policy; choices are low/medium/high/critical. Unknown fields,
including commands/executable overrides, are rejected with 422. An unconfigured or
unavailable/linked root returns 403. Another active audit returns 409; no second
worker is queued. Missing audit IDs return 404.

To re-scan, add `rescan_of` containing an existing finished audit's UUID. The same
alias and configured root are required (409 on mismatch or unfinished baseline,
404 on missing baseline). Manually apply fixes before requesting a new scan.

Workflow statuses include queued/running/completed/error/interrupted. The `gate`
is separate: passed/failed/incomplete; a completed audit can have incomplete
coverage. A known threshold breach takes precedence over incomplete coverage.
All applicable scanners must complete; no supported targets, unknown severity,
missing tools, malformed JSON, timeouts or omitted targets prevent a pass.

Findings carry actual advisory/rule IDs, aliases, scanner, severity, package and
installed/fix versions, nullable published `cvss_score`/vector/source, file/line,
advisory URL and manual advice. Null CVSS is unavailable; published zero remains
zero. Source rule severities are not CVSS scores. Unsupported AI citations/numeric
score/upgrade claims are withheld; review status is independent of the gate.

Coverage distinguishes bounded/unreadable skipped files from declared production
`scope_exclusions`. Scanner diagnostics use sanitized fixed messages and exit
codes, without raw stderr. History items omit full findings; fetch an ID for
detail. Re-scan comparisons contain new/remaining/not_observed/unverified finding
IDs and a limitation statement; absence is not proof of remediation. Interrupted
work remains incomplete after restart and is not replayed automatically.

## Standalone desktop controls

These routes are installed **only by the standalone launcher**, not ordinary
`app.main:app` development startup. They share the dashboard's loopback origin.

| Method / route | Contract |
| --- | --- |
| GET `/api/desktop/status` | Desktop capability and non-secret credential notice; never a key or user path |
| GET `/api/desktop/preferences` | Allowlisted persisted theme, motion, sidebar and optional greeting |
| POST `/api/desktop/preferences` | `{ "key": "appmonitor.theme", "value": "light" }`; supported preference names/values only |
| POST `/api/desktop/configure` | Empty object; opens a **native** credential dialog, never accepts or returns an API key |
| POST `/api/desktop/shutdown` | Empty object; requests graceful shutdown, returns 202 |

The native bootstrap establishes an HttpOnly same-site instance cookie. Browser
mutations additionally require the exact Origin and `X-AppMonitor-Desktop: 1`.
The launcher/CLI has a separate private capability for identity probes and stop;
it is not a Gemini key. Responses are not cached. Reopen through the AppMonitor
window if the browser's control session is missing or stale. See
[Windows packaging and data/security details](WINDOWS_PACKAGING.md).
