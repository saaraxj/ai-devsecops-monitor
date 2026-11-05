# Milestone 3 methods and operation

## Scope and persistence

Existing capture APIs/modes remain intact. Automatic terminal-session analysis is
queued after all samples and stopped/terminated/error state have been committed.
Two background workers handle analysis/training, independent of browser rendering.
Jobs finish during graceful shutdown; interrupted jobs show a persisted error after
restart and can be rerun. M4 agent work and M5 reporting are not implemented.

An additive startup migration creates session_analyses, anomalies, baseline_models,
and model_training_jobs. Analyses reference a real process OR system session by
foreign key. Four nullable process I/O counter columns are added to metric_samples
if absent; historical rows remain null. Required CPU/RSS/thread sampling continues
when optional process I/O is inaccessible. Preserve/back up your database before
upgrading; no reset/delete is required.

Analysis states: not_analyzed (no result), running, complete, error. Training jobs:
running, complete, error. Reruns replace current anomalies transactionally, using
stable event fingerprints; repeated identical analysis does not duplicate events.
If rerun fails, the previous result is retained alongside error status. Rule config,
generation time, summary, ML fallback reason and evidence persist in SQLite.

## Statistics

- Gauge statistics: observed mean, min/max, peak timestamp, p95, endpoint change,
  fitted least-squares slope per second and trend. A single observation has no
  measured change/slope. CPU process percent is relative to one logical CPU and
  may exceed 100; system CPU is relative to the machine and stays 0–100.
- Time mean for gauges integrates trapezoids between consecutive valid samples.
  Nulls, duplicate/reversed timestamps and intervals over three configured sample
  intervals break coverage. Covered seconds are reported separately.
- Transfer-rate time mean weights rate samples by their actual measured elapsed
  intervals. Cumulative counters are never averaged as throughput. System deltas
  reuse M2 known-interval totals and carry forward partial-coverage notices.
- Process I/O deltas/rates cover consecutive recorded counter observations only;
  resets/missing samples/gaps are excluded, and the unrecorded Start baseline is
  not invented. Read/write operations remain in counter_totals where available.
- Moving means use actual timestamp windows (default 5 seconds), averaging observed
  samples in that window, not filling missing data. They reset at nulls and gaps.
  Fitted trends use valid observations across the observed window with missing-data
  caveats; they are not proof of a memory leak or a future forecast.
- Sessions with zero/one samples return honest insufficient-data/null results.
  Analysis/training is limited to 100,000 rows per session/combined training corpus;
  larger jobs fail explicitly instead of silently using partial statistics. Charts
  display at most 1,000 evenly sampled points; full data informs statistics/rules.

## Default rules

All rules apply only to available metrics for their mode. Override defaults through
POST analyze or the UI JSON control. Unknown keys, non-finite/invalid values and
invalid durations are rejected by Pydantic. JSON examples use bytes, not MiB.

| Config key | Default | Behavior |
| --- | --- | --- |
| cpu_high_percent | 85 | Sustained CPU threshold, with mode-specific units |
| cpu_sustained_seconds | 5 | High event after continuous threshold coverage; Critical at twice this duration |
| cpu_jump_percent | 40 | Medium CPU spike above preceding median (>=3 prior observations) |
| baseline_window_seconds | 5 | Preceding baseline and moving-mean time window |
| memory_growth_bytes_per_second | 67108864 | Medium rapid growth based on actual pair elapsed time |
| memory_sustained_seconds | 10 | Continuous positive growth window |
| memory_net_growth_bytes | 33554432 | Minimum increase for High sustained-memory event |
| thread_change_count | 10 | Low application thread-count absolute change |
| bandwidth_bytes_per_second | 10485760 | System upload/download Medium event threshold |
| disk_bytes_per_second | 52428800 | System read/write Medium event threshold |
| rate_sustained_seconds | 1 | Minimum bandwidth/disk event duration |
| baseline_multiplier | 3 | Rate must also exceed preceding median times this multiplier when available |
| network_error_increase | 1 | Medium increase in known error/drop session deltas |

Continuous flagged observations produce one episode, rather than one alert per
sample. Gaps/nulls break continuity. Evidence records sample IDs/count, interval,
observed endpoints, thresholds/baseline method and baseline values when applicable.
Separate methods may corroborate a condition with separate findings. Memory
findings explicitly avoid diagnosing leaks. Brief CPU spikes are not Critical.

Example lower thresholds for a bounded local demonstration (use workload-appropriate
values in real operation):

```json
{
  "cpu_high_percent": 70,
  "cpu_sustained_seconds": 3,
  "bandwidth_bytes_per_second": 1048576,
  "disk_bytes_per_second": 1048576,
  "memory_net_growth_bytes": 8388608,
  "memory_sustained_seconds": 5
}
```

