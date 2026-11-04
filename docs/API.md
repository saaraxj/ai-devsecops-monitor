# Monitoring API (review milestone)

Base: `http://127.0.0.1:8000`. Interactive schemas: `/docs`. Intended for local use
with a single backend worker; no authentication yet. Browser origins other than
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
There are no anomaly/agent messages in this milestone.

States: `running`, `stopped`, `terminated` (exit/PID reuse), `error` (access denied
or collection failure), `interrupted` (unclean backend restart). Stop returns only
after pending sample persistence and state update. No reports/analysis scheduled.

Errors use FastAPI `detail`: 403 permission denied/browser origin, 404 unknown
process/session, 409 stale PID/concurrency limit, 422 invalid request/query.
Inaccessible processes can be omitted from discovery; null usernames indicate
unavailable metadata. Permissions may change between discovery and collection.
