# Verification records

Results below apply to the named revision, environment and date. Executed tests,
controlled providers, mocked Windows APIs and maintainer-reported native acceptance
are distinct. Documentation cleanup does not rerun or expand application validation.

## Published v1.1.0 release

**v1.1.0 was manually published on 17 December 2026. GitHub Actions was disabled
during this release's validation; no hosted CI pass is claimed.** The workflows
remain available as configuration, not evidence of execution.

- [Published release](https://github.com/saaraxj/ai-devsecops-monitor/releases/tag/v1.1.0)
  and [Windows executable](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.exe).
- Published [build manifest](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.build.json):
  version 1.1.0, Windows 11 x64 build, Python 3.12.10, clean source
  [`8f1d7bb83a0615326b583597d8ac4f4981452615`](https://github.com/saaraxj/ai-devsecops-monitor/commit/8f1d7bb83a0615326b583597d8ac4f4981452615).
- Published executable SHA-256:
  `429cb58acf6c5b338537f36b5e643fd1c2b0c464807d93e72e1e4c31a0a6e119`.
  It agrees across the manifest, [checksum file](https://github.com/saaraxj/ai-devsecops-monitor/releases/download/v1.1.0/AppMonitor.sha256)
  and GitHub asset digest. The manifest lists SDK 0.4.16, LangSmith 0.16.11 and
  meteorjson 3.13.0, with no upstream orjson distribution.
- Public access was independently checked without authentication: HEAD returned
  200; a ranged GET returned 206 and the executable's `MZ` signature. That check
  compared published metadata, not a freshly calculated hash of the entire exe.
  The lockfile hash matches the Windows CRLF checkout; the Linux LF byte stream
  naturally hashes differently.
- The maintainer reported successful native Windows build and packaged-application
  testing after the fixes. No new itemized test count, scanner/OS matrix or exhaustive
  DPAPI/upgrade certification is inferred. Native Windows execution was not repeated
  by the Linux documentation/release-review workspace.

For new downloads/builds, calculate the actual file hash using the
[Windows verification instructions](WINDOWS_PACKAGING.md#checksum-verification).
Keep the manifest and source revision with the tested artifact. The executable is
portable and unsigned; publication is not an antivirus, signing or security certification.

## v1.1.0 independent validation

The final dependency remediation was independently tested on Linux on **16 December
2026**, using a clean Python 3.12 packaging environment and committed constraints.
The resulting source was committed as `8f1d7bb`. Browser tests used Chromium and
isolated databases. No live Gemini requests were made.

| Check | Recorded result |
| --- | --- |
| Full backend suite after remediation | **390 passed, 1 Windows-only DPAPI skip**, 2 existing WebSocket deprecation warnings; 167.28 s |
| Browser core / security / agent / integration | **19 / 2 / 2 / 2 passed** with the remediated backend |
| Earlier unchanged frontend unit suite | **100 passed / 17 files**; lint and TypeScript/Vite build passed. Not rerun for the dependency-only fix. |
| Real production pip-audit/npm/Bandit/Semgrep | All completed; 127 source files, no partial coverage; **High gate passed**, 64 Low source findings, zero dependency/unknown findings |
| Real pip-audit of packaging constraint baseline | **99 pins, zero vulnerabilities, exit 0**; includes platform-specific pins, not an inspection of a Windows exe |
| Actual new Linux PyInstaller executable | Built with 6.22.3; extended supplied-binary smoke passed |
| Frozen contents | New client metadata, native meteorjson extension and licenses included; upstream orjson distribution absent |
| Client serializers | SDK sync/async and LangSmith use native meteorjson; nested Unicode telemetry roundtrip passed; released memoryview rejected with JSONDecodeError |
| Windows wheel availability | CPython 3.12 x64 wheel downloaded, `.pyd` present, SHA-256 matched PyPI; not executed on Windows |
| Ruff lint/format, application Bandit, pip check | Passed |
| Gitleaks 8.30.0 | Final candidate snapshot and 60 reachable commits: zero detections with redacted output; bounded to fetched local history and known patterns |

The actual Linux binary smoke exercised version/production assets, real process
and system measurements, WebSocket replay, real baseline fitting/inference,
both-mode PDF/CSV, port fallback, duplicate ownership, graceful shutdown, and
settings/preferences/session/report/audit persistence across restart. Deliberately
missing external scanners still produced an **incomplete** gate, with real bundled
Bandit findings and no Gemini. Upgrade fixtures retained pre-audit tables, stored
PDF bytes and opaque credential/settings bytes across two startups. These are not
native DPAPI tests. Linux test artifacts used an uncommitted validation tree and
were not published as Windows release assets.

Earlier release checks recorded 383 backend passes/1 skip before expanded newline
coverage, and 390 passes/1 skip after fix `941b48f` (105.30 s). Nine targeted newline/
Semgrep checks passed, retaining exact LF/no-BOM output and unchanged original UTF-16
inventories; scanner responses were mocked. Windows resource serialization was
checked on Linux, not with native PE execution. The earlier frozen frontend loaded
all nine pages without page errors. These stages are retained as context rather
than added together or relabelled as hosted CI.

Existing Vite chunk-size and WebSocket deprecation advisories did not fail the
recorded checks. They were not hidden by changing thresholds or dependencies.

## Security audit validation

All real runs below used pip-audit 2.10.1, Semgrep 1.189.0 and the existing npm/
Bandit installations. Production scopes exclude test fixtures, generated output,
virtual environments and node_modules; explicitly selected fixtures remain scannable.

| Evidence | Recorded outcome |
| --- | --- |
| Real clean fixture, all four scanners | 0 findings, gate passed / exit 0 |
| Real vulnerable fixture, all four scanners | 12 findings: 3 High, 5 Medium, 1 Low, 3 unknown; gate failed / exit 1, including 3 blocking findings |
| Production before dependency remediation | All scanners completed; 64 Low source findings plus four unknown-severity orjson advisories; gate incomplete / exit 2 |
| Separate source-backed CISA classification of those findings | Same unmodified High policy failed on two High and one Critical finding; original scanner JSON was not overwritten |
| Production after both client dependency paths were fixed | All scanners completed; 64 Low findings, no dependency/unknown findings; gate passed / exit 0 |
| PowerShell BOM UTF-16 inventory, actual pip-audit | Clean six 1.17.0 inventory completed without source writes |
| Deliberately unreachable authenticated proxy | Scanner failed with sanitized proxy/network advice; fake credentials withheld, never counted as clean |
| Actual Semgrep invalid flag | Exit 2 with sanitized incompatible-CLI diagnostic |
| Actual explicitly selected nested test fixture | `python-eval` detected at line 1; reported target coverage confirmed |

The four advisories were verified against PyPA/PyPI, GitHub aliases and CVE Program
records. Published CISA CVSS v3.1 scores are 8.2 High, 8.4 High, 6.8 Medium and
9.8 Critical. The feeds supplied no score/fix; unknown was never treated as safe.
The supported dependency-chain migration and authoritative sources are retained in
[dependency security and maintenance](TECHNICAL_REFERENCE.md#dependency-security-and-maintenance).
meteorjson's stated maintenance window ends **31 May 2027**; review a maintained
compatible path before then. Historical scans do not predict later advisory data.

Controlled tests cover clean/failed/missing scanners, malformed output, CVSS absence,
severity thresholds, unauthorized aliases/directories, injection restrictions,
provider failure and persistence. DLL/bootloader/Windows launch tests on Linux are
explicit mocks. Seventy focused security/scanner tests passed before the final
dependency retest; the complete 390-pass suite includes that coverage afterward.

Earlier source records are scoped separately:

| Revision/stage | Recorded tests and audit scope |
| --- | --- |
| Initial security workspace `353a0c0` | 359 backend passes/1 skip; 99 frontend passes; 57 focused audit/desktop passes/1 skip; 25 browser passes. Frontend lock/source audit clean; backend-app/resolved inventory incomplete with four unknown orjson advisories plus 3 Low source findings. |
| Scanner transport/scope fixes `99d95b2` | 379 backend passes/1 skip; 91 focused scanner/agent passes; 100 frontend passes; 25 browser passes. Whole repository: 127 source files, 48 Low source findings plus four unknown advisories; gate incomplete. Ruff/build/Bandit/pip checks passed. |

The later 64-Low repository scan covers a different source revision and is not an
identical-scope comparison with those earlier counts. DevSecOps was visually checked
in dark/light at 1440/768/390/320 px without overflow. Axe reported no WCAG A/AA
violations in eight combinations; gradient contrast still needed manual review.
This is not full assistive-technology certification. [Screenshot provenance](images/README.md)
identifies actual monitoring versus controlled scanner fixtures and unavailable AI.

For repeatable scanner setup, privacy, failure handling and manual remediation/
re-scan, use the [security auditing guide](SECURITY_AUDITING.md).

## Historical v1.0.0 release

These results apply only to the earlier release, not v1.1.0's scanner integration.
Recorded on 11 December 2026: Linux x86-64/Python 3.12.14/Node 24.22.1/Chromium;
Windows CI used x64 Python 3.12/Node 22. Runtime revision
[`28755060cc52714a93df3a97722a3c9c5b28e31a`](https://github.com/saaraxj/ai-devsecops-monitor/commit/28755060cc52714a93df3a97722a3c9c5b28e31a).
Historical [Windows packaging run](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254959)
and [source-check run](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254921)
were recorded as successful. **Those historical runs do not imply hosted CI ran
for v1.1.0**, whose release validation was local/manual with Actions disabled.

| Check | v1.0.0 recorded result |
| --- | --- |
| Backend Windows / Linux | **317 passed** including native current-user DPAPI roundtrip/corruption rejection / **316 passed, 1 Windows-only skip** |
| Frontend | **95 passed / 16 files**; TypeScript/Vite, ESLint, Ruff, Bandit and pip compatibility passed; npm audit reported zero vulnerabilities |
| Browser core / agent / integration | **19 / 2 / 2 passed** |
| Hosted source jobs | Ubuntu/Windows backend, frontend, browser, report rendering, bounded performance/scenarios and security jobs passed at that recorded revision |
| Actual Windows/Linux executables | Builds and shared supplied-binary smoke passed; Linux frozen frontend loaded all eight then-existing pages, persisted preferences and exited without page errors |

The maintainer separately confirmed **10/10 manual acceptance checks passed**:
independent launch, fresh-user experience, monitoring without Gemini, anomaly
detection, live Gemini/autonomous agent, port conflict handling, duplicate instance/
shutdown, persistence, clean-machine use and repository security. These include
live-provider/manual observations, not an independently repeated Windows or
exhaustive OS/antivirus/PDF-viewer matrix. The repository security confirmation
does not expand the bounded secret audit below.

## Historical source verification

Earlier source `68ad231`, reviewed 10–11 December 2026, recorded **302 backend
passes** (125.60 s), **90 frontend passes / 15 files** (37.78 s), and browser
**19 / 2 / 2 passes** (2.6 min / 24.9 s / 49.6 s). TypeScript/Vite build (7.40 s),
ESLint, Ruff lint/format, Bandit, pip check and npm audit passed. The build reported
JS 836.63 kB / 248.93 kB gzip, CSS 76.09 kB / 15.85 kB gzip and font 22.29 kB;
these are revision-specific observations, not a performance guarantee.

That review matched all 36 then-existing OpenAPI operations to the API reference;
nine startup/schema/status routes returned 200, an unapproved Origin returned 403,
and Home returned `Cache-Control: no-store`. Documented JSON examples passed their
Pydantic request models. Actual isolated captures, analysis, baseline fitting,
report generation and PDF retrieval supplied the retained screenshots. No new
provider requests or host changes were made. Browser reasoning was test-only while
collectors, tools, approvals and saved reports were real.

The earlier documentation review rendered its three Mermaid blocks and README
images in Chromium, checked 127 link/anchor targets and 21 README image references,
and inspected the 12 original PNGs for EXIF/GPS/comments (none found). These are
historical results, not a claim that this cleanup repeated browser rendering.

## Publication audit

The earlier repository cleanup used Gitleaks 8.30.0 with a checksum-verified tool,
default rules and redacted output: zero detections in tracked/staged snapshots and
63 reachable historical commits after fetching advertised branches/tags. Supplemental
inspection covered 2,455 historical blobs and commit messages for private paths,
credential URLs and key headers. Matches were code/imports or generic examples.
The later release review separately scanned 60 locally reachable commits and the
candidate snapshot with zero detections; counts describe different fetched scopes.

One non-noreply contributor email and old demo screenshots/session references
remain in history; their values are withheld here. No history was rewritten and
no secret was tested. Deleted/unadvertised refs and unknown secret patterns are
outside these scans. Zero detections does not certify absence of all private data.

No top-level project license is present. Distribution terms must be chosen
separately; retain third-party tool/media/font notices and check redistribution
rights. The production Space Grotesk font license is bundled. Screenshot provenance
separately records the absence of configured private identities/aliases during capture.

## Acceptance limits and repeatable checks

The [existing workflows](../.github/workflows/ci.yml) define Ubuntu/Windows tests,
browser/report checks, bounded platform/scenarios and actual scanner adapters.
Configuration is not execution evidence. **Actions was disabled during v1.1.0
release validation**, which was performed manually; no current hosted result is implied.

Use the [Windows build/upgrade checklist](WINDOWS_PACKAGING.md),
[demonstration procedures](DEMO_GUIDE.md), [provider probes](GEMINI_DIAGNOSTICS.md)
and [validation utilities](TECHNICAL_REFERENCE.md#validation-and-diagnostic-utilities)
to record fresh outcomes on the intended computer/account. A bounded three-minute
platform run is not an hours-long soak, accuracy benchmark or SLA. macOS paths are
documented, not locally certified. No comprehensive PDF-UA/accessibility, native
printer/viewer, antivirus or exhaustive hardware matrix is claimed. Controlled
providers do not establish live Gemini quality or the correctness of causal diagnoses.
