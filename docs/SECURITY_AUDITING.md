# Security auditing

The **DevSecOps** page audits explicitly authorized project directories at
development time. It runs independently of performance captures. Runtime
**AI Investigation** instead analyzes a recorded process/system interval and may
request bounded authorized log/source diagnostics as supporting evidence.
Security audits have their own gate, findings, AI review and history; they are
not automatically included in the performance PDF/CSV report service.

## Scanner prerequisites

Only applicable scanners run; a scanner with no supported target is marked
`not_applicable`. A missing required scanner never counts as a successful scan.

| Scanner | Prerequisite and supported input | Network |
| --- | --- | --- |
| pip-audit | Trusted pip-audit >=2.9,<3 executable; flat pinned Python requirements inventory. | PyPI advisory service; no target installation/resolution. |
| npm audit | Node.js/npm, matching `package.json` and npm lockfile v2/v3. | `registry.npmjs.org`; no project scripts, installation or lock generation. |
| Bandit | Installed in the source backend's development environment; bundled worker in AppMonitor.exe. Python source. | Local scan. |
| Semgrep | Separately installed compatible CLI **and native core**. Repository-local Python eval/shell and JavaScript/TypeScript eval rules. | Local rules, OSS engine, metrics/version checks disabled. |

Monitoring/analytics/performance reports do not need these extra scanner tools.
Audits, deterministic recommendations, policy and history work **without Gemini**;
current dependency advisories still require internet and working scanners. Optional
Gemini selection/review requires your model access/key/quota. The app never installs
scanners or target dependencies. Isolate optional tools to avoid SDK/dependency conflicts.

POSIX developer setup, from the repository root after normal source installation:

```sh
python3.12 -m venv .audit-venv
.audit-venv/bin/python -m pip install -r backend/requirements-security.txt
python3.12 -m venv .semgrep-venv
.semgrep-venv/bin/python -m pip install semgrep
```

Set `SECURITY_PIP_AUDIT_EXECUTABLE` and `AGENT_SEMGREP_EXECUTABLE` to the resulting
absolute CLI paths, or make trusted tools available on PATH. Windows equivalents
and independent tool checks are below. An availability indicator confirms a launcher
was found; it is not a successful scan, native engine check or Gemini connection probe.

## Authorization and running an audit

For source startup, edit `backend/.env` and restart; existing environment values
win over `.env`. Use your own absolute directories and simple 1–64 character aliases
(letters/digits/underscore/hyphen). Empty `AGENT_SCAN_ROOTS` denies access:

```dotenv
AGENT_SCAN_ROOTS={"project":"C:/Projects/my-authorized-project"}
SECURITY_GATE_THRESHOLD=high
SECURITY_PIP_AUDIT_EXECUTABLE=C:/Users/you/AppData/Local/AppMonitorAI/scanner-tools/pip-audit/Scripts/pip-audit.exe
AGENT_SEMGREP_EXECUTABLE=C:/Users/you/AppData/Local/AppMonitorAI/scanner-tools/semgrep/Scripts/semgrep.exe
```

Use POSIX absolute paths on Linux/macOS. The browser/model supplies aliases,
never arbitrary paths, commands or executable overrides. Linked paths, junctions,
traversal and inaccessible roots are denied or disclosed as incomplete coverage.
Only authorize directories you own or have explicit permission to inspect.

1. Select a configured alias in **DevSecOps**, choose a threshold and check consent.
   Dependency names/versions may be sent to PyPI/npm advisory services.
2. Choose **Run Audit**; review scanner progress and actual outcomes. Audit workflow
   completion and the gate are separate: `completed` can have an `incomplete` gate.
3. Filter findings by text/severity; inspect descriptions, advisory/rule IDs,
   package/installed versions, supplied fix targets and relative file/line references.
4. Optionally check Gemini review. Redacted bounded findings may reach the selected
   model and consume quota. AI selects applicable scanner order, prioritizes actual
   findings and proposes manual fixes; deterministic execution completes any omitted
   required coverage. Unsupported citations/numeric score/upgrade claims are withheld.
   Treat remaining prose as suggestions for human review, not verified remediation.
