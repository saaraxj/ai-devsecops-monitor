<div align="center">

<img src="frontend/public/favicon.svg" width="64" height="64" alt="AppMonitor AI waveform symbol">

# AppMonitor AI

**Measure performance. Investigate with evidence. Preserve the result.**

A local application, system and network performance workspace with statistical
analytics, bounded AI diagnostic tools and versioned PDF reports.

**v1.0.0 · Windows 10/11 x64**

![Python 3.12](docs/images/badges/python.svg)
![React 19](docs/images/badges/react.svg)
![TypeScript 5.9](docs/images/badges/typescript.svg)
![FastAPI](docs/images/badges/fastapi.svg)
![SQLite](docs/images/badges/sqlite.svg)
![LangGraph](docs/images/badges/langgraph.svg)
![Gemini](docs/images/badges/gemini.svg)
![Vite](docs/images/badges/vite.svg)

[Download AppMonitor](#download-appmonitor) · [Explore the application](#application-showcase) ·
[API reference](docs/API.md) · [Testing](#testing-and-verification)

</div>

## Download AppMonitor

**[Download AppMonitor v1.0.0 for Windows x64 — AppMonitor.exe](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.0.0/AppMonitor.exe)**

The standalone application supports **Windows 10 and Windows 11, 64-bit (x64)**.
**Python, Node.js and Git are not required for end users.** You only need the
executable and a modern web browser; the backend and dashboard are bundled.

> **Publication status:** this is the planned v1.0.0 release download. The link
> becomes active after the release asset is published. These documentation changes
> do not publish a release.

### Windows quick start

1. Download `AppMonitor.exe` using the official link above once it is published.
   Save it in a folder you can keep, such as `Documents\AppMonitor`.
2. Double-click `AppMonitor.exe`. There is no installer or development environment
   to set up. First launch can take a little time while bundled files are extracted.
3. Wait for the **AppMonitor AI** window and dashboard. The launcher starts its
   local backend, checks health and opens your default browser. If the tab does
   not open, choose **Open dashboard** in the AppMonitor window.
4. Open **Application Monitoring** to select a running process, or **System &
   Network Monitoring** to monitor the whole computer, then start a capture.
   Stop the capture to review **Analytics**, **Anomalies** and **Reports** and
   download PDF/CSV results. Measurements come from the computer running the exe.
5. To quit, choose **Exit AppMonitor** in the native window or **Settings → Exit
   AppMonitor**, and wait for background work to finish. Closing only the browser
   tab does not stop recording. Closing the native AppMonitor window also requests
   graceful shutdown.

**Unsigned executable / Windows SmartScreen:** v1.0.0 is unsigned and Windows may
show **Windows protected your PC** or an unknown-publisher warning. Confirm that
the file came from this repository's official release. If you trust that source,
choose **More info → Run anyway** when offered. Do not disable Windows security
protection. If a build manifest accompanies the download, use its SHA-256 value to
check that the executable matches the tested build.

### Optional Gemini configuration and offline use

Monitoring, rule-based anomaly detection, trained-baseline inference, saved history
and PDF/CSV reports work **offline and without a Gemini key**. Training a baseline
uses your local captures. AI investigations require internet access, your own
Gemini API key and access/quota for the selected model.

Choose **Configure Gemini securely** in the native AppMonitor window; Settings
can also request this dialog. Enter your key in its masked field and choose
**Save**, then **Refresh configuration** in Settings. Follow any restart notice
if an investigation is already active. The key is encrypted with Windows DPAPI
for your signed-in Windows user. It is never entered in the browser or stored in
frontend preferences, ordinary settings or logs. No personal key is bundled.
Use **Remove saved key** in that native dialog to return to monitoring without AI.

### Your data and restarting

Captures, trained models, reports, logs and preferences persist under
**`%LOCALAPPDATA%\AppMonitorAI`**, separate from the executable. Press **Win+R**,
enter that path and press Enter to open the folder. Moving or replacing the exe
does not erase it. Exit AppMonitor before backing up the folder; databases and
exports can contain private monitoring evidence. Downloaded PDFs/CSVs use your
browser's chosen download folder. A saved DPAPI key belongs to the Windows user
who encrypted it; configure your own key on another account or computer.

Launch `AppMonitor.exe` again to resume using saved history. Repeated launches
reuse the existing instance. The backend listens only on `127.0.0.1`, normally
port 8765, and selects another local port if necessary. For command-line shutdown
from the folder containing the executable:

```powershell
.\AppMonitor.exe --stop
```

Developers can use the [source installation](#installation) or
[Windows build guide](docs/WINDOWS_PACKAGING.md). See the
[release verification record](docs/RELEASE_VERIFICATION.md) for automated results
and all 10 user-confirmed acceptance tests, including clean-machine testing.

![Home dashboard showing real resource measurements](docs/images/home-dark.png)

## Contents

- [Download AppMonitor](#download-appmonitor)
- [Windows quick start](#windows-quick-start)
- [Overview and objectives](#overview-and-objectives)
- [Implemented features](#implemented-features)
- [Application showcase](#application-showcase)
- [Architecture and technology](#architecture-and-technology)
- [End-to-end workflow](#end-to-end-workflow)
- [Monitoring and metric collection](#monitoring-and-metric-collection)
- [Analytics and anomaly detection](#analytics-and-anomaly-detection)
- [Autonomous DevSecOps agent](#autonomous-devsecops-agent)
- [Evidence and confidence scoring](#evidence-and-confidence-scoring)
- [Intelligent reports and PDF capabilities](#intelligent-reports-and-pdf-capabilities)
- [Repository structure](#repository-structure)
- [Installation](#installation)
- [Windows standalone build](#windows-standalone-build)
- [Configuration](#configuration)
- [Usage](#usage)
- [API reference](#api-reference)
- [Testing and verification](#testing-and-verification)
- [Security and privacy](#security-and-privacy)
- [Limitations](#limitations)
- [Future scope](#future-scope)
- [Documentation and licensing](#documentation-and-licensing)

## Overview and objectives

AppMonitor AI connects a recorded performance interval to an inspectable explanation.
Select a running process or the whole system, collect real measurements, review
anomalies, optionally investigate with Gemini, and export the evidence as PDF or CSV.
It is designed for a local operator, with Windows 10/11 as the primary target and
Linux-based automated verification.

**Measurements describe the computer running the backend.** To investigate a Windows
application, run AppMonitor.exe or the source backend on that Windows computer. A browser connected from another
device does not change what is measured.

The application addresses two connected problems: retaining useful performance
evidence beyond a live graph, and investigating it with tools whose scope and
conclusions can be reviewed.

| Original problem | How AppMonitor AI addresses it |
| --- | --- |
| Short-lived resource spikes are difficult to reconstruct. | Captures persist timestamps, samples, target identity, session state and collection limitations. |
| Application demand and machine-wide activity are easily confused. | Separate process and system modes preserve distinct CPU, memory, network, disk and storage semantics. |
| An alert or generic AI summary hides the basis for a suggestion. | Statistical rules, fitted baselines, temporal facts, native tool calls and evidence-linked hypotheses provide a traceable investigation. |
| Diagnostic steps can expose private files or give an AI excessive authority. | Backend-enforced aliases, schemas, budgets, redaction and human approval restrict access and follow-up collection. |
| Findings are hard to share or compare later. | Saved report snapshots, readable PDFs, raw metric CSVs and immutable versions preserve the original result. |

Monitoring, deterministic analytics and reports work without Gemini or a trained
model. AI findings are optional; unavailable evidence stays unavailable.

## Implemented features

| Workspace | Capabilities |
| --- | --- |
| **Home** | Read-only CPU/RAM/storage/network snapshots, freshness notices, resource-headroom heuristic, local greeting preferences, active captures, measured insights and recent-history navigation. Opening Home creates no recording. |
| **Application Monitoring** | Process discovery/search, PID plus creation-time validation, 0.2–60 second sampling, CPU/RSS/threads, optional process I/O, live charts, pointer/keyboard inspection, Pause view, Stop and saved-session replay. |
| **System & Network** | Overall/per-core CPU, physical RAM, network bytes/packets/errors/drops, transfer rates, disk counters/rates, optional busy time and mounted-storage capacity. |
| **Analytics** | Sample/time-weighted means, min/max/P95, peaks, fitted trends, counter deltas, sampling coverage, configurable rule reruns and explicit normal-baseline training. |
| **Anomalies** | Persisted rule episodes and Isolation Forest outliers, severity/text filters, searchable detector methods, measured thresholds/evidence and pagination. |
| **AI Investigation** | Native Gemini tool selection through LangGraph, authorized logs/source scans, full-window evidence, ranked hypotheses, contradictory facts, evidence-support scores, recommendations and explicit follow-up approval. |
| **Reports** | Automatic generation after terminal captures, saved-evidence dashboard preview, PDF/CSV downloads, graphs, history, regeneration and immutable versions. Reports never initiate AI work. |
| **Settings and shared UI** | Light/Dark/System themes, local personalization, animation preferences, capability/status views, responsive navigation, keyboard focus and reduced-motion support. |

Captures continue across navigation, theme changes and browser disconnection.
SQLite retains measurements, analyses, baseline artifacts, investigations,
approvals and reports across backend restarts.

## Application showcase

These current screenshots use real psutil measurements, a bounded owned Python
workload, a separately recorded normal baseline and an isolated local database.
No monitoring samples or AI findings were fabricated. The AI page shows the actual
**unconfigured-provider** state. Private usernames, credentials, authorized personal
paths and device inventories are not displayed.
See [capture provenance and image inventory](docs/images/README.md).

<details>
<summary><strong>Application Monitoring — recorded signals and sample inspection</strong></summary>

![Application Monitoring with actual CPU, memory and thread samples](docs/images/application-monitoring.png)

</details>

<details>
<summary><strong>System & Network — host resource measurements</strong></summary>

![System and Network Monitoring with CPU, RAM and transfer plots](docs/images/system-monitoring.png)

</details>

<details>
<summary><strong>Analytics and Anomalies — statistics and detector evidence</strong></summary>

![Analytics for a real held-out application capture](docs/images/analytics.png)

![Anomalies detected from the recorded workload](docs/images/anomalies.png)

</details>

<details>
<summary><strong>AI Investigation — configuration and evidence workflow</strong></summary>

![AI Investigation showing that Gemini is unconfigured](docs/images/ai-investigation.png)

</details>

<details>
<summary><strong>Reports — saved evidence, downloads and readable analysis</strong></summary>

![Reports workspace with a completed immutable report](docs/images/reports.png)

![Saved report reading surface](docs/images/report-reading.png)

![First page rendered from the actual generated PDF](docs/images/report-pdf.png)

</details>

<details>
<summary><strong>Settings, light theme and mobile layout</strong></summary>

![Settings with preferences and backend capability status](docs/images/settings.png)

![Home dashboard in light theme](docs/images/home-light.png)

<img src="docs/images/home-mobile.png" width="390" alt="Home dashboard on a 390-pixel mobile viewport">

</details>

## Architecture and technology

React communicates with one FastAPI backend over REST and cursor-based WebSockets.
Collection, analytics, inference, diagnostic tools and rendering run in the backend.
Gemini credentials never enter the browser. Home uses a cached read-only snapshot
service rather than a hidden capture.

```mermaid
flowchart TB
    UI["React workspace"] <-->|"REST and WebSockets"| API["FastAPI - one Uvicorn worker"]
    API --> Home["Read-only Home snapshots"]
    Home --> Host["Backend host via psutil"]
    API --> Capture["Process and system session managers"]
    Capture --> Host
    Capture --> DB[("SQLite via SQLAlchemy")]
    API --> Analytics["Statistics, rules and Isolation Forest"]
    Analytics <--> DB
    API -->|"Explicit investigation"| Agent["Bounded LangGraph workflow"]
    Agent <-->|"Native tools and structured output"| Gemini["Gemini API"]
    Agent --> Tools["Validated metrics, process, log and scanner tools"]
    Tools --> DB
    Tools --> Sources["Authorized local sources"]
    Agent --> DB
    API --> Reports["Report service - saved evidence only"]
    DB --> Reports
    Reports --> Render["ReportLab, Matplotlib and CSV"]
    Render --> DB
```

| Layer | Technology and role |
| --- | --- |
| UI | React 19, TypeScript 5.9, Vite, Tailwind CSS, Recharts, Axios and Lucide React; locally bundled Space Grotesk display font. |
| API/lifecycle | Python 3.12, FastAPI, Uvicorn, Pydantic, REST and WebSockets. |
| Collection/storage | psutil; SQLAlchemy and SQLite with WAL, foreign keys and additive initialization. |
| Analytics/ML | NumPy, Pandas, scikit-learn Isolation Forest, median imputation, StandardScaler and skops serialization. |
| AI | LangGraph, LangChain Google GenAI integration and Google GenAI SDK. |
| Scanners | Bandit; optional separately installed Semgrep with repository-local rules. |
| Reports | ReportLab PDF, headless Matplotlib PNG charts and CSV; PDFium is development-only rasterization. |
| Verification | pytest, Vitest, Testing Library, Playwright/Chromium, Ruff, ESLint, Bandit, dependency audits and GitHub Actions. |

Source entry points: [backend lifecycle](backend/app/main.py),
[frontend composition](frontend/src/App.tsx), [database models](backend/app/db/models.py)
and [technical reference](docs/TECHNICAL_REFERENCE.md).

## End-to-end workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as React workspace
    participant API as FastAPI
    participant DB as SQLite
    participant Analysis as Analytics
    participant Agent as LangGraph and Gemini
    participant Report as Report service
    User->>UI: Choose target and Start
    UI->>API: Start process or system capture
    loop Until Stop or collection ends
        API->>DB: Commit real timestamped samples
        API-->>UI: Replay committed samples over WebSocket
    end
    User->>UI: Stop
    UI->>API: Request Stop
    API->>DB: Commit final sample and terminal state
    API->>Analysis: Queue analysis without blocking Stop
    opt Automatic reports enabled
        API->>Report: Queue report independently
    end
    par Analysis job
        Analysis->>DB: Save statistics and anomalies
    and Automatic report job if queued
        Report->>Analysis: Wait within configured analysis bound
        DB-->>Report: Available analysis or deterministic fallback
        Report->>DB: Save snapshot and PDF, CSV, PNG artifacts
    end
    opt User explicitly requests AI investigation
        User->>UI: Start investigation
        UI->>API: Submit capture and optional context
        API->>Agent: Run bounded evidence and tool workflow
        Agent->>DB: Save findings and any pending proposal
        User->>UI: Review and decide any follow-up
        UI->>API: Explicit approve or reject
        API->>DB: Save decision and authorized follow-up outcome
    end
    User->>UI: Generate or regenerate report
    UI->>API: Request saved-evidence report
    API->>Report: Schedule generation
    DB-->>Report: Measurements and saved investigation
    Report->>DB: Persist a new immutable version
    API-->>UI: Preview and original PDF or CSV download
```

Automatic reports can precede an investigation. Regenerate after new analysis,
findings or an approval decision to include newer saved evidence. Older downloads
remain unchanged. Graceful shutdown drains collection in order; startup marks
unfinished work interrupted or failed with retry guidance rather than replaying
actions. There is no distributed task queue or transparent mid-node replay.

## Monitoring and metric collection

| Mode | Measurements | Interpretation |
| --- | --- | --- |
| Application | CPU, RSS, threads, status and supported cumulative I/O bytes/operations. | Identity is PID **and creation time**. CPU is percent of one logical CPU and can exceed 100%. RSS is physical resident memory, not all virtual memory. |
| System | Overall/per-core CPU, RAM total/used/available and percentage. | Entire backend host, including other workloads. |
| Network | Interface counters, bytes/packets/errors/drops, transfer rates and known session deltas. | Aggregate host activity, not a selected application's traffic or an internet speed test. |
| Disk/storage | Device counters, read/write rates, supported busy time, mounted capacity and free/used space. | I/O and capacity are separate. Layered devices/mounts can overlap; capacities are not summed into a fictitious physical total. |

Collection uses a validated **0.2–60 second** interval. CPU is primed before the
first periodic sample; Stop attempts a final real measurement. Exit, PID reuse,
permission loss and collection errors produce explicit terminal states. Stop ends
recording without terminating the target application.

Rates divide counter deltas by **actual monotonic elapsed time**. Missing counters,
resets/wraps and device changes require rebaselining. Lost intervals retain coverage
notices; unknown activity is not reconstructed. Unsupported values stay null,
distinct from measured zero. Slow sources can increase sample spacing.

WebSockets replay committed samples with an `after_id` cursor. The frontend
deduplicates by ID, reconnects and retains the latest 300 samples in its live view;
SQLite retains the full capture. Pause view freezes only the visible array.
The optional live mean uses up to five observed samples; timestamp-window analytics
uses a different, explicitly time-based method.

Home shares host snapshots for five seconds and storage for 30 seconds without
recording a session. Its 0–100 headroom heuristic weights CPU/RAM/storage pressure
at 40/40/20, with no penalty through 60%/70%/80% usage. Stale/incomplete factors
withhold the score. It is not a hardware, security or reliability diagnosis.
[Formula and freshness rules](docs/TECHNICAL_REFERENCE.md#home-and-headroom).

## Analytics and anomaly detection

**Statistics.** Valid observations provide mean, min/max, P95, peaks, endpoint
change and fitted slope. Gauge time means integrate adjacent valid intervals;
rate means weight actual elapsed intervals. Missing values and gaps over three
configured intervals break coverage. Counters use deltas, not throughput averages.
Short/empty captures retain insufficient-data notices.

**Rules.** Configurable detectors identify sustained CPU, CPU jumps, rapid/sustained
memory growth, thread changes, host network/disk bursts and network error/drop
increases. Consecutive flags form episodes with timestamps, duration, thresholds
and measured evidence. Memory growth does not establish a leak; detector severity
does not establish a cause.

**Isolation Forest.** Training is explicit, mode-specific and uses selected normal
captures, not an external pretrained dataset. It needs at least **50 usable, varying
rows** and rejects High/Critical default-rule source episodes. Process features
are CPU/RSS/threads; system features are CPU/RAM and network/disk rates. Median
imputation and standardization precede a 100-tree forest; defaults are contamination
0.05 and seed 42.

Training sources and overlapping evaluation windows are excluded from inference.
Record a later capture for evaluation. Negative decision scores mark outliers,
not probability or root cause. Provenance, preprocessing, checksums and compatible
internal skops artifacts persist in SQLite. Incompatible/corrupt models leave rules
available. No external model-upload API or classifier accuracy benchmark is claimed.

Analysis/report jobs and the combined training corpus are bounded to **100,000
samples**. Full bounded data informs statistics; charts select at most 1,000 points.
Reruns atomically replace current findings; failed reruns retain the earlier result.
[Rule defaults and methods](docs/TECHNICAL_REFERENCE.md#analytics-and-baseline-methods).

## Autonomous DevSecOps agent

The agent performs native multi-step tool calling rather than a single summary
prompt. An explicit investigation selects a completed capture, optionally an
anomaly and workload context. LangGraph collects stored evidence, Gemini selects
diagnostics from prior results, and the backend validates and executes each request.
Native call IDs/messages/signatures remain in memory for matching tool responses;
conclusions use structured output and strict internal validation.

```mermaid
flowchart TD
    Start["Explicit investigation"] --> Collect["Collect scoped metrics and anomalies"]
    Collect --> Select["Gemini selects tools from prior results"]
    Select --> More{"Tool calls requested?"}
    More -->|"Yes"| Validate["Validate schemas, aliases and budget"]
    Validate --> Execute["Execute authorized diagnostics and record actual outcomes"]
    Execute --> Budget{"Another round allowed?"}
    Budget -->|"Yes"| Select
    Budget -->|"No"| Conclude["Structured evidence-linked conclusion"]
    More -->|"No"| Conclude
    Conclude --> Claims["Check sources, numbers and quotes; withhold failed claims"]
    Claims --> Proposal{"Follow-up proposed?"}
    Proposal -->|"No"| Integrity["Fixed evidence-integrity check"]
    Proposal -->|"Yes"| Pending["Persist proposal and wait for human decision"]
    Pending --> Decision{"Approve or reject?"}
    Decision -->|"Reject"| Reject["Record rejection; execute nothing"]
    Decision -->|"Approve"| Revalidate["Revalidate authorization, expiry and identity"]
    Revalidate --> Followup["Bounded read-only telemetry follow-up"]
    Integrity --> Save["Persist verification and final status"]
    Followup --> Save
    Reject --> Done["Persist rejection and final status"]
```

| Tool | Backend-enforced scope |
| --- | --- |
| `get_session_metrics` | Selected capture; full-window scalar statistics, temporal patterns, availability/gaps and bounded sample detail. |
| `get_session_anomalies` | Saved session findings, prioritized selected anomaly and original fitted-baseline comparisons. |
| `inspect_process` | Application mode only; PID/creation-time recheck and explicitly post-capture readings. |
| `read_authorized_log` | Configured file alias; bounded tail, regular-file/path checks and redaction. |
| `run_security_scan` | Configured directory alias; fixed Bandit/Semgrep invocation on a bounded snapshot. |
| `verify_session_integrity` | Checks capture completion, samples and analysis state; does not prove a cause or remediation. |

Defaults: four selection rounds, eight diagnostic calls, 150 seconds overall,
30 seconds per AI request, one retry and 20 seconds per scanner. Outputs/source
snapshots are bounded. Denied, unavailable, failed and completed checks remain
distinct. [Exact permissions and limits](docs/TECHNICAL_REFERENCE.md#investigations-and-evidence-support).

The only executable proposal is **`capture_followup`**: 1–5 read-only samples at
0.2–1 second intervals, with a 15-second action deadline and one-hour expiry.
Explicit Approve/Reject and backend revalidation are required. The AI cannot change
settings, terminate applications, run arbitrary commands or deploy code. Pending
decisions survive restart; interrupted actions are not replayed.

## Evidence and confidence scoring

Root cause analysis produces **qualified hypotheses**, supporting/contradictory
facts, uncertainty and verification recommendations. It does not certify a cause.
Full-window facts describe equal-time thirds, sustained demand, transitions,
recovery and bounded cross-metric associations. Correlation is descriptive, not
causation. Redacted workload context remains unverified user input and grants no
tool permissions.

Accepted claims must cite successful tool evidence and bound facts. Numeric checks
distinguish decimal/binary bytes, rates, quantities and time units; quoted
diagnostics must match recorded sources. Unsupported claims are withheld and
retained separately for audit. Hypotheses rank by distinct supporting minus
contradictory facts, with stable ties. These checks cannot certify every meaning
of free text or the completeness of an explanation.

| Saved score | Contributions and caps |
| --- | --- |
| **Data Quality Score** | Depth 30; availability 30; time coverage 25; clean Stop 15. Capped by actual availability and in-window timestamps. |
| **Behavioural Interpretation Confidence** | Depth 25; coverage 25; CPU/memory availability 25; temporal resolution 25. Core availability and timestamp caps apply. |
| **Root Cause Evidence Score** | Pattern 20; association 15; anomaly 10; aligned diagnostic clue 10; causal verification 45. Current capabilities earn **zero causal credit**, so maximum **55**, also capped by Data Quality. |

These deterministic **evidence-support rubrics** are not AI self-confidence,
calibrated probabilities, incident severity or the Home score. Factors, caps and
version persist with an investigation; reports do not recalculate them. Legacy
records without scores show unavailable scores. Recommendations include priority,
measurement-specific reasoning, expected benefit, evidence and verification steps;
they do not execute changes. Deterministic measured next steps complement accepted
AI suggestions. [Formulas and caveats](docs/TECHNICAL_REFERENCE.md#investigations-and-evidence-support).

## Intelligent reports and PDF capabilities

Reports combine statistics, rule/ML findings and the latest available saved
investigation for the exact mode/session, including incomplete/failed states.
Generation never constructs a provider, starts an investigation, approves an action
or recalculates scores. An already-running investigation can be awaited within
the configured bound.

PDF and dashboard share one adaptive presentation:

1. **Intelligent Executive Summary** — scope, measurements, saved scores and leading actions.
2. **AI Findings and Root Cause Analysis** — observations, hypotheses, evidence, contradictions and uncertainty.
3. **Prioritized Action Plan** — saved recommendations, reasoning and verification.
4. **Performance Trends and Anomaly Timeline** — actual event bands and aligned plots.
5. **Consolidated ML and Rule-Based Findings** — referenced event groups and original baseline deviations.
6. **Key Statistics and Diagnostic Limitations** — statistics, tool outcomes, coverage and source key.

ReportLab produces paginated PDFs with embedded fonts, repeated headers, readable
units, UTC dates and references. Matplotlib generates original/combined PNG plots
with missing-data gaps. CSV preserves raw recorded columns/precision; null is
blank and spreadsheet-formula strings are escaped. Full technical/audit records
remain expandable in the dashboard.

PDF/CSV/PNG BLOBs persist in SQLite and are checked against SHA-256 hashes on
download. Regenerate creates a new immutable version; older PDFs/layouts remain
unchanged. Typical complete fixtures take 5–8 pages, with no hard page cap that
silently drops distinct findings. Bounds are 500 included anomalies, 100 bounded
tool records, 1,000 chart points and 32 MiB per artifact; truncation is disclosed.
[Storage, compatibility and rendering details](docs/TECHNICAL_REFERENCE.md#reports-and-saved-artifacts).

## Repository structure

```text
ai-devsecops-monitor/
├── backend/
│   ├── app/
│   │   ├── api/          REST routes and WebSocket replay
│   │   ├── core/         Runtime settings
│   │   ├── desktop/      Optional launcher, secure native controls and user data
│   │   ├── monitoring/   Process/system collectors and Home snapshots
│   │   ├── analytics/    Statistics, rules and ML baselines
│   │   ├── agents/       Gemini, LangGraph, tools, evidence checks and approval
│   │   ├── reporting/    Snapshots, presentation, PDF/PNG/CSV and versioning
│   │   ├── db/           SQLite initialization and SQLAlchemy models
│   │   └── schemas/      Monitoring and Home contracts
│   ├── sample_apps/      Bounded real workload demonstrations
│   ├── scripts/          Report, performance/restart and security validators
│   ├── tests/            Unit, API, persistence and integration regressions
│   ├── .env.example
│   └── requirements*.txt
├── frontend/
│   ├── src/              Pages, components, hooks, API clients and themes
│   ├── e2e/              Core browser workflows
│   ├── agent-e2e/        Tool and human-decision browser workflows
│   ├── integration-e2e/  Complete capture-to-report workflows
│   └── package*.json
├── datasets/             Optional raw/generated/processed local data scaffolding
├── docs/                 API, methods, guides, verification and screenshots
├── packaging/            Windows x64 recipe, build script and binary smoke harness
└── .github/workflows/    Tests, security, report and performance checks
```

Optional design tools under `.agents/`, `.codex/` and `.21st/` are not required to
run the application. Generated databases, reports, model files, caches, dependencies
and local secrets are excluded by `.gitignore`.

## Installation

These instructions are for developers installing **from source**. Windows end
users should use [Download AppMonitor](#download-appmonitor); the standalone
executable does not need the tools listed below.

### Source prerequisites

- Git, **Python 3.12**, **Node.js 22.12+ or 24 LTS**, npm and a modern browser.
- Windows 10/11 is the primary operator platform. Linux verification is documented;
  macOS uses the POSIX commands below but has not been validated in this workspace.
- Optional Gemini API access for investigations. Bandit is included with development
  requirements; Semgrep is an optional separate installation.

The standalone Windows executable is implemented and tested. Its planned v1.0.0
asset is linked in [Download AppMonitor](#download-appmonitor). Rebuilding is
optional and documented in [Windows standalone build](#windows-standalone-build).

```sh
git clone https://github.com/saaraxj/ai-devsecops-monitor.git
cd ai-devsecops-monitor
```

### Windows PowerShell

First terminal, from the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Second terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open **[http://127.0.0.1:5173/](http://127.0.0.1:5173/)**. Activation and PowerShell
execution-policy changes are unnecessary with the explicit venv executable.

### Linux or macOS shell

First terminal, from the repository root:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
test -f .env || cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Use the same frontend commands in a second terminal. Development requirements
include runtime requirements and test/scan tools. A minimal backend may install
`requirements.txt`, with developer-only tools then unavailable.

### Build, startup and upgrades

```sh
cd frontend
npm run build
npm run preview
```

The built preview still requires FastAPI separately. Dev/preview pin port 5173 and
proxy `/api` and `/ws` to loopback 8000. Use **one backend worker** and avoid
`--reload` during measurements. This preview is not an authenticated deployment.

Before upgrades, stop FastAPI and back up the configured SQLite database. Preserve
an existing `.env` and history. Startup creates missing tables/additive nullable
process-I/O columns; no reset is required. Dependency changes can make older
baseline artifacts incompatible, requiring explicit retraining.

## Windows standalone build

The standalone launcher bundles FastAPI, the compiled React frontend,
ML/reporting dependencies, runtime data and native controls into **`AppMonitor.exe`**.
End users do not need Python, Node.js, Git or a separately started backend. This
section is for developers rebuilding the executable; end users can use
[Download AppMonitor](#download-appmonitor). Build it on
Windows 10/11 x64 with Python 3.12 x64 (including Tcl/Tk) and Node 22.12+ or 24 LTS:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-windows.ps1
.\dist\windows\AppMonitor.exe
```

The script recreates a disposable `.build-venv`, installs pinned constraints,
builds React, runs tests, freezes the executable and runs the supplied binary's
smoke checks. Output is **`dist/windows/AppMonitor.exe`**, with a neighboring
SHA-256/build manifest. Outputs and credentials are ignored by Git. The script
does not publish a GitHub Release. See [full build/testing instructions and limits](docs/WINDOWS_PACKAGING.md).

The launcher binds **127.0.0.1 only**, preferring 8765 and falling back to a free
port. It holds an OS single-instance lock, waits for HTTP health, then opens the
default browser. A repeated launch reopens the existing instance. The native window
provides Open dashboard, secure Gemini configuration and Exit; closing a browser
tab alone does not stop capture. CLI shutdown is also available:

```powershell
.\dist\windows\AppMonitor.exe --stop
```

Persistent data lives under **`%LOCALAPPDATA%\AppMonitorAI`**: SQLite holds captures,
models and report artifacts; preferences/non-secret settings and rotating logs are
separate files. Nothing writable depends on the executable directory or temporary
extraction folder. Source-installation data is preserved and is not automatically
moved; back up and transfer a closed database only when needed.

Gemini keys are entered in a masked **native Windows dialog**, never in React or
an HTTP request. Windows DPAPI encrypts them for the current user; no personal key
is bundled, logged or stored in ordinary settings. The standalone launcher ignores
ambient developer keys and does not load `.env`. Missing keys leave local monitoring,
analytics and reports functional. Settings can request the native dialog and
graceful shutdown with same-origin, per-instance controls.

**Validation scope:** [Windows x64 CI](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254959)
built and smoke-tested the actual `.exe` for runtime revision `2875506`.
Windows source tests also passed, including DPAPI. All 10 final Windows acceptance
checks, including Gemini/agent operation and clean-machine testing, were separately
confirmed by the user; see [release verification](docs/RELEASE_VERIFICATION.md).
The build is unsigned and portable; no installer or universal device certification
is claimed.

## Configuration

For a source installation, edit **`backend/.env`** and restart FastAPI. The startup command loads this file;
existing environment variables take precedence. Never place keys in frontend
variables, URLs or tracked files. Settings displays capabilities/aliases, not
secrets, and does not establish live provider connectivity.

| Variable | Default and purpose |
| --- | --- |
| `DATABASE_URL` | Example: `sqlite:///./data/appmonitor.db`, relative to backend working directory. Without an override, code uses the backend's absolute `data/appmonitor.db` path. Only SQLite is implemented. |
| `FRONTEND_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173`; comma-separated allowed browser origins. |
| `GEMINI_API_KEY` | Empty; optional, backend-only. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite`; access/quota must be verified for your account. |
| `AGENT_AI_TIMEOUT_SECONDS` | `30`, allowed 0.1–120 per request. |
| `AGENT_MAX_OUTPUT_TOKENS` | `8192`, allowed 256–32768. |
| `AGENT_AI_RETRIES` | `1`, allowed 0–2. |
| `AGENT_TIMEOUT_SECONDS` | `150`, allowed 1–600 overall. |
| `AGENT_TOOL_TIMEOUT_SECONDS` | `20`, allowed 1–60. |
| `AGENT_LOG_SOURCES` | `{}`; JSON alias-to-absolute-file-path map. Empty denies log access. |
| `AGENT_SCAN_ROOTS` | `{}`; JSON alias-to-absolute-directory map. Empty denies scans. |
| `AGENT_SEMGREP_EXECUTABLE` | Empty; optional absolute executable path, otherwise PATH. |
| `REPORTS_AUTOMATIC` | `true`; automatic reports after capture ends; false still allows manual reports. |
| `REPORTS_USE_AI` | Deprecated; neither value starts AI work from reports. Example sets `false`. |
| `REPORTS_ANALYSIS_WAIT_SECONDS` | `60`, allowed 0.1–180. |
| `REPORTS_AI_WAIT_SECONDS` | `60`, allowed 0–180; waits only for an already-running investigation. |

Authorize only sources you control and intend to share as bounded, redacted evidence.
Windows JSON paths can use forward slashes:

```dotenv
AGENT_LOG_SOURCES={"demo":"C:/AppMonitor/authorized-logs/demo.log"}
AGENT_SCAN_ROOTS={"demo":"C:/AppMonitor/authorized-source"}
```

Alias names use 1–64 letters, digits, underscores or hyphens. Clients/model do not
gain arbitrary-path authority. Invalid optional AI/report configuration exposes an
availability reason while monitoring stays usable. [Gemini diagnostics](docs/GEMINI_DIAGNOSTICS.md)
covers actual text, native tools, continuation and structured probes. Live probes
can consume quota; a configured key or text-only success does not validate every stage.

## Usage

1. **Inspect Home.** Check actual host measurements, age and availability. Select a
   monitoring mode to record; Home is transient.
2. **Start a capture.** Choose an accessible process or PID-free system capture,
   interval and Start. Inspect readings and Stop after the workload. Other captures
   continue independently.
3. **Review Analytics/Anomalies.** Select the exact mode/session. Inspect statistics,
   missing values, scope, thresholds and evidence. Optional rule JSON applies through
   Analyze / rerun.
4. **Train an optional baseline.** Record predominantly normal, varying work with
   at least 50 usable samples, confirm source selection and Train baseline model.
   Evaluate a new non-overlapping later capture. Training never happens implicitly.
5. **Investigate explicitly.** Configure Gemini/authorized aliases, choose a completed
   capture and optional anomaly/context, then Start. Review tools, facts, scores,
   hypotheses, uncertainty and verification recommendations.
6. **Decide follow-up.** Read the proposed reason, impact and risks. Approve or reject
   explicitly while the target remains valid; inspect the recorded outcome.
7. **Export evidence.** Open an automatic report or generate one for history.
   Download PDF/CSV. Regenerate after new evidence; original versions stay unchanged.

For a bounded demonstration, from the repository root in another terminal:

```powershell
py -3.12 backend/sample_apps/workloads.py cpu --warmup 10 --seconds 20
```

The utility prints its real PID. Capture during warmup and stop after active work;
outcomes depend on actual counters/scheduling. Other scenarios cover normal work,
memory, threads, loopback network, owned temporary disk I/O and structured errors.
[Complete demonstration guide](docs/DEMO_GUIDE.md).

Use the running HTTP frontend, not `index.html` as a file. Restore FastAPI and
Refresh after connection errors; HTML from an API route is reported as a routing
problem. In managed cloud workspaces, choose a permitted alternate backend port
when 8000 is reserved and update the Vite proxy accordingly. `npm run dev:cloud`
binds Vite to all interfaces for authorized forwarding; keep the backend private.

## API reference

Default base: `http://127.0.0.1:8000`. While running:
[Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc),
[OpenAPI JSON](http://127.0.0.1:8000/openapi.json).
[Complete endpoint/pagination reference](docs/API.md).

| Group | Main endpoints |
| --- | --- |
| Health/Home | `GET /api/health`, `GET /api/home/snapshot` |
| Process capture | `GET /api/processes`, `GET/POST /api/sessions`, `GET /api/sessions/{id}`, `POST .../{id}/stop`, `GET .../{id}/metrics` |
| System capture | `GET /api/system/info`, equivalent session routes under `/api/system/sessions` |
| Analytics | Both session namespaces: `GET .../{id}/analytics`, `POST .../{id}/analyze`, `GET .../{id}/anomalies` |
| Baselines | `GET /api/analytics/models/{mode}`, `POST /api/analytics/models/{mode}/train` |
| Investigations | `GET /api/investigations/status`, `GET/POST /api/investigations`, `GET /api/investigations/{id}`, `GET .../{id}/tools` |
| Human decisions | `POST /api/approvals/{id}/decision`, only `approve` or `reject` |
| Reports | `GET /api/reports/status`, `GET/POST /api/reports`, `GET /api/reports/{id}`, `/preview`, `/pdf`, `/csv`, `/figures/{name}` suffixes |
| Streams | `WS /ws/sessions/{id}?after_id=0`, `WS /ws/system/sessions/{id}?after_id=0` |

`mode` is `process` or `system`; namespaces are not interchangeable. Process Start
accepts `pid`, optional discovered `process_create_time`, and `sample_interval_seconds`;
system Start needs only the interval. Stream envelopes are `metric`, `session_status`
or `error`; terminal state follows committed samples. Validation uses 422, missing
records 404, forbidden origins/access 403 and state/concurrency conflicts 409.
Poll asynchronous status before downloading.

## Testing and verification

The following automated results were recorded on **11 December 2026
(Asia/Kolkata)** for the tested runtime revision `2875506`, using the Linux workspace
and Windows CI. Local tooling was Python 3.12.14, Node 24.22.1 and Chromium. See the
[release verification record](docs/RELEASE_VERIFICATION.md),
[standalone verification scope](docs/WINDOWS_PACKAGING.md#validation-and-remaining-acceptance)
and [historical source verification](docs/VERIFICATION.md). This documentation-only
release update does not rerun Actions, rebuild the executable or repeat runtime tests.

| Check | Verified result |
| --- | --- |
| Backend pytest, local Linux | **316 passed**, one Windows-only DPAPI test skipped |
| Backend pytest, Windows CI | **317 passed**, including actual DPAPI |
| Frontend Vitest | **95 passed**, 16 files |
| TypeScript/Vite build | **Passed** |
| Ruff lint/format, ESLint, Bandit and dependency compatibility | **Passed** |
| npm dependency audit | **0 vulnerabilities reported**, verified in CI |
| Core/agent/integrated Chromium flows | **19 + 2 + 2 passed**; [scope and timings](docs/VERIFICATION.md#browser-workflows) |
| Documentation | Links/images, anchors, Mermaid rendering, API/schema claims and setup smoke checks validated. |
| Frozen runtime | Actual Windows x64 executable build/smoke and Linux binary/production-browser checks passed; [scope and revision](docs/WINDOWS_PACKAGING.md#validation-and-remaining-acceptance). |

### Final Windows acceptance — 10/10 user-confirmed

The user reported **Passed** for every check below on the tested standalone
executable. These are manual acceptance results, separate from automated CI;
they were not independently repeated during this documentation update.

| # | Acceptance check | User-confirmed result |
| --- | --- | --- |
| 1 | Independent executable launch | Passed |
| 2 | Fresh user experience | Passed |
| 3 | Monitoring without Gemini | Passed |
| 4 | Anomaly detection | Passed |
| 5 | Gemini and autonomous agent | Passed |
| 6 | Port conflict handling | Passed |
| 7 | Duplicate instance and shutdown | Passed |
| 8 | Data persistence | Passed |
| 9 | Clean-machine testing | Passed |
| 10 | Repository security | Passed |

See [acceptance provenance and remaining limits](docs/RELEASE_VERIFICATION.md#user-confirmed-final-acceptance)
for what these results establish. They do not certify every Windows device or
guarantee the absence of all security issues.

### Developer regression commands

From `backend` in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

On POSIX use `.venv/bin/python`. From `frontend`:

```sh
npm ci
npm run lint
npm test
npm run build
npm audit --audit-level=high
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
npm run test:integration-e2e
```

Stop manual servers first and run browser suites sequentially: their configurations
own the same ports and isolated databases. Select a compatible installed Chromium
with `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` when needed.

Tests exercise real collectors, SQLite, model fitting, log/scanner tools, approval,
reports and artifact preservation. SDK responses/reasoning are mocked where needed
in test-only entry points. These tests do not prove live Gemini access or diagnostic
correctness for a particular account/workload.

[CI](.github/workflows/ci.yml) also defines Ubuntu/Windows backend checks, isolated
resolved-Python dependency auditing, Semgrep, real PDF examples and bounded
performance/restart/scenario validators. Configured checks are distinguished from
locally executed results. A bounded benchmark is not a soak test or production SLA.

## Security and privacy

- **Local trust boundary:** no authentication, accounts or multi-user isolation.
  Keep FastAPI on loopback. Origin/CORS checks restrict browser requests but do not
  authenticate local clients or secure public hosting.
- **Credentials:** Gemini keys stay in backend configuration; `.env`, credentials,
  databases, models, reports and common outputs are ignored.
- **External transfer:** explicit investigations can send authorized redacted
  evidence to Gemini and consume quota. Monitoring, analysis, Home, report generation
  and downloads do not initiate provider calls.
- **Authority:** fixed tools/argv, strict schemas, aliases, path/link checks,
  time/output budgets and human approval are enforced in code. Untrusted source
  content cannot grant extra tool permissions.
- **Redaction:** known keys/common secret patterns are removed before tool
  persistence/model calls. Provider failures use sanitized metadata; LangSmith
  tracing is disabled. Pattern redaction cannot identify all private data. Review
  sources before authorizing them; avoid verbose SDK/HTTP tracing.
- **Stored evidence:** SQLite/backups contain captures, redacted diagnostics,
  source references, models and report BLOBs. The application does not encrypt
  the database. Protect it and review exports before sharing.
- **Integrity:** only internally fitted supported model artifacts are loaded;
  report downloads use database references/verified hashes and CSV formula escaping.

The publication audit reported no Gitleaks detections in tracked files or the
63 reachable historical commits examined. Contributor email metadata and old
demonstration artifacts remain in history; removing current files does not erase
them. This bounded scan is not a guarantee against every secret/private datum.
[Audit scope and publication concerns](docs/VERIFICATION.md#publication-audit).

## Limitations

- **Platform coverage:** Windows x64 automated checks and the 10 user-confirmed
  final acceptance tests passed, including clean-machine testing. Process permissions,
  optional counters, loopback traffic, slow mounts, PDF viewers/printers and Semgrep
  still vary across computers. These results do not certify every Windows configuration.
- **Scope and gaps:** host network/disk cannot identify one application's traffic.
  Missing/reset intervals stay unknown. Collection overhead and other workloads
  affect observations.
- **Inference:** rules/outliers, correlation, diagnostic keyword overlap and scores
  do not prove causation. No classifier accuracy benchmark, causal profiler or
  automatic remediation is claimed.
- **Local scale:** one backend worker, eight application captures and one system
  capture, bounded jobs/exports, growing SQLite storage and no automatic retention
  pruning or distributed recovery. [Resource bounds](docs/TECHNICAL_REFERENCE.md).
- **Optional services:** Gemini requires model access/quota; scans require compatible
  tools and authorized sources. Absence is explicit, not replaced by invented findings.
- **Presentation/distribution:** Vite retains a JavaScript-chunk warning above
  500 kB. Automated accessibility coverage is not full assistive-technology or PDF/UA
  certification. The standalone executable is unsigned; there is no installer,
  code-signing certificate or authenticated public deployment. Its planned release
  download becomes active after publication; end users do not need to build it.

## Future scope

Potential extensions, **not completed capabilities**, include code signing and
installer distribution; broader native-device acceptance; long-duration stability and
performance studies; configurable retention/archival; frontend code splitting;
additional authorized Windows diagnostics; and representative labelled-workload
evaluation. Remote/multi-user hosting would first require authentication, transport
protection, access isolation and a revised threat model.

## Documentation and licensing

- [API reference](docs/API.md) — routes, payloads, replay and pagination.
- [Technical reference](docs/TECHNICAL_REFERENCE.md) — rules, ML/scoring methods, limits, report semantics and Home freshness.
- [Demonstration guide](docs/DEMO_GUIDE.md) — bounded workloads and Windows acceptance.
- [Gemini diagnostics](docs/GEMINI_DIAGNOSTICS.md) — compatibility and staged live probes.
- [Verification record](docs/VERIFICATION.md) — executed checks, provenance and publication concerns.
- [v1.0.0 release verification](docs/RELEASE_VERIFICATION.md) — tested runtime, automated results and 10 user-confirmed final acceptance checks.
- [Screenshot provenance](docs/images/README.md) — actual capture context and inventory.
- [Windows packaging](docs/WINDOWS_PACKAGING.md) — standalone build/run, native key configuration, persistent storage and exact validation scope.

There is currently **no top-level project license**. Public visibility does not
grant an open-source license; distribution terms must be selected separately.
The [Space Grotesk font license](frontend/src/assets/fonts/SPACE-GROTESK-LICENSE.txt)
is preserved. Third-party dependencies and optional development-tool assets retain
their own applicable licenses, which should be reviewed before redistribution.
