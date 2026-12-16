# v1.1.0 release preparation and manual publication

**Prepared candidate, not published.** This branch starts from merged documentation
main `9e557ea`. Release identity is `1.1.0`; report presentation, ML pipeline and
evidence-rubric versions are separate compatibility identifiers and are retained.
M9 local acceptance and, after newline fix `941b48f`, the native Windows build and
packaged application tests were reported successful by the maintainer. Independent
Linux checks and the final security blocker are recorded separately below.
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
The table preserves initial, pre-remediation evidence; the final review below
records the current dependency fix and its separate validation.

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

These initial preparation checks did not establish native Windows acceptance.
The later maintainer report and current publication decision are recorded below.
No live Gemini calls were made by these tests; controlled provider tests cover
remediation/citations/fallback. The existing CI workflows are reused by the single
final PR, without new jobs or repeated manual dispatches. No tag/release/merge is
performed by the agent.

## Final security and readiness review — 16 December 2026

The review started at `941b48f` on `release/v1.1.0` and confirmed the orjson
findings. A minimal upstream-supported dependency remediation is included below;
publication still requires validation and a newly tested Windows artifact.

### Production audits before remediation

Real pip-audit 2.10.1, npm audit, Bandit and Semgrep 1.189.0 completed against the
production repository with fresh private advisory caches and an explicit resolved
Python inventory. Tests/fixtures, generated artifacts, virtual environments and
node_modules remained excluded; 127 source files were covered without truncation.
The pre-remediation inventory is the existing Linux backend validation environment, including its
development/build dependencies, not a newly resolved Windows installation.

- Python: the same four orjson 3.13.0 advisories, no returned fix versions.
- JavaScript lockfile: no dependency findings returned.
- Source: 64 Low findings; no High/Critical findings returned by the source tools.
- Shared default High gate: **incomplete, exit 2**, four unknown severities, no
  incomplete scanners. Successful scanner execution does not mean a passed gate.
- Separate real pip-audit of all **99 pins** in `packaging/windows-constraints.txt`:
  four vulnerabilities in orjson only, **exit 1**. This audits the constraint
  baseline (including platform-specific pins), not the contents of a Windows exe.

The commands reused `scripts.security_gate` with explicit project authorization,
the resolved inventory and isolated scanners. No project dependencies were installed
or modified by scanning. Normalization/security-gate regression tests were also run:
**70 passed** (`tests/test_security_audit.py tests/test_scanner_integration.py`).
These tests include real subprocess/Bandit checks and mocked external scanner and
Windows API cases; they do not establish new native Windows/scanner acceptance.

### Authoritative advisory verification