5. Apply compatibility-reviewed fixes manually and **Re-scan** a finished audit of
   the same alias/root. Compare remaining/new/not-observed/unverified findings.
   Moving a source rule to another line is not considered a fix. Only mutually
   completed scanner results support an absence comparison; it is not proof of security.

History, findings, scanner outcomes, gate, recommendations and comparisons persist
in the existing SQLite database. Reload or restart to view saved audits. Interrupted
work becomes interrupted/incomplete; it is never automatically replayed. One global
audit can run at once. Back up a stopped database before upgrades; it is not encrypted.

## Severity, CVSS and policy

Normalized findings retain actual advisory IDs/aliases or source rule IDs, installed
and scanner-reported patched versions, severity and references. Missing fix versions
stay absent; latest is never assumed safe. npm upgrade targets are only attributed
to the affected package when the scanner names that package.

Severity labels are Info/Low/Medium/High/Critical/Unknown. npm Moderate and Semgrep
Warning map to Medium; Semgrep Error maps to High. Published numeric CVSS scores
are shown only when supplied and valid (0–10); published zero is **0.0**, not missing.
If a label is unavailable but a published score exists, standard score bands supply
the severity (0 Info, >0 Low, >=4 Medium, >=7 High, >=9 Critical). Missing severity
and missing CVSS remain unknown/unavailable. AI produces no authoritative scores.
Home headroom and investigation evidence-support scores are separate concepts.

| Gate | Deterministic meaning | CLI exit |
| --- | --- | --- |
| passed | All required applicable coverage completed, no unknown severity and no threshold breach | 0 |
| failed | A known finding meets/exceeds the threshold, even when other coverage is incomplete | 1 |
| incomplete | Missing/error/partial coverage, unknown severity, unsupported inventory or no supported targets, with no known breach | 2 |

Default **high** blocks High and Critical. Supported thresholds: low, medium, high,
critical. Known findings below threshold can coexist with a passed gate. Unsupported
or missing scanners and unknown severity cannot be bypassed by choosing Critical.
No applicable supported targets is incomplete, not a clean audit.

## Inventories and production scope

Python accepts flat `name==version` inventories with comments in UTF-8/BOM UTF-8 or
BOM-marked UTF-16. PowerShell exports are validated and copied privately to UTF-8.
A `requirements*.lock` in a manifest directory takes precedence over that directory's
requirements text files. Each Python manifest directory needs a supported inventory;
poetry/uv/pyproject files are not resolved automatically. Includes, ranges, options,
URLs, markers and editable installs are unsupported. Do not delete unsupported
entries merely to obtain a pass. An inventory covers only the packages it lists.

npm requires lockfile v2/v3 and matching `package.json`; workspaces, links, oversized
or missing locks remain incomplete. npm uses a fixed registry, private empty configs
and `--ignore-scripts --package-lock-only`. Python uses `--disable-pip --no-deps`.
No original source, lock or requirements file is modified by a scan.

Production scope excludes nested tests/fixtures/browser tests, `*.test.*`/`*.spec.*`,
node_modules, generated/cache/build output, credential directories and virtual
environments (including custom names with `pyvenv.cfg`). Explicitly selected fixture
trees remain scannable. Up to 40 declared exclusions are shown separately from
unreadable/skipped supported files: declared scope exclusions alone are not scan
failures, while actual partial coverage prevents a pass.

Shared source scanning uses private project-root/ignore configuration so Semgrep's
built-in test ignores cannot silently hide copied fixture targets. Its reported
source inventory must confirm coverage. Bandit ignores project `nosec` suppressions.
Local Semgrep rules are a small pattern set, not a comprehensive bug/security catalog.

| Bound | Limit |
| --- | --- |
| Snapshot | 512 supported files/manifests, 8 MiB, 1,000 visited directories |
| Individual source / manifest | 64 KiB / 2 MiB |
| Per dependency scanner | Four inventories; at most 1,000 unique Python pins |
| Source adapter | 128 files / 1 MiB; up to 100 findings per adapter |
| Scanner output / combined stored findings | 2 MiB stdout+stderr / 500 findings |
| Scanner timeout | `AGENT_TOOL_TIMEOUT_SECONDS`: 20 default, 1–60 |
| Scanner/investigation budget | `AGENT_TIMEOUT_SECONDS`: 150 default, 1–600; AI requests separately bounded |