## Isolation Forest baseline

Explicitly select successfully stopped, predominantly normal source sessions and
confirm that choice. Known High/Critical default-rule baseline episodes are
rejected. At least 50 usable rows with variation are required. No external dataset
or Gemini service is involved. Training never runs implicitly on an evaluation run.

- Application features: cpu_percent, rss_bytes, threads.
- System features: cpu_percent, ram_percent, upload/download bytes per second,
  disk read/write bytes per second. Feature spaces and latest models stay separate.
- Keep features observed in at least half the baseline rows; require at least half
  the selected features (rounded up) per usable row. Median-impute the remaining
  missing values, then StandardScaler. Persist selected feature order, medians,
  scaler mean/scale, pipeline/library versions, source IDs/windows and row counts.
- IsolationForest: 100 estimators, random seed 42, contamination 0.05 by default,
  one worker. API allows contamination 0.001–0.1 and an explicit seed.
- Persist skops artifacts in SQLite with a SHA-256 integrity checksum. There is no
  uploaded-model/file import API. Only the explicit numpy.dtype/sklearn Tree types
  needed by this backend's own fitted forests are allowlisted; never deserialize
  an external/untrusted model. Library/pipeline incompatibility or corruption makes
  ML unavailable and retains rule-based results.
- Reuse cached/persisted artifacts for inference. A source session or a capture
  overlapping any source window is excluded, preventing direct train/test leakage.
  Collect a new non-overlapping evaluation capture after the baseline has ended.
- decision_function < 0 is an outlier. Consecutive flags are grouped; Medium ML
  findings store the minimum episode score, its timestamp/observed feature values,
  model ID and explicitly imputed feature names. A score is not a root cause or
  probability, and scores across modes/models are not directly comparable.
- Baseline absence, insufficient inference features and unsupported artifacts have
  explicit reasons. No trained model is required for deterministic analysis.

## API

Use `/api/sessions/{id}` for process sessions or `/api/system/sessions/{id}` for
system sessions. Added suffixes:

| Method/suffix | Result |
| --- | --- |
| GET `/analytics` | Status, config, summary/series, ML state/reason, error, generation time |
| POST `/analyze` | Optional rule-config JSON, asynchronously creates/replaces analysis |
| GET `/anomalies?offset=0&limit=100` | Paginated persisted evidence, severity, method and score; limit 1–1,000 |

`GET /api/analytics/models/{process|system}` returns readiness, persisted training
status/error and preprocessing metadata. POST to that URL's `/train` suffix:

```json
{"session_ids":["completed-normal-session-id"],"confirm_normal":true,"contamination":0.05,"seed":42}
```

Training is asynchronous; poll model status. Another concurrent training request
for the same mode returns 409. Running captures cannot be analyzed/trained (409);
unknown IDs/mode namespace mismatches return 404; invalid configuration returns 422.
The original localhost/origin restrictions apply. No sensitive diagnostic tools,
AI execution, arbitrary commands, report exports or new privileges are exposed.

## Windows-compatible controlled demonstrations

Start both services using README PowerShell instructions. In another terminal,
from the repository root, run one bounded workload:

```powershell
py -3.12 backend/sample_apps/workloads.py normal --warmup 0 --seconds 70
py -3.12 backend/sample_apps/workloads.py cpu --warmup 10 --seconds 20
py -3.12 backend/sample_apps/workloads.py memory --warmup 10 --seconds 30 --mib 64
py -3.12 backend/sample_apps/workloads.py network --warmup 10 --seconds 20
py -3.12 backend/sample_apps/workloads.py disk --warmup 10 --seconds 20
```

The script prints its real PID. Select it for application tests, or start a system
capture for network/disk. Capture during warmup to obtain a preceding baseline;
Stop after the workload and inspect Analytics/Anomalies. Use the demonstration
thresholds above if defaults exceed this deliberately small workload. Train on the
normal capture with >=50 measured rows, then evaluate a separate later workload.

Limits: each run accepts 1–120 seconds plus 0–60 seconds warmup, one CPU-bound
Python thread, at most 64 MiB growth, one fixed 1 MiB temporary disk file, or one
64 KiB loopback HTTP request per 10 ms. Files/server/connections are cleaned up;
Ctrl+C stops work. No user path is accepted and no external network is used.

Windows caveats: cached reads may not reach physical disk; optional process/disk
counters can be unavailable, and loopback traffic may not be exposed by every
adapter. A single busy core may be a small fraction of system CPU. Do not promise
that each scenario must exceed every default threshold. Verify actual counters and
scope before interpreting findings. No counter configuration/elevation is applied.
Linux cloud verification does not replace native Windows validation.
