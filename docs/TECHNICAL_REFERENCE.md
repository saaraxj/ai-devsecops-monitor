# Technical reference

Implementation methods, interpretation rules and resource bounds for AppMonitor AI.
For installation and the product workflow, use the [project README](../README.md).
For payloads and routes, use the [API reference](API.md); executed checks are recorded
in [verification](VERIFICATION.md). This reference describes current behavior,
not proposed features.

## Project requirements and scope

The original project addresses two connected problems: preserving application,
system and network performance evidence, and investigating anomalies with an
autonomous agent whose tools, evidence and permissions can be inspected.

The monitoring requirement is a reusable system that attaches to running processes
by PID, independently monitors the host, retains measurements for a Start/Stop
interval, displays live graphs, detects anomalies, computes statistics, supports
AI investigation and produces downloadable reports and historical sessions.

The DevSecOps requirement is a stateful agent that receives an anomaly, selects
diagnostic tools, retrieves metrics and authorized logs/source evidence, correlates
findings, recommends corrective actions, requests human approval for follow-up and
records verification. Genuine tool calls and persisted execution evidence are
required; a single summary prompt does not satisfy this objective.

| Requirement | Implemented contract |
| --- | --- |
| Application and host monitoring | Separate process/system captures; PID plus creation-time identity; supported CPU, memory, thread, network and disk measurements. |
| Persistent sessions | Timestamped samples, target/state, collection errors, analysis, investigations, approvals and reports survive restarts. Browser disconnection does not stop capture. |
| Analytics and anomalies | Time-aware statistics, configurable duration-based rules and explicitly trained, separately scoped Isolation Forest baselines; no fabricated missing values or causal claims. |
| Agentic investigation | Gemini/LangGraph native tool selection, closed tool registry, bounded evidence and redaction, cited hypotheses and saved audit history. |
| Human control | Backend-enforced approval for a small read-only follow-up capture. Arbitrary shell commands, disruptive remediation and automatic project edits are intentionally excluded. |
| Evidence-based reports | Automatic saved-evidence PDF/CSV after terminal captures; report history and immutable artifacts. AI investigation is explicit, never automatically triggered by Stop or report generation. |
| Development-time security | Explicitly authorized projects, actual dependency/source scanners, shared severity gates, optional remediation advice, manual fixes and re-scans. |
| User experience | Responsive dark/light views, units and scope labels, keyboard navigation, visible loading/error/empty/unavailable states and actual measurements throughout. |
| Portability and privacy | One local FastAPI worker, React dashboard, SQLite, Windows standalone packaging, backend-only keys and graceful operation without Gemini or optional scanners. |
| Reproducibility | Bounded CPU/memory/thread/loopback/disk/log demonstrations, tests and separate real/mocked/manual validation records. |

The original design also considered native Windows Event Logs/performance-counter
integrations and disruptive approved actions. Those are not implemented capabilities.
Basic monitoring needs no target source changes and does not provide function-level
profiling, exact per-process network attribution or application HTTP latency without
additional instrumentation. Optional external datasets are not startup requirements.
See [API contracts](API.md), [demonstrations](DEMO_GUIDE.md), [security setup](SECURITY_AUDITING.md)
and [recorded validation](VERIFICATION.md) for the delivered behavior and its limits.

## Current implementation and limits

Application release identity is 1.1.0 (`app.__version__`, frontend package metadata,
launcher, OpenAPI and build manifest). Stored ML pipeline/report/evidence versions
remain independent, preserving historical interpretation and artifacts. See the
[Windows packaging guide](WINDOWS_PACKAGING.md) for builds, upgrades and checksum verification,
and [verification records](VERIFICATION.md) for executed checks and release provenance.

Application and System & Network monitoring, analytics/rules/Isolation Forest,
bounded Gemini/LangGraph investigations, immutable reports, Home, the dedicated
DevSecOps audit workspace and the Spectrum Console UI are implemented. There is one local operator and one backend worker,
with up to eight application captures and one system capture. SQLite grows with
retained samples, model artifacts and report versions; no automatic pruning is
claimed. Back up the database before upgrades; additive initialization preserves
existing history. Keep source credentials backend-only in a local `.env`;
the packaged Windows launcher uses its native DPAPI credential flow.