Limits, unreadable supported files, malformed JSON, omitted source targets and
scanner failures remain visible and prevent full passing coverage. This is advisory
and pattern analysis, not full SAST, secrets detection, exploit validation, a
penetration test or runtime causation proof.

## CLI and GitHub Actions

From `backend`, for a directory you explicitly authorize (POSIX interpreter shown):

```sh
.venv/bin/python -m scripts.security_gate --project /absolute/authorized/project --authorized --threshold high --output data/my-audit.json
```

Windows uses `.venv\Scripts\python.exe`. Optional trusted paths:
`--pip-audit-executable` and `--semgrep-executable`. `--python-lock` explicitly
selects a separate reviewed flat inventory; no resolution or installation follows.
`--output` creates a new JSON artifact and refuses to overwrite an existing file.
The CLI does not use Gemini; inspect both its gate and individual scanner statuses.

The existing [`final-security` job](../.github/workflows/ci.yml) provisions isolated
audit tools, exports its already-resolved backend environment, and audits backend
source plus the frontend lockfile. It reuses
[`security_gate`](../backend/app/security/policy.py), uses no Gemini, has a 12-minute
job bound and uploads `backend/data/m9-*-security.json` plus the real adapter smoke
result in `milestone-6-security`. The artifact/step names are historical identifiers.
Failed **and incomplete** exits fail the check. Set repository Actions variable
`SECURITY_GATE_THRESHOLD` (default high); locally set the environment variable or
use `--threshold`. Invalid configuration fails closed. Inspect actual run/artifact
results rather than equating a configured workflow with a passing audit.
GitHub Actions was disabled during v1.1.0 release validation; that release was
validated manually, and no hosted CI pass is claimed.

## Windows setup

Run these commands only for a checkout/projects you own. They use existing fixture
inventories, never execute `unsafe.py`, and never install fixture dependencies.
Optional tool provisioning installs scanner tools into separate user environments,
not into the monitored project or the packaged application.

```powershell
$Repo = (Get-Location).Path
$Clean = Join-Path $Repo 'backend\tests\fixtures\security\clean'
$Vulnerable = Join-Path $Repo 'backend\tests\fixtures\security\vulnerable'
if (!(Test-Path "$Clean\requirements.txt")) { throw 'Run from the checkout root' }
$ToolHome = Join-Path $env:LOCALAPPDATA 'AppMonitorAI\scanner-tools'
$AuditEnv = Join-Path $ToolHome 'pip-audit'
$SemgrepEnv = Join-Path $ToolHome 'semgrep'

# Optional operator setup; Python 3.12 x64 and Node/npm are prerequisites.
py -3.12 -m venv $AuditEnv
& "$AuditEnv\Scripts\python.exe" -m pip install --upgrade 'pip-audit>=2.9,<3'
py -3.12 -m venv $SemgrepEnv
& "$SemgrepEnv\Scripts\python.exe" -m pip install --upgrade semgrep
$PipAudit = Join-Path $AuditEnv 'Scripts\pip-audit.exe'
$Semgrep = Join-Path $SemgrepEnv 'Scripts\semgrep.exe'
& $PipAudit --version
& $Semgrep --version
node.exe --version
npm.cmd --version
git --version
```

If installation cannot supply a matching native Semgrep core for your Windows
version/architecture, stop claiming full coverage. Some Semgrep distributions have
native Windows code paths, but older/incompatible wheels or missing native runtime
libraries can still fail. **A Python launcher existing is not a working native
engine.** Do not configure `semgrep-core.exe`, `wsl.exe`, a Linux binary or a shell
wrapper as `semgrep_executable`. WSL is a separate fallback: install/run the whole
security-audit CLI and all scanners inside WSL against an explicitly authorized project. This
does not make the native Windows dashboard's Semgrep coverage complete and does
not silently import a passing result into that dashboard.

