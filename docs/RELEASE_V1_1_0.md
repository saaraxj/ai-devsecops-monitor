# v1.1.0 release preparation and manual publication

**Prepared candidate, not published.** This branch starts from merged documentation
main `9e557ea`. Release identity is `1.1.0`; report presentation, ML pipeline and
evidence-rubric versions are separate compatibility identifiers and are retained.
M9 local acceptance was reported complete by the maintainer; the checks below
record this release candidate's validation without inventing a new Windows run.
The README continues linking the published v1.0.0 executable until a v1.1.0 asset
is available. No tag, release or merge is created by release preparation.

## Version and compatibility

`backend/app/__init__.py` defines the backend/launcher release. FastAPI/OpenAPI,
native window/`--version`, PyInstaller Windows file/product metadata and the build
manifest read that identity. Frontend package/lock metadata is 1.1.0 and Settings
reads the package version. A regression check prevents backend/frontend drift.
Third-party dependency and stored report/model/schema versions were not rewritten.

`%LOCALAPPDATA%\AppMonitorAI` remains the default unversioned data directory.
Replacing the exe does not delete settings, native user-bound DPAPI credentials,
preferences, captures, models or reports. SQLite initialization is additive; no
database reset/migration downgrade is required. Stop before backups or replacement.
Source-installation databases are not automatically moved into the desktop profile.

The existing recipe bundles the compiled DevSecOps page, `app.security` modules,
local Semgrep rules and Bandit worker. pip-audit, Node/npm and Semgrep remain
external tools. Missing tools produce actionable unavailable/incomplete results
while existing monitoring remains usable. The smoke harness exercises that case
without Gemini, including saved audit/settings/preferences/report persistence.

## Build locally on Windows x64

Prerequisites: Git, Python **3.12 x64** with Tcl/Tk, Node **22.12+ or 24 LTS** with
npm, and a modern browser. Run PowerShell from the checkout root. Use an approved,
committed release revision and a clean working tree; do not build a publishable
binary from unreviewed local edits. Commands below build/test only, not publish.

```powershell
git fetch origin
git switch release/v1.1.0
git pull --ff-only origin release/v1.1.0
if (git status --porcelain) { throw 'Commit/stash your changes before a release build' }
py -3.12 --version
node --version
npm.cmd --version
powershell -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-windows.ps1
if ($LASTEXITCODE -ne 0) { throw 'Build/tests/smoke failed; do not publish' }
```

The existing script recreates only disposable `.build-venv`, uses the packaging
constraints and frontend lockfile, runs backend/frontend tests, freezes the app,
runs the actual supplied binary smoke and writes build provenance. It does not
remove the user profile. Do not use `-SkipTests`/`-SkipSmoke` for release acceptance.
PyInstaller cannot cross-compile a Windows PE on Linux.

## Test the actual packaged application

```powershell
$ReleaseRepo = (Get-Location).Path
$ReleaseExe = Join-Path $ReleaseRepo 'dist\windows\AppMonitor.exe'
$ReleaseManifest = Join-Path $ReleaseRepo 'dist\windows\AppMonitor.build.json'
& $ReleaseExe --version
if ($LASTEXITCODE -ne 0) { throw 'Version command failed' }
$FileVersion = (Get-Item $ReleaseExe).VersionInfo
if ($FileVersion.FileVersion -ne '1.1.0' -or $FileVersion.ProductVersion -ne '1.1.0') { throw 'Wrong Windows version metadata' }
& .\.build-venv\Scripts\python.exe .\packaging\smoke.py --executable $ReleaseExe
if ($LASTEXITCODE -ne 0) { throw 'Packaged smoke failed' }
```

The smoke uses a temporary owned profile and source fixture. It verifies version,
production assets/APIs, real process/system capture, baseline fitting/inference,
both-mode PDF/CSV, duplicate/port fallback, restart persistence, real bundled
Bandit findings and an incomplete DevSecOps gate with deliberately missing
external scanners. Source fixture text is scanned, never executed. This does not
replace interactive Windows/scanner/upgrade acceptance.

For a fresh no-key UI check, launch an isolated profile:

```powershell
$FreshProfile = Join-Path $env:TEMP ('AppMonitor-v110-fresh-' + [guid]::NewGuid().ToString('N'))
& $ReleaseExe --data-dir $FreshProfile
```