Measurements describe the backend computer. Process CPU is relative to one logical
CPU and can exceed 100%; host CPU is 0–100%. Host network/disk aggregates are not
per-process attribution. Visible adapters/layered devices may double-count physical
I/O. Unknown counters, device changes, resets and gaps retain availability/partial
coverage notices. Storage percentages describe capacity, not I/O utilization.
Native Event Log collection, function profiling and application request latency
are not implemented. No administrator privileges or system changes are required.

## Analytics and baseline methods

Stop commits final measurements before queuing asynchronous analysis and reports.
Analysis/training use two workers and persist status/errors. Interrupted jobs can
be rerun; a failed analysis rerun retains the previous result. Rules and ML findings
are separate, persisted evidence, not proven causes.

- Gauges expose valid-sample mean, min/max, P95, peak time, endpoint change and
  fitted slope. A single sample cannot establish change or trend.
- Gauge time means integrate valid adjacent trapezoids. Nulls, duplicate/reversed
  timestamps and gaps over three sampling intervals break coverage. Rate time
  means weight actual elapsed intervals. Cumulative counters are not throughput.
- Known counter totals exclude missing/reset intervals; they are partial after
  coverage loss. Process I/O starts from recorded counter pairs, not an invented
  unrecorded baseline. Historical missing I/O stays null.
- Analytics moving means use actual timestamp windows (default five seconds).
  This differs from the explicitly labelled optional live-chart five-sample mean.
- Analysis/report jobs and the combined training corpus are limited to 100,000
  rows. Statistics use full bounded data; charts show at most 1,000 selected points.
  Empty/one-sample captures expose insufficient data rather than fabricated trends.

Default rule configuration (bytes and seconds, configurable per analysis):

| Key | Default |
| --- | ---: |
| cpu_high_percent | 85 |
| cpu_sustained_seconds | 5 |
| cpu_jump_percent | 40 |
| baseline_window_seconds | 5 |
| memory_growth_bytes_per_second | 67108864 |
| memory_sustained_seconds | 10 |
| memory_net_growth_bytes | 33554432 |
| thread_change_count | 10 |
| bandwidth_bytes_per_second | 10485760 |
| disk_bytes_per_second | 52428800 |
| rate_sustained_seconds | 1 |
| baseline_multiplier | 3 |
| network_error_increase | 1 |

Continuous flags form episodes, split at gaps/nulls. Memory growth does not prove
a leak. Example workload thresholds must be labelled as demonstration overrides.

Train explicitly on successfully stopped, predominantly normal captures. Known
High/Critical default-rule baseline episodes are rejected. At least 50 usable
rows with variation are required; baseline normality still needs operator judgment.
Process features are CPU/RSS/threads; system features are CPU/RAM/network/disk rates.
Models and feature spaces remain separate. Features require at least half-row
availability and usable rows at least half-feature availability; remaining values
are median-imputed and standardized. Defaults: 100 trees, seed 42, contamination
0.05 (allowed 0.001–0.1), one worker.

Internally fitted skops artifacts, checksums, library/pipeline versions, feature
order, medians/scaler and source windows are persisted in SQLite. There is no
external model import API; never load an untrusted model. Corruption/incompatibility
leaves rule analysis usable. Source captures and overlapping evaluation windows
are excluded. Collect a later non-overlapping capture for evaluation. Negative
`decision_function` scores flag outliers, not causal certainty or probability.
No real-world classifier accuracy benchmark is claimed.

Both session namespaces support `GET /analytics`, `POST /analyze`, and paginated
`GET /anomalies` suffixes. `/api/analytics/models/{process|system}` exposes status;
POST its `/train` suffix with `session_ids`, `confirm_normal: true`, optional
`contamination` and `seed`. Running captures cannot be analyzed/trained; invalid
configuration is rejected. Existing APIs retain full records beyond display bounds.

## Investigations and evidence support

Start investigations explicitly for a completed capture, optionally a saved
anomaly, with up to 2,000 characters of unverified workload context. Opening pages,
stopping a capture and generating reports do not start paid AI requests.
Production uses `app.main:app`; mocked reasoning is restricted to test entry points.

The LangGraph workflow collects evidence, lets Gemini select validated tools,
returns matching native tool responses, validates structured conclusions, and
persists findings, tool records, transitions, approvals and verification. Native
messages/signatures remain in memory only. Restart interrupts active jobs without
replaying actions; pending proposals remain decidable until expiry.

