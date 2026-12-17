<div align="center">

<img src="frontend/public/favicon.svg" width="64" height="64" alt="AppMonitor AI waveform symbol">

# AppMonitor AI

**Measure performance. Investigate with evidence. Audit authorized projects.**

A local application, system and network performance workspace with statistical
analytics, bounded AI investigations, versioned performance reports and development-time
security auditing.

**Windows 10/11 x64 · v1.1.0 released**

![Python 3.12](docs/images/badges/python.svg)
![React 19](docs/images/badges/react.svg)
![TypeScript 5.9](docs/images/badges/typescript.svg)
![FastAPI](docs/images/badges/fastapi.svg)
![SQLite](docs/images/badges/sqlite.svg)
![LangGraph](docs/images/badges/langgraph.svg)
![Gemini](docs/images/badges/gemini.svg)
![Vite](docs/images/badges/vite.svg)

[Download](#download-appmonitor) · [Features](#implemented-features) ·
[Security audit guide](docs/SECURITY_AUDITING.md) · [API](docs/API.md) ·
[Release notes](docs/releases/v1.1.0.md)

</div>

## Download AppMonitor

**[Download AppMonitor v1.1.0 for Windows x64 — AppMonitor.exe](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.exe)**

**v1.1.0 was published on 17 December 2026**, including the DevSecOps audit workspace
and the orjson dependency-chain remediation. The maintainer built and validated
the release manually; GitHub Actions was disabled for release validation.
[Published release](https://github.com/saaraxj/ai-devsecops-monitor/releases/tag/v1.1.0) ·
[SHA-256](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.sha256) ·
[Build manifest](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.build.json)

The standalone monitoring application bundles its backend and dashboard; end users
need a modern browser, without Python, Node.js or Git. Development-time audits
add [scanner prerequisites](docs/SECURITY_AUDITING.md#scanner-prerequisites).

### Windows quick start

1. Download and double-click `AppMonitor.exe`. First launch includes extraction.
2. Wait for the native AppMonitor window and dashboard; choose **Open dashboard**
   if the browser does not open.
3. Choose **Application Monitoring** or **System & Network Monitoring**, start a
   capture, run your workload and Stop. Review Analytics/Anomalies and export PDF/CSV.
4. Use **Exit AppMonitor** in the native window or Settings to stop cleanly.
   Closing the browser alone does not stop recording. Repeated launches reuse the
   existing instance; the loopback backend prefers port 8765 and can fall back.

The executable is **unsigned**. Verify the official source and any accompanying
SHA-256/build manifest before accepting a SmartScreen warning. Do not disable
Windows security protections. [Build, storage and launcher details](docs/WINDOWS_PACKAGING.md).

Monitoring, deterministic analytics, baseline inference, saved history and
performance reports work offline without Gemini. Optional AI investigation/review
requires your own model access, key, internet and quota. In the packaged app,
choose **Configure Gemini securely** in the native window, then refresh Settings
and follow restart notices. Windows DPAPI protects the key for your Windows user;
it is never entered in React or ordinary `settings.json`.

Persistent data lives in **`%LOCALAPPDATA%\AppMonitorAI`**, separate from the exe:
SQLite captures/models/reports/audits, preferences, non-secret settings and logs.
Stop before backing up. Replacing the executable does not erase history; protect
backups and review exports before sharing. To request shutdown from PowerShell:

```powershell
.\AppMonitor.exe --stop
```

## Contents

- [Overview and objectives](#overview-and-objectives)
- [Implemented features](#implemented-features)
- [Architecture and technology](#architecture-and-technology)
- [Runtime monitoring and investigation](#runtime-monitoring-and-investigation)
- [Development-time security auditing](#development-time-security-auditing)
- [Application showcase](#application-showcase)
- [Installation and startup](#installation-and-startup)
- [Configuration](#configuration)
- [Testing and verification](#testing-and-verification)
- [Security, privacy and limitations](#security-privacy-and-limitations)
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

Development-time audits extend the same evidence-first approach to explicitly
owned/authorized project directories: inspect actual dependency and source findings,
review manual remediation and re-scan. They run independently of performance captures.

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
| **DevSecOps** | Authorized project audits, pip-audit/npm dependency advisories, Bandit/Semgrep source findings, published CVSS where supplied, optional Gemini remediation review, severity gates, manual re-scans and persistent audit history. |
| **Settings and shared UI** | Light/Dark/System themes, local personalization, animation preferences, capability/status views, responsive navigation, keyboard focus and reduced-motion support. |

Captures continue across navigation, themes and browser disconnection. The shared
SQLite database retains measurements, analyses, fitted baselines, investigations,
approvals, immutable report versions and security audits across backend restarts.
All nine pages share the responsive Spectrum Console dark/light design.

## Architecture and technology

One FastAPI/Uvicorn worker serves a local operator. React uses REST and cursor-based
WebSockets; measurements describe the backend host. Runtime diagnosis and project
security audits have separate requests, histories and outcomes. The security CLI
and GitHub Actions reuse deterministic scanner/gate logic without Gemini.

```mermaid
flowchart TB
    UI["React: monitoring, reports and DevSecOps"] <-->|"REST / WebSockets"| API["FastAPI - one local worker"]
    DB[("SQLite / SQLAlchemy")]
    Gemini["Optional Gemini API"]
    subgraph Runtime["Runtime observability"]
        Capture["Home snapshots and process/system capture"] --> Host["Backend host via psutil"]
        Capture --> Analysis["Statistics, rules and Isolation Forest"]
        Investigation["Explicit performance investigation"] --> Tools["Scoped metrics, process, authorized logs / source tools"]
        Reports["Performance PDF / CSV / PNG from saved evidence"]
    end
    subgraph Development["Development-time security audit"]
        Audit["Authorized project + explicit consent"] --> Runner["Private bounded snapshot / scanner runner"]
        Runner --> Scanners["pip-audit / npm audit / Bandit / local Semgrep"]
        Scanners --> Findings["Normalized actual findings"]
        Findings --> Gate["Shared deterministic severity gate"]
    end
    API --> Capture
    API --> Investigation
    API --> Reports
    API --> Audit
    Capture --> DB
    Analysis <--> DB
    Investigation --> DB
    DB --> Reports
    Reports --> DB
    Investigation <-->|"Native tools / structured conclusions"| Gemini
    Audit <-->|"Opt-in selection / evidence-based review"| Gemini
    Findings --> DB
    Gate --> DB
    CI["GitHub Actions"] --> CLI["Read-only security_gate CLI"]
    CLI --> Runner
    CLI --> Gate
```

| Layer | Technology and role |
| --- | --- |
| UI | React 19, TypeScript 5.9, Vite, Tailwind CSS, Recharts, Axios, Lucide; bundled Space Grotesk. |
| API and collection | Python 3.12, FastAPI, Uvicorn, Pydantic, psutil, REST and WebSockets. |
| Persistence | SQLAlchemy, SQLite/WAL; additive initialization and persistent evidence/artifacts. |
| Analytics/ML | NumPy, Pandas, scikit-learn Isolation Forest, imputation/scaling and internal skops artifacts. |
| Optional AI | LangGraph, LangChain Google GenAI integration and Google GenAI SDK. |
| Security auditing | pip-audit for Python, npm audit for JavaScript, Bandit for Python source and Semgrep with repository-local Python/JavaScript/TypeScript rules. |
| Reporting | ReportLab PDF, headless Matplotlib charts, raw CSV and verified stored artifacts. |
| Verification/distribution | pytest, Vitest/Testing Library, Playwright, Ruff, ESLint, GitHub Actions and PyInstaller Windows packaging. |

Code: [backend lifecycle](backend/app/main.py), [security service](backend/app/security/service.py),
[shared gate](backend/app/security/policy.py), [UI composition](frontend/src/App.tsx).
[Technical methods and bounds](docs/TECHNICAL_REFERENCE.md) cover the implementation.
Optional design tools under `.agents/` and `.codex/` are development-only.

## Runtime monitoring and investigation

1. **Record real measurements.** Select a process (PID plus creation time) or a
   PID-free system capture, choose a 0.2–60 second interval, Start and Stop after
   the workload. Home creates no recording. Pause view freezes display only.
2. **Inspect Analytics and Anomalies.** Review valid-sample/time-weighted statistics,
   thresholds, coverage, rule episodes and optional fitted-baseline outliers.
   Train explicitly on predominantly normal, varying captures with at least
   50 usable rows; evaluate a later non-overlapping capture.
3. **Investigate explicitly with Gemini.** Select a completed capture and optional
   anomaly/context. LangGraph validates native tool requests, authorized aliases,
   budgets and cited evidence. Review supporting/contradictory facts and uncertainty.
   A bounded telemetry follow-up requires explicit Approve/Reject.
4. **Preserve the result.** Automatic reports follow capture completion when enabled.
   PDF/CSV/PNG use saved performance evidence; generation starts no AI request.
   Regenerate after new evidence to create another immutable version.

Process CPU can exceed 100% across cores. Host network/disk activity is not
per-process traffic. Null values, gaps and device resets stay unavailable/partial.
Rules, ML outliers and correlations do not prove root cause. Investigation scores
are deterministic **evidence-support rubrics**, separate from security severity,
CVSS and the Home headroom heuristic. Current causal credit is zero, so the Root
Cause Evidence Score is capped at 55/100. [Methods](docs/TECHNICAL_REFERENCE.md).

For a bounded real demonstration, capture the PID printed by:

```powershell
py -3.12 backend/sample_apps/workloads.py cpu --warmup 10 --seconds 20
```

[Demonstration guide](docs/DEMO_GUIDE.md) covers CPU, memory, threads, loopback
network, owned disk I/O, normal baselines, logs, approvals and report acceptance.

## Development-time security auditing

**DevSecOps audits project files and dependency inventories; it does not monitor
runtime traffic, prove exploitability or establish a performance anomaly's cause.**
The AI Investigation page can still use authorized source diagnostics as context;
a dedicated audit does not require a capture and is not embedded automatically in
performance PDF reports.

| Scanner | Supported evidence and prerequisite |
| --- | --- |
| pip-audit | Python advisory IDs, pinned installed versions and supplied fix versions; separate trusted CLI and a reviewed flat `name==version` inventory. |
| npm audit | JavaScript dependency advisories and actual lockfile versions; Node/npm plus `package.json` and npm lockfile v2/v3. |
| Bandit | Python source rule IDs and file/line findings; backend development dependency, bundled worker in the Windows executable. |
| Semgrep | Python/JavaScript/TypeScript patterns using local rules; compatible separate CLI/native engine. Native Windows support depends on the installed build. |

1. **Authorize** directories you own using backend `AGENT_SCAN_ROOTS` aliases (packaged
   `scan_roots`); restart. Empty configuration denies access. The browser accepts
   configured aliases, never arbitrary paths or commands.
2. Select a project in **DevSecOps**, choose a threshold and explicitly consent to
   the read-only audit. Dependency names/versions may reach PyPI/npm advisory feeds.
3. Choose **Run Audit**. Review scanner availability/progress, severity counts,
   advisory/rule IDs, packages, installed/fix versions and file/line references.
   Published CVSS is displayed only when supplied; missing scores remain unavailable.
4. Optionally enable **Gemini scanner selection and remediation review**. It analyzes
   bounded redacted findings, cites evidence and suggests manual upgrades/code fixes.
   AI cannot omit required applicable scanners, override the gate or execute fixes.
5. Apply reviewed fixes yourself, then **Re-scan** the same authorized project.
   Compare new, remaining, not-observed and unverified findings. Reload/restart to
   review saved audit history.

Scanners, deterministic advice, policy and history work without Gemini. Current
advisories still require feed access and compatible installed tools; a configured
launcher alone is not proof that a scanner works. Production scope excludes nested
tests/fixtures, generated output, environments and node_modules. Explicitly selected
fixture trees remain auditable. Range-based requirements, unsupported inventories,
scanner failures and coverage limits produce visible incomplete results.

| Gate | Meaning / CLI exit |
| --- | --- |
| **Passed** | Required applicable scans completed within the declared scope, no unknown severity and no threshold breach / `0`. |
| **Failed** | A known finding meets/exceeds the threshold, even if other coverage is incomplete / `1`. |
| **Incomplete** | Missing/failed/partial scanners, unknown severity, invalid inventory or no supported targets, without a known threshold breach / `2`. |

Default **High** includes High and Critical. Set `SECURITY_GATE_THRESHOLD` (repository
Actions variable for CI) or CLI `--threshold low|medium|high|critical`. The existing
[`final-security` job](.github/workflows/ci.yml) is configured to scan its resolved
backend inventory and frontend lockfile, upload JSON and fail on both failed and
incomplete gates when Actions is enabled. It was not run for the manually validated
v1.1.0 release.
Dashboard and CI share the [same policy](backend/app/security/policy.py); CI never
requires Gemini.

[Security auditing guide](docs/SECURITY_AUDITING.md) contains exact Windows/POSIX
setup, packaged configuration, safe CLI examples, troubleshooting, coverage bounds
and a manual acceptance checklist. No project scripts, installation/resolution,
automatic code changes, remediation PRs or unrestricted shell commands are executed.

## Application showcase

Screenshots are actual application captures; [provenance](docs/images/README.md)
distinguishes real monitoring measurements from controlled security fixtures.
The AI screen shows an unconfigured provider. Images do not establish native
Windows acceptance or live Gemini correctness.

![Home dashboard showing real resource measurements](docs/images/home-dark.png)

<details>
<summary><strong>Monitoring, analytics and anomalies</strong></summary>

![Application Monitoring](docs/images/application-monitoring.png)
![System and Network Monitoring](docs/images/system-monitoring.png)
![Analytics](docs/images/analytics.png)
![Anomalies](docs/images/anomalies.png)

</details>

<details>
<summary><strong>Investigation, performance reports and settings</strong></summary>

![AI Investigation with unconfigured Gemini](docs/images/ai-investigation.png)
![Reports workspace](docs/images/reports.png)
![Saved report reading surface](docs/images/report-reading.png)
![First page of the actual generated PDF](docs/images/report-pdf.png)
![Settings](docs/images/settings.png)
![Home in light theme](docs/images/home-light.png)
<img src="docs/images/home-mobile.png" width="390" alt="Home in a 390-pixel mobile viewport">

</details>

<details>
<summary><strong>DevSecOps — controlled security fixture, dark and light themes</strong></summary>

These captures show actual Bandit findings, unavailable CVSS, unavailable Semgrep
and the resulting failed gate. They are not a clean repository audit or a live AI review.

![DevSecOps showing controlled Bandit evidence](docs/images/devsecops-dark.png)
<img src="docs/images/devsecops-mobile-light.png" width="390" alt="DevSecOps fixture audit on mobile in light theme">

</details>

## Installation and startup

For source development: Git, **Python 3.12**, **Node.js 22.12+ or 24 LTS**, npm and
a modern browser. Windows 10/11 x64 is primary; Linux is used for automated checks.
The POSIX commands also describe macOS setup, which has not been validated here.
Scanner prerequisites are separate from ordinary monitoring startup.

```sh
git clone https://github.com/saaraxj/ai-devsecops-monitor.git
cd ai-devsecops-monitor
```

Windows PowerShell, first terminal from the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Linux/macOS, first terminal:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
test -f .env || cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Second terminal from the repository root, on either platform:

```sh
cd frontend
npm ci
npm run dev
```

Open **[http://127.0.0.1:5173/](http://127.0.0.1:5173/)**. Dev/preview proxy `/api`
and `/ws` to loopback 8000. `npm run build` then `npm run preview` serves compiled
assets but still needs FastAPI. Use one backend worker; avoid `--reload` during
measurements. In managed Cloud environments, use a permitted alternate backend
port and matching frontend proxy instead of a reserved port.

Before upgrades, stop the application and back up the configured SQLite database.
Preserve `.env`/settings/history. Missing tables are initialized additively; a model
library change can require explicit retraining. To build the current standalone
Windows source using the existing workflow:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-windows.ps1
.\dist\windows\AppMonitor.exe
```

This creates an unsigned executable plus build/hash manifest without publishing a
release. [Windows packaging guide](docs/WINDOWS_PACKAGING.md) covers prerequisites,
smoke checks, secure native controls, persistent data and compatibility limits.

## Configuration

For source installs, edit `backend/.env` and restart FastAPI. Existing environment
variables take precedence. For packaged runs, use non-secret `settings.json` plus
the native Gemini dialog; the launcher does not load developer `.env` files.

| Setting | Default / purpose |
| --- | --- |
| `DATABASE_URL` | SQLite; source example `sqlite:///./data/appmonitor.db` relative to backend. |
| `FRONTEND_ORIGINS` | Localhost/127.0.0.1 on port 5173; allowed browser origins. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional backend key; model defaults to `gemini-3.5-flash-lite`, subject to access/quota. |
| `AGENT_LOG_SOURCES` | `{}` denies log access; alias-to-absolute-file map for runtime diagnostics. |
| `AGENT_SCAN_ROOTS` | `{}` denies source/project scans; alias-to-absolute-directory map. |
| `SECURITY_PIP_AUDIT_EXECUTABLE` | Trusted pip-audit executable, otherwise PATH lookup. |
| `AGENT_SEMGREP_EXECUTABLE` | Trusted Semgrep CLI/native engine installation, otherwise PATH lookup. |
| `SECURITY_GATE_THRESHOLD` | `high`; low/medium/high/critical. |
| `AGENT_TOOL_TIMEOUT_SECONDS`, `AGENT_TIMEOUT_SECONDS` | 20 per scanner (maximum 60), 150 scanner/investigation budget (maximum 600); AI requests have separate bounds. |
| `REPORTS_AUTOMATIC` | `true`; automatic saved-evidence performance reports after terminal captures. |
| `REPORTS_USE_AI` | Deprecated; reports never initiate AI requests. |

Example Windows aliases (use your own authorized paths):

```dotenv
AGENT_LOG_SOURCES={"demo":"C:/AppMonitor/authorized-logs/demo.log"}
AGENT_SCAN_ROOTS={"project":"C:/Projects/my-authorized-project"}
SECURITY_GATE_THRESHOLD=high
```

Alias names allow 1–64 letters, digits, `_` or `-`. Keys stay out of frontend
variables, URLs, logs and tracked files. Invalid optional settings expose an
availability reason while monitoring remains usable. Full knobs are in
[backend/.env.example](backend/.env.example), [technical reference](docs/TECHNICAL_REFERENCE.md)
and [Windows scanner configuration](docs/SECURITY_AUDITING.md#windows-setup).

## Testing and verification

After dependency remediation, independent Linux validation recorded **390 backend
passes** (one Windows-only skip), **25 browser passes** and a successful actual
frozen executable smoke covering monitoring, ML, PDF/CSV and data persistence.
The production audit passes the unchanged High gate with 64 Low source findings
and no dependency findings; all 99 packaging pins also audit clean. Earlier
frontend lint/build and **100 unit passes** remain scoped to the unchanged UI.
The maintainer subsequently reported successful manual Windows build and packaged
application testing for the published release. Its [build manifest](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.build.json)
records clean source `8f1d7bb`, v1.1.0 and the remediated dependencies. Public asset
access and manifest/checksum agreement were independently checked; native Windows
tests were not rerun for this README update. GitHub Actions was disabled, so these
results are **local/manual validation, not hosted CI passes**.
[Earlier preparation and security review](docs/RELEASE_V1_1_0.md#final-security-and-readiness-review--16-december-2026)
records the pre-publication checks and then-outstanding gates.

From `backend` (PowerShell; POSIX uses `.venv/bin/python`):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests sample_apps scripts
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

From `frontend`:

```sh
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
npm run test:agent-e2e
npm run test:integration-e2e
npx playwright test --config playwright.security.config.ts
```

Run browser suites sequentially with their ports free. Test-only reasoning and
mocked Windows/provider failures do not prove live Gemini or native scanner support.
[CI](.github/workflows/ci.yml) also configures report rendering and bounded performance/
restart checks for use when Actions is enabled. [v1.0.0 verification](docs/RELEASE_VERIFICATION.md)
retains historical native Windows build and 10/10 user-confirmed acceptance results,
which apply to v1.0.0 rather than v1.1.0's scanner integration.

## Security, privacy and limitations

- **Local operator:** no multi-user authentication. Keep the backend on loopback;
  Origin checks are not public-hosting security. The exe is unsigned and portable.
- **Privacy:** monitoring/analytics/reports stay local. Explicit investigations and
  opt-in remediation review send bounded redacted evidence to Gemini and may use
  quota; dependency audits send package names/versions to advisory services.
  Pattern redaction cannot identify every private datum. Review authorized sources.
- **Authority:** fixed tools, aliases, path/link checks and time/output limits;
  no unrestricted shell, project execution, automatic dependency upgrades/code
  edits or automatic remediation PRs. One security audit runs at a time.
- **Interpretation:** CVSS requires published metadata. Unknown severity, missing
  scanners or partial targets prevent a pass. Re-scan absence is not proof of
  security or behavioral correctness. Scans are lightweight patterns/advisories,
  not full SAST, secret detection, exploit validation or runtime traffic analysis.
- **Compatibility:** native Semgrep requires an OS/architecture-compatible engine;
  WSL auditing does not satisfy the native dashboard's missing scanner. Unsupported
  manifests/workspaces/ranges need explicit reviewed inventories, not silent omission.
- **Scale and evidence:** one worker, up to eight application captures and one
  system capture; bounded jobs, growing SQLite and no automatic pruning or distributed
  replay. The database is not encrypted; protect backups and exported evidence.
- **Known gaps:** optional counters/permissions vary; long-duration stability,
  native scanner acceptance and live Gemini quality need local verification. Existing
  Vite chunk advisory, broader assistive-technology/PDF viewer coverage, code signing,
  installer distribution and authenticated remote hosting remain future work.

## Documentation and licensing

- [Security auditing](docs/SECURITY_AUDITING.md) — scanner setup, inventories, CLI/CI policy, manual re-scan and troubleshooting.
- [API](docs/API.md) — routes, schemas, replay, errors and pagination; the running backend also exposes `/docs` and `/redoc`.
- [Technical reference](docs/TECHNICAL_REFERENCE.md) — collection/analytics, ML, evidence scores, audits, reports and bounds.
- [Windows packaging](docs/WINDOWS_PACKAGING.md) — native launcher, credentials, build and user data.
- [Demonstrations](docs/DEMO_GUIDE.md) and [Gemini diagnostics](docs/GEMINI_DIAGNOSTICS.md) — controlled workloads and optional provider verification.
- [Verification](docs/VERIFICATION.md), [v1.0.0 acceptance](docs/RELEASE_VERIFICATION.md), [v1.1.0 notes](docs/releases/v1.1.0.md) and [manual release checklist](docs/RELEASE_V1_1_0.md) — recorded results, Windows build/checksum and publication instructions.
- [Screenshot provenance](docs/images/README.md) and [original project specification](docs/CODEX_PROJECT_SPEC.md).

There is **no top-level project license**. Public visibility does not grant an
open-source license; redistribution terms must be selected separately. The bundled
[Space Grotesk license](frontend/src/assets/fonts/SPACE-GROTESK-LICENSE.txt) and
third-party dependency/tool licenses remain applicable.