All four IDs are present, not withdrawn, in the linked **PyPA advisory records** and
[PyPI's 3.13.0 vulnerability metadata](https://pypi.org/pypi/orjson/3.13.0/json).
Their CVE records contain **CISA-ADP CVSS v3.1** metrics, published 14–15 December.
These are published scores, not AppMonitor estimates:

| PyPA advisory | Verified CVE / CISA score source | Impact | CVSS v3.1 |
| --- | --- | --- | --- |
| [PYSEC-2026-4403](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4403.yaml) | [CVE-2026-111182](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111182.json) | Hash-collision key substitution in `loads`; possible authorization-field corruption | **8.2 High** |
| [PYSEC-2026-4404](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4404.yaml) | [CVE-2026-111186](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111186.json) | Heap overflow in compact `dumps` with strings followed by numbers | **8.4 High** |
| [PYSEC-2026-4405](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4405.yaml) | [CVE-2026-111189](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/111xxx/CVE-2026-111189.json) | Use-after-free decoding a released memoryview | **6.8 Medium** |
| [PYSEC-2026-4406](https://github.com/pypa/advisory-database/blob/main/vulns/orjson/PYSEC-2026-4406.yaml) | [CVE-2026-120506](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/120xxx/CVE-2026-120506.json) | Heap overflow closing nested arrays in compact `dumps` | **9.8 Critical** |

The CVE aliases also match GitHub's global records
[8w9h-qcf8-jg86](https://github.com/advisories/GHSA-8w9h-qcf8-jg86),
[gxwc-9pfr-x84p](https://github.com/advisories/GHSA-gxwc-9pfr-x84p),
[xx49-6mph-j9xm](https://github.com/advisories/GHSA-xx49-6mph-j9xm) and
[x24x-6cph-g679](https://github.com/advisories/GHSA-x24x-6cph-g679).
PyPA/PyPI and GitHub's main CVSS fields omit these scores; GitHub's nested
zero-valued scores have null vectors and are not evidence of a zero-risk rating.
Direct OSV API access returned proxy HTTP 403, so verification used the primary
PyPA files, PyPI, GitHub and CVE Program records instead.

The pre-remediation scanner JSON remains unchanged and incomplete. A **separate manual,
source-backed evaluation** copied these four published CISA classifications into
the findings and invoked the same unmodified `security_gate` policy: **failed**,
three blocking findings at High (two High, one Critical). No application enrichment,
score invention, ignore list, threshold change or gate bypass was introduced.

### Dependency chain and verified remediation

orjson was **transitive**, not a direct application requirement. The original
packaging constraints pinned it to 3.13.0. Installed metadata and those versions' PyPI
metadata verify both pre-remediation paths:

```text
langgraph 1.3.1 -> langgraph-sdk 0.4.15 -> orjson >=3.11.5
langchain-core 1.9.3 -> langsmith 0.16.10 -> orjson >=3.9.14 (CPython)
```

The original Linux test environment had SDK 0.4.14 with the same orjson lower bound;
the original packaging pin was 0.4.15. Neither chain requires LangSmith tracing to be enabled
for orjson to remain installed. No direct `orjson` import exists in AppMonitor's
application code; this is not evidence that transitive vulnerable calls are unreachable.

[PyPI](https://pypi.org/pypi/orjson/json) and the
[upstream latest release](https://github.com/ijl/orjson/releases/latest) both list
**3.13.0** at review time. All four PyPI `fixed_in` lists are empty; the PyPA
records do not identify a fixed published release covering all four. In particular,
4403 affects 2.0.10 through 3.13.0 and 4405 affects 3.5.0 through 3.13.0, including
every currently available version satisfying the SDK's lower bound. An older
version avoiding 4404 alone does not resolve the others. A historical Git fix range
in 4406 is followed by reintroduction and does not identify a safe current wheel.

There is no verified patched **upstream orjson** release. However, the dependency
maintainers have released a compatible remediation using Trail of Bits' patched
fork, **meteorjson 3.13.0**:

- [LangGraph SDK 0.4.16](https://github.com/langchain-ai/langgraph/releases/tag/sdk%3D%3D0.4.16)
  adopts it. The [merged dependency review](https://github.com/langchain-ai/langgraph/pull/10101)
  explicitly identifies the fork as fixing the disclosed vulnerabilities, retaining
  the API/license and requiring no database migration.
- [LangSmith 0.16.11](https://github.com/langchain-ai/langsmith-python/releases/tag/v0.16.11)
  independently replaces its orjson dependency. Updating only one client would
  leave the other dependency path vulnerable.
- The [fork's changelog](https://github.com/trailofbits/meteorjson/blob/v3.13.0/CHANGELOG.md)
  and [security policy](https://github.com/trailofbits/meteorjson/blob/v3.13.0/SECURITY.md)
  describe serialization/allocation/key handling fixes and supported input lifetime
  conditions. [PyPI metadata](https://pypi.org/pypi/meteorjson/3.13.0/json) supplies
  a CPython 3.12 Windows x64 wheel and returns no advisories for this distribution.
  Absence from a feed alone is not the basis for trusting the replacement.

`requirements.txt` now enforces SDK `>=0.4.16,<0.5` and LangSmith `>=0.16.11,<1`
as security floors for source/CI installs. Packaging pins the smallest adopting
versions, 0.4.16/0.16.11, and meteorjson 3.13.0; the old orjson pin is removed.
Other dependency pins, application code, versions, stored data and CI are unchanged.
No compatibility shim, advisory ignore or manual deletion of dependency metadata
is used. The normal clean Windows builder installs the new graph automatically.

The clean Linux packaging environment installs all requirements, passes `pip check`,
imports both clients/native serializer and roundtrips JSON. Its installed graph has
neither an orjson distribution nor any requirement on orjson. An existing source
virtual environment may retain unused orjson after `pip install --upgrade`; use a
fresh virtual environment and re-scan instead of treating an orphan as remediated.
Recreating a development/build environment must not delete the application's user
profile, databases or reports.

**Maintenance limit:** Trail of Bits describes meteorjson as a temporary fork with
security maintenance through **31 May 2027**. Review a maintained compatible path
before that deadline. This is a dependency-chain remediation, not a claim that
upstream orjson 3.13.0 is fixed or that every future input/library is safe.

### Windows report, CI and publication decision

- **Maintainer-reported:** native Windows build and packaged application testing
  succeeded after `941b48f`. The report supplies no new test counts, artifact hash,
  manifest or itemized scanner/DPAPI/upgrade results. Do not infer those details.
- **Independently executed before dependency remediation:** Linux full backend regression after the newline fix
  was 390 passed, 1 skipped, 2 existing deprecation warnings. This review adds the
  real production/constraint audits, authoritative-source checks and 70 focused
  regressions above. Post-remediation validation is recorded separately below.
- **Observed CI:** PR #23 is open, draft and unmerged. GitHub connector and REST
  queries for `941b48f` returned no push/PR workflow runs, check runs or commit
  statuses; the branch run list and PR merge-revision checks were also empty.
  Combined status was `pending` with zero contexts, **not passed**. Both existing
  workflows are active, but configuration is not execution evidence. No jobs were
  dispatched/rerun and no CI configuration was changed by this review.

### Post-remediation validation and remaining gates

Fresh Linux validation used a clean environment installed through the existing
`requirements-packaging.txt` workflow and updated constraints. No application
behavior, tests, scanner policy, release version or CI workflow was changed.

| Check | Independently executed result |
| --- | --- |
| Full backend suite | **390 passed, 1 Windows-only skip**, 2 existing WebSocket deprecation warnings |
| Real four-scanner production audit | All completed, **gate passed at High**, 64 Low source findings, zero dependency/unknown findings, no partial coverage |
| Real pip-audit of updated packaging constraints | 99 pins, **zero vulnerabilities, exit 0** |
| Real clean/vulnerable fixtures | All four tools completed; clean 0 findings / pass; vulnerable 12 findings / fail, including 3 blocking findings |
| Browser core / DevSecOps / agent / integration | **19 / 2 / 2 / 2 passed**, using the remediated backend; controlled providers/scanner fixtures where configured |
| Client serializer compatibility | Both SDK sync/async and LangSmith use native meteorjson; nested Unicode telemetry roundtrip passed; released memoryview rejected with JSONDecodeError |
| Ruff lint/format, application Bandit, pip check | Passed |
| Windows wheel availability | CPython 3.12 x64 meteorjson wheel downloaded, contains its `.pyd`, SHA-256 matches PyPI metadata; **not executed on Windows** |
| Linux PyInstaller contents | Build completed; new client metadata/native meteorjson extension and licenses included; upstream orjson distribution absent |
| Actual Linux frozen executable smoke | Passed: monitoring/ML, both-mode PDF/CSV, settings/preferences/report/audit persistence, bundled Bandit, no-Gemini operation and deliberately missing-scanner incomplete gate |

The post-remediation raw audit passes without manually supplying scores or changing
policy: the vulnerable distribution is absent from the actual clean dependency
graph, and both upstream clients use the reviewed replacement. Historical raw
audits and source-backed CVSS review above are retained rather than overwritten.
The actual frozen Linux smoke also retains the incomplete gate when tools are
deliberately missing, demonstrating that optional-scanner absence was not waived.
No live Gemini call or native Windows execution was performed. The temporary Linux
binary records a dirty validation working tree and is not a publishable asset.

Keep PR #23 draft/unmerged; do not tag or publish.
The earlier successful Windows report applies to the pre-remediation graph.
Rebuild/retest the changed native dependency graph on Windows and record the final
source revision, dependency manifest and SHA-256 before publication. An observable
green existing CI run for the final code revision is also still required.