Tools are a closed registry: selected-session metrics/anomalies, PID-and-creation-
time process inspection, operator-aliased logs/source scans and fixed integrity
checks. Full-window scalar evidence adds temporal thirds, patterns and up to three
strong paired relationships. Phase inference needs at least nine observations and
80% availability; correlations need at least eight pairs, 80% coverage, variation
and absolute Pearson r of at least 0.7. Gaps/out-of-window data suppress inference.
Original fitted-model means/scales explain baseline deviations; they are not
feature importance, SHAP, raw-baseline quantiles or proof of causation.

Default limits: two workers, eight queued/running jobs, four selection rounds,
eight diagnostic calls, 150 seconds overall, 30 seconds per AI request, one retry,
20 seconds per scanner and 8,192 output tokens (validated range 256–32,768).
Tool output is capped at 20,000 encoded characters with explicit truncation.
Logs read at most 16 KiB/200 lines. Scanner snapshots cover at most 128 supported
source files, 1 MiB total, 64 KiB each and 1,000 visited directories; output is
limited to 2 MiB/100 findings. Links/traversal/credential locations are denied.
Scanner subprocesses use fixed argv, local rules and an isolated environment.
Bandit is a development dependency; Semgrep is optional and should be installed
separately. Native Windows Semgrep support requires independent verification.

The only executable proposal is read-only `capture_followup`: 1–5 samples at
0.2–1 second intervals, a 15-second deadline and one-hour proposal expiry.
Explicit Approve/Reject, authorization, expiry and identity checks are enforced
by the backend. No arbitrary commands, process termination or remediation runs.
Integrity checks and follow-up readings do not establish successful remediation.

Three persisted 0–100 rubrics describe evidence support, never probabilities:

| Score | Factors and caps |
| --- | --- |
| Data Quality | Sample depth 30; scalar availability 30; valid time coverage 25; clean Stop 15. Capped by availability and in-window timestamp percentage. |
| Behavioural Interpretation | Depth 25; coverage 25; CPU/memory availability 25; temporal resolution 25 (30-second reference, at least nine samples, no gaps). Capped by core availability and in-window percentage. |
| Root Cause Evidence | Pattern 20; association with pattern 15; anomaly 10; in-window authorized diagnostic clue 10; causal verification 45. Causal credit is currently always zero, so maximum 55, also capped by Data Quality. |

Each factor earns `round(weight * clamp(fraction, 0, 1), 2)` points. The factor
sum is rounded to an integer using Python's rounding, then the stated caps apply.
Depth uses a 30-sample reference. Factors/caps/version are saved, not recalculated
when viewed. Timestamped log keyword clues are not proof of semantic relevance.
Historical captures (over five minutes old or unknown end) never imply current
machine state. Post-capture inspection is labelled separately. Old investigations
without scores keep unavailable scores.

Claims require successful cited tool IDs, bound facts, compatible numeric values
and exact diagnostic quotations. Unsupported claims remain in a separate audit,
outside accepted findings. Grouped/scientific numbers, decimal versus binary byte
units and time/rate units are distinguished. Hypotheses rank by distinct supporting
minus contradictory facts, with stable ties. These deterministic checks cannot
certify arbitrary language meaning, completeness or causal interpretation.

Redaction is pattern-based and cannot identify every private datum. Explicit
investigations send authorized redacted evidence to Gemini; authorize appropriate
sources only. SDK tracing is disabled. Missing keys/quota/provider errors preserve
monitoring and saved history. A configured key is not a verified live connection.
Use the retained diagnostic guide for current model/SDK requirements and staged
live probes; probes can consume quota and must not expose keys or raw evidence.

## Development-time security architecture

The dedicated audit service (`app/security/`) reuses AgentConfig, path authorization,
redaction, the scanner process adapter, Gemini provider and LangGraph. It is a
separate workflow from capture-based runtime investigation: configured alias +
explicit consent → private bounded snapshot → deterministic applicability →
optional Gemini scanner ordering → actual sequential scanner execution → shared
gate → optional cited remediation review. Missing model-selected tools are appended
deterministically; AI cannot waive coverage, invent authoritative CVSS or run fixes.

pip-audit reads validated pinned Python inventories without resolving/installing
dependencies; npm audit reads locked JavaScript packages without scripts or lock
generation. Bandit and local Semgrep analyze supported source patterns. Shared
`app/security/policy.py` normalizes policy outcomes for the dashboard and
`scripts/security_gate.py` in CI: 0 passed, 1 threshold breach, 2 incomplete.
Unknown severity and missing/error/partial coverage block a pass; a known breach
still fails even with other incomplete scanners. Default High includes Critical.