Check all nine pages in dark/light, captures, analytics/anomalies, PDF downloads,
and clear scanner/provider unavailable messages. Configure external tools and
owned clean/vulnerable aliases using the exact
[Windows scanner guide](SECURITY_AUDITING.md#windows-setup). Test actual pip-audit,
npm, Bandit and native Semgrep; a found launcher or mocked test is insufficient.
Explicitly opt in before a live Gemini investigation/remediation check; it may
consume quota. Keys stay in the native DPAPI dialog, never React/settings JSON.
Exit AppMonitor gracefully before continuing; closing its browser tab alone does
not stop the application. Use the same PowerShell session for the variables below.

For upgrade testing, stop the normal instance and back up its existing profile,
then launch a **copy**, on the same Windows account, with the new executable:

```powershell
& $ReleaseExe --stop
$ExistingProfile = Join-Path $env:LOCALAPPDATA 'AppMonitorAI'
$UpgradeCopy = Join-Path $env:TEMP ('AppMonitor-v110-upgrade-' + [guid]::NewGuid().ToString('N'))
if (!(Test-Path $ExistingProfile)) { throw 'Existing v1.0.0 profile not found' }
Copy-Item -Path $ExistingProfile -Destination $UpgradeCopy -Recurse
& $ReleaseExe --data-dir $UpgradeCopy
```

Verify old captures/metrics, report versions and original PDF bytes, preferences,
settings and secure key availability. Record a new capture/audit and restart to
verify both old and new history. DPAPI credentials belong to the original Windows
user/profile; a copied encrypted file is not an account-independent key backup.
Keep the stopped original profile/backup until acceptance. No uninstall/delete/reset
step is needed to upgrade. Record the exact build hash and scanner/OS versions.

## Calculate and verify SHA-256

After testing, preserve these exact bytes; rebuilding changes the artifact.

```powershell
$ReleaseBuild = Get-Content $ReleaseManifest -Raw | ConvertFrom-Json
$ReleaseHash = (Get-FileHash -Algorithm SHA256 $ReleaseExe).Hash.ToLowerInvariant()
if ($ReleaseBuild.app_version -ne '1.1.0') { throw 'Wrong build manifest version' }
if ($ReleaseBuild.sha256 -ne $ReleaseHash) { throw 'Executable hash differs from build manifest' }
if ($ReleaseBuild.source_dirty) { throw 'Dirty-source build is not ready to publish' }
$ReleaseCommit = $ReleaseBuild.source
if ((git rev-parse HEAD).Trim() -ne $ReleaseCommit) { throw 'Checkout differs from tested build source' }
$ChecksumFile = Join-Path $ReleaseRepo 'dist\windows\AppMonitor.sha256'
[System.IO.File]::WriteAllText($ChecksumFile, "$ReleaseHash  AppMonitor.exe`n", [System.Text.UTF8Encoding]::new($false))
Get-FileHash -Algorithm SHA256 $ReleaseExe
```

Keep the exe, `AppMonitor.build.json`, checksum and local test record together.
Never commit executables, profiles, databases, DPAPI files or transient reports.
The manifest is generated provenance; a file merely existing is not validation.

## Manual GitHub publication — only after approval

**Do not run this section until the PR/release revision is approved and actual
Windows executable/scanner/upgrade testing succeeds.** Resolve/review any failed
or incomplete security gate without inventing severity or waiving scanners.
Install GitHub CLI if needed; publishing needs maintainer permission. This block
creates a draft release/uploads, and the final separate command publishes it and
its tag. These commands are instructions, not actions performed by this branch.

```powershell
gh --version
gh auth login --hostname github.com --git-protocol https --web
gh auth status --hostname github.com
gh release create v1.1.0 --repo saaraxj/ai-devsecops-monitor --draft --target $ReleaseCommit --title 'AppMonitor AI v1.1.0' --notes-file docs/releases/v1.1.0.md $ReleaseExe $ReleaseManifest $ChecksumFile
gh release view v1.1.0 --repo saaraxj/ai-devsecops-monitor --json url,isDraft,targetCommitish,assets
```

Review the draft, exact source commit, notes, executable/hash and attached manifests
in GitHub. If an approved draft already exists, inspect it before any upload; do not
blindly overwrite an asset that testers have approved. After final manual approval:

```powershell
gh release edit v1.1.0 --repo saaraxj/ai-devsecops-monitor --draft=false --latest
gh release view v1.1.0 --repo saaraxj/ai-devsecops-monitor --json url,isDraft,publishedAt,assets
```

Do not mark an untested candidate latest, claim signing, or substitute a Linux
executable. No release tag or publication command is run by the agent.

## Update the README only after the asset is available

Use a separate post-publication docs PR. The script verifies published asset
metadata and the public download before changing the bounded download section;
historical v1.0.0 validation records remain unchanged.

```powershell
$Published = gh release view v1.1.0 --repo saaraxj/ai-devsecops-monitor --json isDraft,assets | ConvertFrom-Json
if ($Published.isDraft -or !($Published.assets.name -contains 'AppMonitor.exe')) { throw 'Published executable is not available' }
$DownloadUrl = 'https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.exe'
Invoke-WebRequest -Uri $DownloadUrl -Method Head -MaximumRedirection 10 -UseBasicParsing | Out-Null
git switch main
git pull --ff-only origin main
git switch -c docs/v1.1.0-download
$ReadmeFile = Join-Path (Get-Location).Path 'README.md'
$ReadmeText = [System.IO.File]::ReadAllText($ReadmeFile)
$PublishedDownload = @'
## Download AppMonitor

**[Download AppMonitor v1.1.0 for Windows x64 — AppMonitor.exe](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.exe)**

The published Windows release is **v1.1.0**, including the DevSecOps workspace.

'@
$DownloadSection = '(?s)## Download AppMonitor\r?\n.*?(?=The standalone monitoring application)'
if ([regex]::Matches($ReadmeText, $DownloadSection).Count -ne 1) { throw 'README structure changed; review manually' }
$ReadmeText = [regex]::Replace($ReadmeText, $DownloadSection, $PublishedDownload + "`n")
[System.IO.File]::WriteAllText($ReadmeFile, $ReadmeText, [System.Text.UTF8Encoding]::new($false))
git diff -- README.md
git add README.md
git commit -m 'docs: link published v1.1.0 executable [skip ci]'
git push -u origin docs/v1.1.0-download
gh pr create --repo saaraxj/ai-devsecops-monitor --base main --head docs/v1.1.0-download --title 'docs: link published v1.1.0 Windows release' --body 'Switch the download only after confirming the published executable is available.'
```

Review that docs PR manually. These instructions do not change today's download
link or authorize the agent to publish/merge.

## Actual preparation validation and readiness

These checks ran on Linux against the release working tree based on `9e557ea`.
The temporary Linux validation binary is not a Windows release asset; its manifest
records a dirty working tree because validation preceded the preparation commit.
Build the publishable Windows artifact from the final approved clean commit.

| Check | Actual result |
| --- | --- |
| Backend regression suite | 383 passed, 1 Windows-only DPAPI skip; 2 existing WebSocket deprecation warnings |
| Frontend lint/unit/build | Passed; 100 tests / 17 files; existing Vite large-chunk advisory |
| Browser core/agent/integration/security | 19 / 2 / 2 / 2 passed |
| Release/upgrade tests | Backend/frontend/lock/OpenAPI versions agree; CLI leaves user data untouched; pre-audit schema, settings/opaque credential bytes, sessions and original PDF bytes preserved across two startups |
| Actual PyInstaller Linux binary | Built with 6.22.3; `--version` 1.1.0; extended binary smoke passed: real monitoring, ML, PDF/CSV, duplicate/port fallback, settings/preferences/report/audit persistence, bundled Bandit and missing-scanner incomplete gate |
| Browser against actual frozen frontend | All nine pages loaded; Settings reports v1.1.0; DevSecOps displays actual B602 finding; no page errors |
| External scanners through actual Linux frozen backend | pip-audit/npm/Bandit/Semgrep completed: clean fixture passed with 0 findings, vulnerable fixture failed with 12 findings |
| Actual source security audits | Four tools completed clean/vulnerable and production scopes; production gate incomplete: 64 Low source findings and 4 unknown-severity orjson advisories |
| Windows version resource | Serialized using PyInstaller's resource encoder with 1.1.0 metadata; no native Windows API/PE execution |
| Ruff/format, application Bandit and pip check | Passed |

The production inventory returned `PYSEC-2026-4403/4404/4405/4406` for
`orjson==3.13.0` without severity, CVSS or patched versions. No values were
fabricated and no dependency was changed to bypass the fail-safe gate. Review
actual CI/inventory results before publication; later feed results may differ.

Gitleaks 8.30.0 was fetched from its official release with checksum verification.
Both redacted scans reported zero detections: locally reachable Git history after
fetching advertised branches, and the tracked/new candidate snapshot (2,231 files).
Zero detections is a bounded result, not a guarantee against all
private data or unknown secret patterns. Generated binaries/databases/logs stay
outside the committed tree.

**Publication readiness is conditional:** source preparation and Linux regressions
are complete; test the actual Windows 10/11 x64 binary, native external tools,
DPAPI, interactive upgrade/profile copy and the approved build/hash before release.
No live Gemini calls were made by these tests; controlled provider tests cover
remediation/citations/fallback. The existing CI workflows are reused by the single
final PR, without new jobs or repeated manual dispatches. No tag/release/merge is
performed by the agent.
