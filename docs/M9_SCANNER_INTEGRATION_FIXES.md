# M9 scanner integration fixes

These fixes stay on `feature/devsecops-security-audit-m9` and PR #21. The security
gate and existing application design/features are retained. No release is published.

## Findings and corrections

- Windows `os.environ` normalizes keys to uppercase. The old case-sensitive
  allowlist checked `SystemRoot` and could omit required `SYSTEMROOT`. OS transport
  variables now match case-insensitively. Child HOME/APPDATA/LOCALAPPDATA remain
  private; Python output is explicitly UTF-8 rather than inherited console encoding.
- External scanners no longer inherit PyInstaller `_PYI_*` bookkeeping or bundled
  DLL directories on PATH. A frozen Windows app temporarily clears its inherited
  `SetDllDirectoryW` value around external CreateProcess and restores it in `finally`.
  The bundled Bandit worker retains its own bootloader/DLL settings. Launches are
  serialized during that brief operation. A DLL setup failure cannot leave an
  already-started scanner orphaned.
- Executable configuration accepts a quoted absolute path or environment-variable
  expansion, not command arguments or `.cmd`/`.bat`/`.ps1` shims. The configured
  executable's directory is added to its child's PATH so sibling native/Python
  helper launchers can be found even when Explorer has an old PATH.
- pip-audit still uses `--disable-pip --no-deps`: **no dependency installation or
  resolution**. Validated pins (including UTF-16/BOM PowerShell exports) are copied
  into a private UTF-8 requirements file. Its own network timeout and the outer
  process deadline are bounded. JSON accepts a UTF-8 BOM; malformed/absent JSON,
  incompatible CLI versions and non-success exit codes remain incomplete.
- Semgrep uses the bundled absolute local rule path, `--oss-only`, one worker and
  bounded local scans. No registry rules, paid engine or automatic installation.
  Its project root and empty ignore file point to the owned private snapshot;
  this overrides built-in test ignores for explicitly selected fixtures without
  changing the original project. Reported target inventory is checked: zero
  findings with missing/skipped copied targets cannot produce a passing audit.
  Errors identify missing native engines, incompatible CLI flags, local rule
  validation, runtime loading, permissions, TLS/proxy and timeouts where recognizable.
- stderr is bounded in memory and classified into **fixed allowlisted messages**.
  No raw stderr, stack traces, proxy credentials or arbitrary error excerpts are
  returned/persisted. Exit codes are retained. Unknown failures say so and point to
  standalone commands; they are not guessed into successful scans.
- Normal production snapshots exclude nested `tests`, `test`, `__tests__`,
  `fixtures`, browser test directories, `*.test.*`/`*.spec.*`, generated/cache output,
  node_modules and environments containing `pyvenv.cfg`. The selected root itself
  is not filtered by its name: selecting `.../fixtures/security/clean` or
  `.../fixtures/security/vulnerable` still scans it. Up to 40 declared exclusions
  are displayed separately; unreadable files/links/limits still cause incomplete
  coverage. Required applicable scanners and the fail-safe policy are unchanged.

The old pip-audit argv returned valid JSON on Linux; the exact original Windows
failure was **not reproduced on Windows here**. The environment, frozen-process
and encoding defects were corrected, but native acceptance remains required.

## Exact Windows verification (PowerShell, from this checkout's root)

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
M9 CLI and all scanners inside WSL against an explicitly authorized project. This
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
`p/semgrep-rule-lints` metacheck pack in that mode, which timed out in this Cloud
environment. M9 audit scans do not use that mode or download those registry rules.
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

For the packaged application, **rebuild this branch or use its Windows CI build**;
an older downloaded executable does not acquire source fixes. Use the existing
`packaging/build-windows.ps1` workflow, then stop AppMonitor before editing its
user settings. Preserve existing non-secret settings:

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

## Validation and limitations

Actual Linux validation used pip-audit 2.10.1, Semgrep 1.189.0 and the existing
Bandit/npm installations. Real scanner execution is separated from simulated
Windows/failure coverage below:

| Validation | Actual result |
| --- | --- |
| Four real scanners, clean fixture | All completed; 0 findings; gate passed (exit 0) |
| Four real scanners, vulnerable fixture | All completed; 12 findings: 3 High, 5 Medium, 1 Low, 3 unknown; gate failed (exit 1) |
| Four real scanners, whole production repository with explicit resolved inventory | All completed; 127 source files; no test fixture paths in findings; 48 Low source findings plus 4 unknown-severity dependency advisories; gate incomplete (exit 2) |
| Real pip-audit, PowerShell-style BOM UTF-16 inventory | Completed; clean `six==1.17.0` inventory; no source writes |
| Real pip-audit, deliberately unreachable proxy with NO_PROXY cleared | Incomplete; exit 1 and sanitized proxy/network advice; fake credentials withheld |
| Real Semgrep, deliberately invalid CLI flag | Exit 2; sanitized incompatible-CLI diagnostic |
| Real Semgrep, explicitly selected nested `tests/vulnerable.test.py` | Before fix: silently omitted/0 findings. After fix: `python-eval` found at line 1, target coverage confirmed |
| Final backend suite | 379 passed, 1 Windows-only DPAPI test skipped; 2 existing WebSocket deprecation warnings |
| Focused scanner/M9/agent suite | 91 passed; includes real Bandit/Python subprocess tests and explicitly mocked Windows DLL/bootloader/CLI failure tests |
| Frontend unit suite | 100 passed across 17 files |
| Security / agent / integration / existing browser suites | 2 / 2 / 2 / 19 passed |
| Ruff lint/format, application Bandit scan, pip check, frontend lint and production build | Passed; existing Vite large-chunk advisory remains |

The whole-repository gate remains incomplete for the observed
`orjson==3.13.0` advisories `PYSEC-2026-4403`, `PYSEC-2026-4404`,
`PYSEC-2026-4405`, `PYSEC-2026-4406`: the feed returned no severity, CVSS or
patched version. No severity was invented, dependency silently removed or package
upgraded to turn the gate green. Range-based source requirements also remain
incomplete without a reviewed pinned inventory. Large projects can still exceed
the existing bounded coverage limits; select smaller authorized production roots
instead of weakening the gate.

Native Windows PE execution, DLL APIs and native Semgrep startup cannot be verified
on this Linux host; mocked API tests are not native acceptance. No live Gemini
calls, paid engine usage, dependency remediation, release or merge was performed.