`security_audits` is an additive SQLAlchemy table in the same SQLite database.
It stores alias/root digest, times, workflow/scanner status, coverage, actual
findings, threshold/gate, optional review and previous-audit comparison. A unique
active key allows one global audit. History is paginated; restart marks queued/
running work interrupted/incomplete. Comparisons require the same authorized root
and mutually completed scanners; line movement alone is not a source fix.

Private subprocess HOME/cache/APPDATA, fixed argument arrays, deadlines, output
caps, process-tree cleanup and allowlisted diagnostics preserve the read-only
boundary. Windows OS environment names match case-insensitively. External CLI
launches temporarily clear/restore PyInstaller's inherited DLL directory and omit
bundled PATH/bootloader state; internal Bandit workers retain their own runtime.
Semgrep uses the private snapshot as project root with its own empty ignore file
and checks reported target coverage, so selected fixtures are not silently skipped.

Production snapshots exclude nested tests/fixtures, generated output and dependency/
virtual environments; declared exclusions are distinct from unreadable or truncated
coverage. The [security guide](SECURITY_AUDITING.md) is authoritative for supported
inventories, severity/CVSS semantics, exact Windows/POSIX setup, bounds, privacy and
troubleshooting. Optional AI review covers at most 50 findings / 20,000 encoded
characters and 20 recommendations; it is not a guarantee of complete remediation.
Audits persist separately and are not automatically incorporated into performance
PDF reports. See [API contracts](API.md#development-time-security-audits).

Implementation map: `app/monitoring` collects host/process data; `app/analytics`
computes rules/baselines; `app/agents` owns runtime investigations and shared tools;
`app/security` owns project audits; `app/reporting` snapshots performance evidence;
`app/db` holds shared persistence. Frontend pages/API clients mirror those services;
`scripts`, `sample_apps`, browser suites and `packaging` remain development utilities.

## Dependency security and maintenance

The release security review on **16 December 2026** confirmed four advisories in
the original orjson 3.13.0 dependency. PyPA/PyPI identified them without severity
or fixed versions; the linked CVE Program records publish these **CISA-ADP CVSS
v3.1** scores. They are published assessments, not AppMonitor estimates.

| PyPA advisory | Verified CVE / CISA score source | Impact | CVSS v3.1 |
| --- | --- | --- | --- |
| [PYSEC-2026-4403](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4403.yaml) | [CVE-2026-111182](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111182.json) | Hash-collision key substitution in `loads`; possible authorization-field corruption | **8.2 High** |
| [PYSEC-2026-4404](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4404.yaml) | [CVE-2026-111186](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111186.json) | Heap overflow in compact `dumps` with strings followed by numbers | **8.4 High** |
| [PYSEC-2026-4405](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4405.yaml) | [CVE-2026-111189](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111189.json) | Use-after-free decoding a released memoryview | **6.8 Medium** |
| [PYSEC-2026-4406](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4406.yaml) | [CVE-2026-120506](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/120xxx/CVE-2026-120506.json) | Heap overflow closing nested arrays in compact `dumps` | **9.8 Critical** |

The corresponding GitHub aliases are
[GHSA-8w9h-qcf8-jg86](https://github.com/advisories/GHSA-8w9h-qcf8-jg86),
[GHSA-gxwc-9pfr-x84p](https://github.com/advisories/GHSA-gxwc-9pfr-x84p),
[GHSA-xx49-6mph-j9xm](https://github.com/advisories/GHSA-xx49-6mph-j9xm) and
[GHSA-x24x-6cph-g679](https://github.com/advisories/GHSA-x24x-6cph-g679).
The review used primary PyPA files, PyPI, GitHub and CVE records because direct OSV
API access was blocked by the workspace proxy. GitHub's null-vector zero-valued
fields were not treated as a zero-risk score. The original scanner output stayed
incomplete; a separate evaluation of published CISA classifications with the same
High policy failed on three findings. No score, fix, suppression or waiver was invented.

orjson was transitive through two paths:

```text
langgraph -> langgraph-sdk 0.4.15 -> orjson >=3.11.5
langchain-core -> langsmith 0.16.10 -> orjson >=3.9.14 (CPython)
```

At review time, [upstream orjson](https://github.com/ijl/orjson/releases/latest) and
[PyPI](https://pypi.org/pypi/orjson/3.13.0/json) offered no verified patched release.
Downgrading did not resolve all four: 4403 covered 2.0.10–3.13.0 and 4405 covered
3.5.0–3.13.0, including every then-available version meeting the SDK's minimum.
A historical Git fix followed by reintroduction in 4406 did not identify a safe wheel.

Both client maintainers instead adopted Trail of Bits' patched **meteorjson 3.13.0**:
[LangGraph SDK 0.4.16](https://github.com/langchain-ai/langgraph/releases/tag/sdk%3D%3D0.4.16),
its [merged security dependency review](https://github.com/langchain-ai/langgraph/pull/10101),
and [LangSmith 0.16.11](https://github.com/langchain-ai/langsmith-python/releases/tag/v0.16.11).
The [fork changelog](https://github.com/trailofbits/meteorjson/blob/v3.13.0/CHANGELOG.md)
and [security policy](https://github.com/trailofbits/meteorjson/blob/v3.13.0/SECURITY.md)
document the fixes and input-lifetime conditions; the upstream migration retains
API/license compatibility without a database migration. Absence from an advisory
feed alone was not the basis for selecting the replacement.

Source requirements enforce SDK `>=0.4.16,<0.5` and LangSmith `>=0.16.11,<1`.
Packaging pins 0.4.16/0.16.11 and meteorjson 3.13.0. Both paths must be updated;
the clean installed/frozen graph contains no upstream orjson distribution or
compatibility shim. Existing source virtual environments can retain unused orjson
after an upgrade: recreate the development environment and re-scan, preserving
the separate application profile/database. Do not silently exclude an installed
vulnerable package. See [actual before/after validation](VERIFICATION.md#security-audit-validation).

**Maintenance limit:** meteorjson is a temporary fork with a stated security
maintenance window through **31 May 2027**. Review a maintained compatible path
before that date. This remediation does not assert that upstream orjson is fixed,
that later advisory data will be unchanged or that every future input is safe.

## Reports and saved artifacts

Reports read saved evidence only and never construct a provider, start an
investigation, approve an action or recompute scores. `use_ai` and `REPORTS_USE_AI`
are compatibility inputs; status advertises `new_ai_investigations: false`.
An already-running investigation may be awaited within the configured bound.
For new findings, explicitly investigate, then regenerate.

Presentation schema 4 has six sections: Intelligent Executive Summary; AI Findings
and Root Cause Analysis; Prioritized Action Plan; Performance Trends and Anomaly
Timeline; Consolidated ML and Rule-Based Findings; Key Statistics and Diagnostic
Limitations. Typical complete fixtures take 5–8 pages, not a hard page cap.
Unique findings and verification steps are not discarded to hit a page target.

Events group by detector/severity/kind/metric set with exact membership and source
references; timeline gaps remain gaps. Equivalent actions merge conservatively,
preserving distinct reasoning, benefits and verification. Original baseline
comparisons and saved priorities remain authoritative. No new causal certainty is
created. Full redacted snapshots, original facts, metadata, withheld claims and
approval records remain expandable in the dashboard. CSV retains original precision.

PDF, CSV and PNG artifacts are immutable SQLite BLOBs with SHA-256 verification.
Regenerate creates a new version. Saved v2/v3 layouts and original downloads remain
unchanged; a missing presentation can receive a read-only preview with a legacy-PDF
notice. Downloads never accept client filesystem paths. Null CSV values are blank;
spreadsheet formula strings are escaped without changing negative numeric values.
Readable units use binary bytes and explicitly UTC timestamps.

Reports include up to 500 anomalies, 100 bounded tool records, 32 last-observed
volumes and 1,000 chart points; each artifact is limited to 32 MiB. Limits and missing
sources are disclosed. Original individual graphs remain alongside combined plots.
One active report per mode/session is deduplicated; two workers share a 32-job queue.
Restart marks incomplete jobs interrupted; no distributed retry queue is claimed.

Retained report settings: `REPORTS_AUTOMATIC`, `REPORTS_ANALYSIS_WAIT_SECONDS`
(default 60, allowed 0.1–180) and `REPORTS_AI_WAIT_SECONDS` (default 60, 0–180).
Invalid optional configuration disables affected jobs with a reason. Missing AI,
ML or empty captures produce useful deterministic reports with explicit limits.

For real example PDFs, from backend run
`python -m scripts.generate_report_examples --output-dir data/report-review`.
It records a short actual self-process/host capture, disables new AI, generates
PDF/CSV/page images/contact sheets and a layout manifest in a unique directory.
`--seconds` accepts 2–30. PDFium is a development-only rasterizer. These captures
are demonstrations, not performance benchmarks. Open PDFs in the target viewer.

## Home and headroom

Home reads transient host snapshots without creating a capture or persistent work.
`GET /api/home/snapshot` shares collection for five seconds, storage for 30 seconds,
and reads active-session metadata independently. It returns `Cache-Control: no-store`.
First/long-idle CPU/network rates are unavailable until valid counter pairs exist.
Missing/reset/device-change intervals are not reconstructed. No sampling loop starts
on backend construction. Frontend polling is sequential, five seconds normally,
ten on failures, ten-second request timeout, paused when hidden and disposed on exit.

The headroom heuristic is `round(100 - sum(weight * max(0, (usage-threshold) /
(100-threshold))))`: CPU weight 40/threshold 60%; RAM 40/70%; highest discovered
volume use 20/80%. All percentages must be valid, CPU/RAM at most 15 seconds old,
storage at most 45 seconds old, with no timestamp over five seconds in the future.
Every discovered volume must be valid; otherwise withhold the score. Network
activity earns no penalty. Labels: 80–100 Comfortable headroom; 50–79 Under load;
0–49 High resource pressure. This is UX policy, not overall PC health or security.

Sparklines retain at most 60 actual snapshots per visit. History reads 10 captures
and 25 report versions per mode, up to 100 findings for each of four recent completed
captures, then shows up to eight merged activity items. Bounds/partial failures are
visible; empty history is not an all-clear. Current insights need fresh observations;
stored findings retain their historical scope. Personalization (up to 40 characters)
is saved in browser storage only; no OS identity or login is inferred.

## Interface and design contract

The Spectrum Console interface uses nine pages with dark/light semantic tokens, local Space Grotesk, layered surfaces and
violet/cyan/teal/emerald accents. Canonical styles are `frontend/src/spectrum.css`
and `styles.css`. The production font and SIL Open Font License stay bundled.
No external font, hosted component or design service is required at runtime.

Application/system views remain mounted across navigation/themes. Live charts
retain actual time spacing, null gaps, process CPU above 100%, integer threads,
pointer/keyboard sample inspection and numeric alternatives. Pause view freezes
only visible samples; recording continues. Optional moving mean describes up to
five observed samples and preserves missing gaps. It changes no stored analytics.

Mobile navigation uses a native modal with focus containment, Escape and focus
return. Status uses text as well as color. Tables have keyboard-accessible scrolling.
Short event-driven transitions respect OS and in-app reduced motion. Saved report
graphs are never recolored into different evidence. Design fixtures, mock metrics
and generated review screenshots are unnecessary for building the application.

## Validation and diagnostic utilities

The backend scripts are supported verification utilities:

| Command from backend | Purpose |
| --- | --- |
| `python -m scripts.generate_report_examples --output-dir data/report-review` | Real short self-process/host capture, PDF/CSV generation, page rasterization and layout manifest. New AI is disabled. |
| `python -m scripts.validate_platform --capture-seconds 60` | Owned-server concurrent capture, API/resource/report timings and crash/restart preservation. CI requests 180 seconds. |
| `python -m scripts.validate_demonstrations` | Seven bounded actual workloads, measured rule results and owned-resource cleanup; writes local JSON. |
| `python -m scripts.validate_security --semgrep-executable PATH` | Actual Semgrep adapter against owned unsafe source text that is never executed. |
| `python -m scripts.security_gate --project PATH --authorized --threshold high --output data/audit.json` | Deterministic authorized project audit using the same dashboard policy; no Gemini. Output must be a new file. |

The [CI workflow](../.github/workflows/ci.yml) is configured to provision isolated
scanners and use the shared gate for its resolved backend inventory and frontend lockfile.
Install optional pip-audit/Semgrep in separate environments; follow the
[security guide](SECURITY_AUDITING.md#cli-and-github-actions) for complete audit
commands and outcomes. A standalone Semgrep exit 0 can contain findings; the
shared gate evaluates actual severity/coverage. Native support depends on the
installed distribution, and unavailable never means clean.

Native Windows/browser/PDF/printer behavior, optional counters, device permissions,
live provider stages and long-duration stability require acceptance on the intended
configuration. The [historical v1.0.0 record](VERIFICATION.md#historical-v100-release) documents the ten
user-confirmed final passes, including clean-machine testing. For future builds,
follow the [demonstration guide](DEMO_GUIDE.md). Test-only reasoning is not a live
Gemini response. A three-minute benchmark is not a soak test or SLA. The application
has no authentication; Origin checks do not make it a public multi-user service.
