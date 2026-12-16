# Windows standalone packaging

The repository includes a PyInstaller recipe for a single-file Windows x64
`AppMonitor.exe`, a production React build served by FastAPI, native controls and
an automated binary smoke harness. The executable is implemented and tested for
v1.0.0; the current source is the v1.1.0 release candidate with the audit workspace.
Historical executable passes below do not establish native acceptance of the new
scanner integrations. End users should use [Download AppMonitor](../README.md#download-appmonitor).
Core monitoring needs no external Python/Node/Git installation; source builds and
optional audit tools have the prerequisites described below. This guide describes
the developer build and runtime internals. The executable is unsigned and portable;
these scripts do not publish a GitHub Release or installer.

For v1.1.0 version checks, upgrade verification, SHA-256 and manually approved
publication commands, use the [release checklist](RELEASE_V1_1_0.md). Linux frozen
validation does not establish native Windows PE or scanner compatibility.

## Build on Windows x64

Use Windows 10/11 x64, Git, official **Python 3.12 x64** with Tcl/Tk, and Node.js
**22.12+ or 24 LTS** with npm. Python and Node are build-machine requirements for
the monitoring executable; external audit tools have separate prerequisites.
PyInstaller does not cross-compile a Windows PE
executable from Linux or macOS.

From the repository root in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-windows.ps1
```

ExecutionPolicy applies only to that command's process. The script checks x64
Python, **recreates the disposable `.build-venv`**, installs the pinned packaging
baseline, uses `npm ci`, compiles React, runs backend/frontend tests, freezes the
application, runs the actual executable smoke checks and writes build provenance.
It does not read a developer `.env`, upload credentials or create a release.
The version constraints are in
[windows-constraints.txt](../packaging/windows-constraints.txt); application
development requirements remain unchanged. This fixes dependency versions, not
PE timestamps or bit-for-bit reproducibility across operating-system/toolchain updates.
Packaging uses `vite.packaging.config.ts` with local env-file loading disabled,
and removes inherited `VITE_*` variables for the build, restoring them afterward.
Ordinary Vite development/build configuration is unchanged.
Use `-PythonExe C:\Path\To\Python312\python.exe` if the Windows Python launcher
is unavailable; CI passes the exact interpreter selected by setup-python.

Outputs, excluded from Git:

```text
dist/windows/AppMonitor.exe          standalone Windows x64 executable
dist/windows/AppMonitor.build.json   source revision, SHA-256 and resolved tools/packages
build/windows/                      intermediate analysis/archive files
.build-venv/                        disposable builder environment
```

The manifest also records `app_version`. Windows file/product metadata, the native
window, `AppMonitor.exe --version`, Settings and OpenAPI identify release 1.1.0.
This release identity does not change persisted report or evidence-schema versions.

For a rebuild that deliberately skips source tests or binary smoke checks, use
`-SkipTests` or `-SkipSmoke`. A skipped check is not a passing validation. To run
the binary check separately:

```powershell
.\.build-venv\Scripts\python.exe .\packaging\smoke.py --executable .\dist\windows\AppMonitor.exe
```

The [Windows packaging workflow](../.github/workflows/windows-package.yml) uses a
Windows x64 runner for the same script and uploads an unsigned build artifact for
seven days after success. It does not publish a GitHub Release. A configured job
is not evidence that a build passed; inspect that run's result.

## Run and stop

Double-click `AppMonitor.exe`, or from PowerShell:

```powershell
.\dist\windows\AppMonitor.exe
```

The launcher reserves a loopback socket, starts one Uvicorn backend, verifies its
instance-specific HTTP health response, then opens the default browser. FastAPI
serves both the production UI and APIs/WebSockets on the same origin. There is no
Node/Vite server or external Python installation to start on the user's computer.
First startup includes one-file extraction and ML/SDK imports and can take time,
especially with antivirus inspection.

The native AppMonitor window provides **Open dashboard**, **Configure Gemini
securely** and **Exit AppMonitor**. Settings also offers native configuration and
Exit controls. Closing a browser tab does not stop capture. Closing the native
window requests graceful shutdown and waits for collectors/background work to
finish; it does not terminate monitored processes.

CLI shutdown, using the same Windows user and data directory:

```powershell
.\dist\windows\AppMonitor.exe --stop
```

Advanced isolated/headless run, useful for smoke testing:

```powershell
.\dist\windows\AppMonitor.exe --headless --no-browser --port 0 --data-dir "$env:TEMP\AppMonitor-isolated"
.\dist\windows\AppMonitor.exe --stop --data-dir "$env:TEMP\AppMonitor-isolated"
```

In headless mode there is no native credential dialog; it never creates a browser
key-entry form as a fallback. Ctrl+C requests graceful shutdown in a console;
the POSIX test launcher also handles SIGTERM. Forced Windows process termination
is not a graceful shutdown; use the native window or `--stop`.
Each explicit data directory is an independent instance; normal double-click
launches use one canonical per-user directory.

## Ports, ownership and browser controls

- Bind address is always `127.0.0.1`, never `0.0.0.0`. Preferred port is **8765**.
  If occupied, the OS selects another free loopback port. The bound socket is
  passed directly to Uvicorn, avoiding a check-then-bind race.
- An OS-held file lock guards the user-data directory. A second launch reopens
  the healthy existing instance instead of starting another backend. Locks are
  released by the OS after a crash; PID-file existence is not treated as ownership.
- Native shutdown/reattach use an ephemeral instance capability and an identity
  health check. They do not signal a PID read from disk or stop an unrelated port
  owner. The private `instance.json` record is removed on orderly exit.
- Browser launch uses a local bootstrap redirect to establish an HttpOnly,
  SameSite=Strict control cookie. The ticket is an ephemeral application capability,
  **not the Gemini key**. It is never put in the React bridge. Access logging is
  disabled and responses use a no-referrer policy.
- Desktop mutations require that cookie, the exact same Origin and a custom header;
  native CLI requests use the instance capability. Host validation rejects DNS
  rebinding hostnames. Reopen from the native window if a bookmarked page has no
  valid desktop session.
- Existing monitoring APIs retain the local single-operator trust model; this is
  not multi-user authentication or an authorization system for public hosting.
  Do not expose the executable's server publicly.

## Persistent user data

Default location: **`%LOCALAPPDATA%\AppMonitorAI`**. It is independent of the install
directory, current working directory and PyInstaller's temporary `_MEIPASS` folder.
No administrator rights or write access beside the executable are required.

| Location | Content |
| --- | --- |
| `data/appmonitor.db` and SQLite sidecars | Captures, analyses, trained skops model BLOBs/provenance, investigations/approvals, security audit history and immutable performance PDF/CSV/PNG report BLOBs. |
| `preferences.json` | Theme, animation preference, sidebar and optional greeting. Hydrated before React mounts and updated on changes, including after port fallback. |
| `settings.json` | Non-secret model/agent settings and authorized source aliases. Advanced changes take effect on restart. |
| `gemini-key.dpapi` | Current-Windows-user DPAPI ciphertext; no plaintext key file. |
| `logs/desktop.log` and rotated backups | Bounded persistent logs; known keys/common secret patterns are redacted, including exception formatting. |
| `cache/matplotlib`, `cache/joblib` | Writable runtime caches, separate from immutable bundled assets. |
| `instance.lock`, `instance.json` | OS ownership lock and ephemeral control record. Do not share these or authorize them as diagnostic logs. |

Downloaded exports go to the browser's chosen download location; their original
report/model records remain in the database. Back up user data with AppMonitor
stopped. SQLite is not encrypted by the application. Windows protects the Gemini
key for the signed-in account/profile; a copied credential file is not a portable
API-key backup. Re-enter your own key on another profile/computer if needed.

An existing source installation's `backend/data` is **not automatically moved or
deleted**. To transfer history, stop both installations, back up the old database,
then copy the closed SQLite database to the desktop `data/appmonitor.db`. Do not
merge live WAL files or overwrite an existing desktop database without a backup.
Library version changes may require explicitly retraining a baseline model.

## Configure Gemini without passing the key through React

1. Open **Configure Gemini securely** in the native AppMonitor window, or request
   that native dialog from Settings.
2. Enter your key in the masked **native** field and choose the model. Leaving the
   field blank keeps the saved key; **Remove saved key** deletes it.
3. Save, then Refresh configuration in the dashboard. New settings apply immediately
   when no investigation/follow-up or security audit is running. If work is active, the dialog says
   the saved configuration requires restart; it does not change that work mid-run.

The native process calls Windows `CryptProtectData`/`CryptUnprotectData` with
current-user scope. Key material never crosses an HTTP request, React state,
browser storage or a URL, and is not written to ordinary settings or logs.
The standalone launcher ignores an ambient `GEMINI_API_KEY` and never loads CWD
or bundled `.env` files. A missing/unreadable credential disables AI with a reason,
while local monitoring, analytics and reports remain usable.

No connection probe is made when saving. Real investigations/probes require your
model/project access and can consume quota and send authorized redacted evidence
to Gemini. DPAPI does not protect against malicious software running as the same
Windows user or an administrator. Redaction cannot recognize every private datum.

Advanced non-secret configuration, in `settings.json`:

```json
{
  "model": "gemini-3.5-flash-lite",
  "log_sources": {"demo": "C:/AppMonitor/authorized-logs/demo.log"},
  "scan_roots": {"demo": "C:/AppMonitor/authorized-source"}
}
```

Fields follow [AgentConfig](../backend/app/agents/config.py), excluding `api_key` and
`configuration_error`. Existing non-secret environment settings remain supported;
the file overrides them. Empty alias maps deny source access. Do not authorize the
user-data directory, credential/control files, browser profile or unrelated private
sources. The native dialog writes only non-secret settings here.

## Security scanner configuration

The DevSecOps workspace needs a current source build; the existing published
v1.0.0 executable does not gain it from a settings change. Monitoring/analytics/
performance reports keep their existing standalone requirements. Full applicable
audit coverage additionally needs trusted external pip-audit, Node/npm and a
compatible Semgrep CLI/native engine; Bandit is bundled. No scanner is installed
automatically, and a found launcher is not a verified working engine.

Use the existing user `settings.json` fields `scan_roots`, `security_threshold`,
`security_pip_audit_executable`, `semgrep_executable`, `tool_timeout_seconds` and
`investigation_timeout_seconds`, then restart. Keep API keys in the native DPAPI
dialog, never in JSON. The packaged launcher does not load source `.env` files;
use these JSON field names for predictable packaged configuration. The
[security guide](SECURITY_AUDITING.md#windows-setup) provides exact PowerShell
tool installation/checks, preserved-settings edits, current executable rebuild,
inventory export, clean/vulnerable fixture checks and troubleshooting.

Native Semgrep compatibility depends on its build, native core and OS/architecture.
Installing its Python launcher alone does not prove it can scan. A full audit run
inside WSL is a separate environment; it cannot waive missing native dashboard
coverage. Missing tools, TLS/proxy failures, unsupported inventories and timeouts
remain incomplete under the shared fail-safe gate.

## Runtime assets and frozen compatibility

[AppMonitor.spec](../packaging/AppMonitor.spec) bundles only the production frontend,
the local Semgrep rules, font notice, Python modules, required library data and
distribution metadata. It does not copy the repository, `.env`, local datasets,
databases, reports or trained operator models.

- NumPy/SciPy/scikit-learn/Pandas native binaries are collected with standard hooks.
  skops serializer modules, including its non-enumerated legacy namespace, are
  explicitly included. Internal artifact checksums/type allowlists remain enforced.
- Matplotlib uses Agg with bundled DejaVu fonts and a writable user cache. ReportLab
  extensions/data, the production React font/assets and font license are retained.
- AI/LangGraph runtime metadata, native schemas, certificate trust data, Uvicorn
  protocols and Tcl/Tk are included. No reload or multi-worker subprocess is used.
- Bandit is bundled. A dedicated `--bandit-worker` dispatch avoids recursively
  starting the launcher through `sys.executable -m bandit`. Scanner pipes, isolated
  environments, bounded snapshots, timeout cleanup and owned-child handling remain.
- pip-audit, Node/npm and Semgrep remain external audit tools. Configured CLI
  directories make sibling helpers discoverable; fixed argv never invokes `.cmd`
  shell shims. External children receive sanitized UTF-8/private-user environment
  settings and isolated DLL/bootloader state. Bundled Bandit retains its runtime.

The console-capable bootloader preserves worker stdout and CLI controls. The native
window hides only a console owned solely by this launch, not the operator's existing
PowerShell/cmd window. A brief console/extraction delay or SmartScreen prompt is
possible for an unsigned build. No UAC elevation, service installation, startup
registration, code signing or installer is included.

## Validation and remaining acceptance

This section records **v1.0.0** packaging validation. For later source audit tests,
actual Linux scanner runs and mocked Windows DLL coverage, see
[security audit validation](VERIFICATION.md#security-audit-validation). Native
Windows execution of the new scanner integration still needs independent acceptance.

Executed locally on Linux on **11 December 2026 (Asia/Kolkata)**:

| Check | Observed result |
| --- | --- |
| Full backend suite | 316 passed; one actual Windows DPAPI test skipped |
| Frontend unit tests | 95 passed across 16 files |
| Ordinary core/agent/integrated Chromium suites | 19 + 2 + 2 passed |
| Production TypeScript/Vite build, ESLint, Ruff lint/format, Bandit, pip check | Passed |
| Actual Linux frozen executable | Built with PyInstaller; shared runtime binary smoke checks passed |
| Browser against the actual Linux frozen frontend | All eight pages, bootstrap cookie, persistent name/theme across reload and Settings exit passed; zero browser errors |

**Windows x64 CI also passed** for runtime revision
[`2875506`](https://github.com/saaraxj/ai-devsecops-monitor/commit/28755060cc52714a93df3a97722a3c9c5b28e31a):
[build and actual-executable smoke run](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254959).
The Windows source checks passed all **317 backend tests**, including real DPAPI,
and **95 frontend tests**. The packaging job built the production frontend and
actual `AppMonitor.exe`, ran the binary smoke harness successfully, and uploaded
the unsigned executable with its build manifest as the temporary CI artifact
`AppMonitor-windows-x64-unsigned`. CI artifacts expire after seven days and are
not stable release links. The existing v1.0.0 download remains in
[Download AppMonitor](../README.md#download-appmonitor).
Documentation-only follow-up changes do not alter that tested runtime revision.

The frozen run exposed and resolved skops legacy-namespace discovery and a startup
probe that initialized unnecessary transport handlers. The final probe uses direct
loopback HTTP, and no default browser is opened until the identity check succeeds.
Temporary browser configurations used a permitted alternate backend port; source
tests/assertions and ordinary startup configuration were not replaced.

Automated coverage includes launcher ownership/health gating, port conflicts,
failed startup without opening a browser, stopping during slow initialization,
graceful stop/restart, resource paths,
persistent preferences, same-origin controls, log redaction, credential failure
fallback and bundled frontend/API behavior. Actual DPAPI encryption/decryption is
a Windows-only test, skipped on Linux. Frontend tests ensure the browser never
collects or transmits a Gemini key.

Static routing normalizes Windows path separators before checking reserved API
paths and hashed assets. A cross-platform regression case exercises this Windows
behavior even when the source tests run on Linux.

The binary smoke script starts the **actual supplied executable** in a temporary
data directory with an occupied preferred port and no API key. It checks production
HTML/assets/SPA fallback, real process/system measurements and WebSocket replay,
real baseline fitting/held-out inference, PDF/CSV generation, duplicate ownership,
preferences/history/artifact hashes across restart, bundled scanner execution and
graceful CLI exit. No synthetic monitoring rows or live provider calls are used.

The local workspace is **Linux**; the Windows automated validation above ran on a
GitHub `windows-latest` x64 runner. CI exercised the executable headlessly and the
source DPAPI round-trip/corruption test. Separately, the user confirmed all 10
final acceptance tests passed, including independent launch, Gemini/agent use,
port conflicts, shutdown, persistence and clean-machine testing. See the
[v1.0.0 acceptance record](RELEASE_VERIFICATION.md#user-confirmed-final-acceptance).
The headless CI result and manual confirmation are distinct; neither certifies
every Windows configuration, PDF viewer, antivirus product or optional scanner.

For revalidation of future builds on the intended Windows computer:

- Run the full build script without skipping tests/smoke; retain its manifest/hash.
- Double-click from a read-only install folder with Python/Node absent from PATH.
- Confirm browser health gating, only one backend after repeated launch, and port fallback.
- Check Start/Stop, all pages, live WebSockets and both-mode PDF/CSV downloads.
- Save/remove a real key in the native dialog; verify no key appears in browser
  DevTools/network/storage, logs, ordinary settings or copied artifacts. A live AI
  investigation is a separate optional, quota-consuming acceptance test.
- Verify preferences/history across relaunch and a changed port, background-work
  shutdown, process exit/reuse and optional native scanner behavior.
- Record clean-machine startup, unsigned-build/antivirus behavior and native PDF
  viewer checks. Code signing/installer distribution require separate work.