Check the actual tools outside AppMonitor first:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$Cache = Join-Path $env:TEMP ('AppMonitor-audit-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Cache | Out-Null
& $PipAudit --disable-pip --no-deps --timeout 10 --progress-spinner off --cache-dir $Cache -r "$Clean\requirements.txt" --format json --output "$Cache\clean.json"
"Clean pip-audit exit: $LASTEXITCODE"
Get-Content "$Cache\clean.json" -Raw | ConvertFrom-Json
& $PipAudit --disable-pip --no-deps --timeout 10 --progress-spinner off --cache-dir $Cache -r "$Vulnerable\requirements.txt" --format json --output "$Cache\vulnerable.json"
"Vulnerable pip-audit exit: $LASTEXITCODE"
Get-Content "$Cache\vulnerable.json" -Raw | ConvertFrom-Json

$Rules = Join-Path $Repo 'backend\app\agents\semgrep_rules.yml'
& $Semgrep scan --oss-only --jobs 1 --config $Rules --json --metrics=off --disable-version-check --no-git-ignore --timeout 5 --max-target-bytes 65536 $Clean
"Clean Semgrep exit: $LASTEXITCODE"
& $Semgrep scan --oss-only --jobs 1 --config $Rules --json --metrics=off --disable-version-check --no-git-ignore --timeout 5 --max-target-bytes 65536 $Vulnerable
"Vulnerable Semgrep exit: $LASTEXITCODE"
```

With the tested advisory feeds, clean pip-audit returned 0 and vulnerable returned
1. Semgrep returns **0 even when findings exist**, because `--error` is not used;
inspect JSON `results` for `python-eval`/`python-shell-true`. Any startup, rules or
parse error is not a clean scan. Advisory feeds may change after this validation.
These fixture scans load/parse the actual local rules. Avoid using `--validate`
as an offline prerequisite: the tested Semgrep build downloads a separate
`p/semgrep-rule-lints` metacheck pack in that mode, which timed out in the recorded Linux
environment. Application audit scans do not use that mode or download those registry rules.
If a standalone command fails, inspect that local console for details; do not post
raw logs containing proxy credentials, source text or tokens. For corporate TLS,
set `REQUESTS_CA_BUNDLE` to the trusted PEM bundle (npm: `NODE_EXTRA_CA_CERTS`) and
configure `HTTPS_PROXY` as required. Never disable certificate verification.

For source startup in the same PowerShell session, set the existing configuration:

```powershell
$env:AGENT_SCAN_ROOTS = @{ clean=$Clean; vulnerable=$Vulnerable; appmonitor=$Repo } | ConvertTo-Json -Compress
$env:SECURITY_PIP_AUDIT_EXECUTABLE = $PipAudit
$env:AGENT_SEMGREP_EXECUTABLE = $Semgrep
$env:AGENT_TOOL_TIMEOUT_SECONDS = '60'
$env:AGENT_TIMEOUT_SECONDS = '300'
# Then use the existing backend and frontend startup commands.
```

Use the [published v1.1.0 executable](../README.md#download-appmonitor) or build
the source revision you intend to test. Older executables do not acquire source
fixes automatically. The following example uses the existing local Windows build
workflow; stop AppMonitor before editing settings and preserve non-secret values:

```powershell
# From the checkout root; this is the existing build workflow.
powershell -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-windows.ps1
if ($LASTEXITCODE -ne 0) { throw 'Windows build/smoke failed' }
& "$Repo\dist\windows\AppMonitor.exe" --stop
$SettingsFile = Join-Path $env:LOCALAPPDATA 'AppMonitorAI\settings.json'
$Settings = if (Test-Path $SettingsFile) { Get-Content $SettingsFile -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
$Settings | Add-Member -NotePropertyName scan_roots -NotePropertyValue @{clean=$Clean; vulnerable=$Vulnerable; appmonitor=$Repo} -Force
$Settings | Add-Member -NotePropertyName security_pip_audit_executable -NotePropertyValue $PipAudit -Force
$Settings | Add-Member -NotePropertyName semgrep_executable -NotePropertyValue $Semgrep -Force
$Settings | Add-Member -NotePropertyName tool_timeout_seconds -NotePropertyValue 60 -Force
$Settings | Add-Member -NotePropertyName investigation_timeout_seconds -NotePropertyValue 300 -Force
New-Item -ItemType Directory -Path (Split-Path $SettingsFile) -Force | Out-Null
[System.IO.File]::WriteAllText($SettingsFile, ($Settings | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
& "$Repo\dist\windows\AppMonitor.exe"
# Open DevSecOps in the freshly built application.
```

Do not put Gemini keys in this JSON; retain the existing native secure key dialog.
Select `clean`, consent and Run Audit; all four scanners must complete before a
pass is possible. Select `vulnerable`, consent and run; expect actual source and
dependency findings. A missing Semgrep native engine must remain incomplete.

### Whole repository: explicit resolved inventory

The repository's range-based requirements are **not a lockfile**. Normal audits
must not install/resolve them, skip them or report them clean. For an existing
resolved backend environment, export a separate inventory and use the shared CLI:

```powershell
$BackendPython = Join-Path $Repo 'backend\.venv\Scripts\python.exe'
$Inventory = Join-Path $Cache 'requirements-resolved.lock'
$RepositoryResult = Join-Path $Cache ('repository-audit-' + [guid]::NewGuid().ToString('N') + '.json')
& $BackendPython -m pip freeze | Set-Content -Path $Inventory -Encoding UTF8
Push-Location (Join-Path $Repo 'backend')
try {
  & $BackendPython -m scripts.security_gate --project $Repo --authorized --python-lock $Inventory --pip-audit-executable $PipAudit --semgrep-executable $Semgrep --output $RepositoryResult
  "Shared gate exit: $LASTEXITCODE"
} finally { Pop-Location }
```

Gate exits: 0 passed, 1 known threshold breach, 2 incomplete. For the dashboard,
manually place a reviewed flat `requirements-audit.lock` in the authorized
`backend` directory instead of using the CLI-only `--python-lock` override; the
existing lock preference applies. Never overwrite the range-based requirements.
An export with editable/URL/marker entries remains unsupported; review those
entries rather than deleting them to obtain a false pass. An inventory covers
only the environment/packages it actually lists. Remove your temporary inventory
after local testing if you do not intend to retain it.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| No authorized projects | Configure source `AGENT_SCAN_ROOTS` or packaged `scan_roots` and restart. Use an alias, not a browser-supplied path. |
| Scanner unavailable | Verify the absolute CLI exists, has no appended arguments/shell shim, and works in the same user's environment. Restart after PATH changes. |
| pip-audit returns no valid JSON | Check tool version/CLI flags, flat inventory/encoding, standalone scan and private-temp permissions. Invalid output is never accepted as clean. |
| TLS/proxy/advisory connection failure | Allow PyPI/npm, configure standard proxy and trusted CA variables; never disable certificate verification. Dependency feeds need internet even without Gemini. |
| Semgrep `scanner_failed`, native/Python runtime or missing core | Run the actual local fixture command. Match OS/architecture, CLI and native runtime; an installed Python launcher alone is insufficient. Use a whole-audit WSL fallback if needed; native coverage stays incomplete. |
| Semgrep rules/arguments rejected | Use the bundled rule path and a compatible CLI supporting the documented flags. Reinstall/rebuild if bundled rules are missing. |
| Timeout/output/target limit | Review the sanitized reason, select a smaller authorized production root or raise existing bounded timeouts; do not waive required scans. |
| Windows access denied or executable cannot start | Check trusted installation, antivirus/quarantine and temp permissions. The rebuilt app preserves SYSTEMROOT, private APPDATA, UTF-8 and external DLL isolation. |
| Zero findings with incomplete gate | Inspect every scanner, unknown severity and supported-target coverage; zero findings is not proof of a clean scan. |
| Gemini unavailable | Continue deterministic scanning/advice/gate/history. Verify key/model/quota separately; do not assume a configured key is a live provider check. |

Subprocess stderr is bounded in memory and classified into fixed allowlisted
messages with exit codes, never raw excerpts or stack traces in the dashboard/DB.
OS transport/CA settings are forwarded only as needed. External Windows scanners
are isolated from PyInstaller DLL/PATH/bootloader state; the bundled Bandit worker
retains its own runtime. This behavior has mocked API regression coverage; native
acceptance is version/platform-specific, as recorded in [verification](VERIFICATION.md#security-audit-validation).

## Local acceptance checklist

1. Use the current source or a matching rebuilt executable. Back up your stopped
   application's database.
   Use the existing source installation/start commands, or build on Windows using
   [the packaging guide](WINDOWS_PACKAGING.md). Record the exact build revision and scanner versions.
2. Make a disposable copy of the controlled clean and vulnerable fixture folders.
   Authorize **only those copies** with distinct `AGENT_SCAN_ROOTS` aliases (or
   packaged `scan_roots`). Configure trusted optional scanners if you want full
   coverage. Restart and open **DevSecOps** from navigation.
3. Leave Gemini unchecked. Select the vulnerable copy: Run Audit stays disabled
   until consent is checked. Run it. With all tools available, expect Failed,
   actual rule/advisory IDs and file/line references. Missing CVSS must read
   Unavailable. No `must-not-run.txt`, node_modules, lock changes or source edits
   should appear in your fixture copy.
4. Open each finding's manual advice. In **your disposable copy only**, manually
   replace the unsafe Python code with `answer = 42` and use the clean fixture's
   dependency inventories. Re-check consent and choose Re-scan. With all four
   scanners completing, expect Passed and previous findings “not observed.” A
   missing scanner or network failure should instead give Incomplete. Compare
   evidence before concluding that any real project is fixed.
5. Restart/reload: audit history must persist. Test filters, keyboard access,
   mobile navigation, table horizontal scrolling and both themes. Compare known
   High findings under High versus Critical thresholds; unknowns still block a pass.
6. Temporarily configure a nonexistent scanner executable and restart. Confirm
   Unavailable/Incomplete, never Passed. Remove the test override afterward.
   Try an alias not configured in the backend: the API must deny it; the UI must
   never offer a free-form directory or command field.
7. Optionally configure Gemini using the existing secure workflow, refresh the
   page and explicitly opt in. Expect cited review suggestions or a clear
   unavailable state. Findings/gate must work with no key. Live provider quality
   and quota are for local acceptance; deterministic tests used controlled providers.
8. Exercise a normal monitoring capture, ML analysis, investigation, personalization
   change and report export. On Windows, run the existing build/smoke workflow,
   launch the resulting executable, verify history/preferences and stop cleanly.
   Review the exact source/build manifest, scanner outcomes and unresolved
   advisories before distributing a new build; CI evidence applies only if run.

## Known limitations and validation

The [verification record](VERIFICATION.md#security-audit-validation) separates real
Linux scanner executions, controlled providers, Windows mocks and maintainer-reported
native acceptance. The original four orjson advisories were confirmed and the two
client dependency paths migrated to upstream-supported meteorjson. The final recorded
production scan passed the unchanged High gate with 64 Low source findings and no
dependency/unknown findings; all 99 packaging pins audited clean. Earlier incomplete
results remain historical, not a guarantee about a later inventory or advisory feed.

See [dependency security and maintenance](TECHNICAL_REFERENCE.md#dependency-security-and-maintenance)
for authoritative CVE scores, the remediation chain and the temporary fork's
**31 May 2027** maintenance deadline. No scores or safe patched versions were invented.
The maintainer validated the published Windows build manually with Actions disabled;
optional native scanners still require compatible local installations and acceptance
on the intended OS. Missing scanners must remain incomplete.

AI recommendations require human review. No multi-user authentication, automatic
remediation, remediation PR creation or dependency installation is offered. Keep the
backend on loopback and protect SQLite/backups. Use the [Windows guide](WINDOWS_PACKAGING.md)
for rebuild, upgrade and checksum checks and [release notes](releases/v1.1.0.md) for
published changes and prerequisites.
