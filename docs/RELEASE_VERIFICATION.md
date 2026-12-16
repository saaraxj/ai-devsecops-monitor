# AppMonitor AI v1.0.0 — release verification

This record distinguishes executed automated checks from user-confirmed Windows
acceptance for the historical **v1.0.0** runtime. Publication-preparation notes
below describe that release stage, not the later DevSecOps scanner integration.
The [existing Windows download](../README.md#download-appmonitor) remains v1.0.0;
[proposed v1.1.0 notes](releases/v1.1.0.md) and
[security audit validation](VERIFICATION.md#security-audit-validation) record the
separate source scope and remaining acceptance. This document publishes no release.

## Tested runtime and build provenance

- Tested executable runtime revision:
  [`28755060cc52714a93df3a97722a3c9c5b28e31a`](https://github.com/saaraxj/ai-devsecops-monitor/commit/28755060cc52714a93df3a97722a3c9c5b28e31a).
- Successful Windows x64 executable build and smoke test:
  [Windows packaging run](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254959).
- Successful source checks:
  [automated regression/security run](https://github.com/saaraxj/ai-devsecops-monitor/actions/runs/48644254921).
- The release documentation branch starts from freshly fetched `main` at
  `bb081f8`, which includes the merged standalone packaging PR. Comparing its tree
  with the tested runtime revision changes only `README.md` and
  `docs/WINDOWS_PACKAGING.md`. No runtime, dependency or packaging configuration
  changed between that executable build and this documentation baseline.

For that v1.0.0 release, the tested executable could be reused without another
rebuild. The later DevSecOps workspace needs a matching current-source build;
this historical manifest does not establish v1.1.0 binary acceptance.
The accompanying `AppMonitor.build.json` records its source revision, dependency
versions and executable SHA-256. Compare the actual file's SHA-256 with that
manifest before publication or use. A locally downloaded copy's hash was not
independently checked during this documentation review. CI artifacts are temporary
build outputs; the stable download uses the release asset URL.

## Verified automated results

The following results were recorded on 11 December 2026 (Asia/Kolkata), before
this release documentation update. Local checks used Linux x86-64, Python
3.12.14, Node 24.22.1 and Chromium; Windows CI used x64 Python 3.12 and Node 22.
No GitHub Actions run, executable rebuild or runtime test rerun is required for
this documentation-only update.

| Check | Recorded result |
| --- | --- |
| Backend pytest, Windows | **317 passed**, including real current-user DPAPI round-trip and corruption rejection |
| Backend pytest, local Linux | **316 passed**, one Windows-only DPAPI test skipped |
| Frontend Vitest | **95 passed** across 16 files |
| Core Chromium workflows | **19 passed** |
| Agent Chromium workflows | **2 passed** |
| Integrated Chromium workflows | **2 passed** |
| Production TypeScript/Vite build | Passed |
| Ruff lint/format, ESLint, Bandit and pip compatibility | Passed |
| npm dependency audit | Zero vulnerabilities reported at the recorded check |
| Source CI | Backend on Ubuntu/Windows, frontend, browser, report rendering, bounded performance/scenarios and security jobs passed |
| Actual Windows x64 executable | PyInstaller build and supplied-binary smoke harness passed |
| Actual Linux frozen executable | Build and shared-runtime smoke harness passed |
| Browser against the Linux frozen production frontend | All eight pages, persistent preferences and dashboard exit passed; zero page errors |

The binary smoke harness exercised an occupied preferred port, loopback/fallback,
duplicate ownership, frontend assets/SPA routes, no-key process/system monitoring,
WebSocket replay, real baseline fitting and later inference, PDF/CSV generation,
preferences/history and report hashes across restart, bundled Bandit execution and
graceful CLI exit. It used isolated temporary data, not an operator database.

Automated agent/browser tests use test-only reasoning with real collectors, tools,
approval and persisted artifacts. They do not establish live Gemini access or the
correctness of every diagnosis. The executable CI check runs headlessly; native
acceptance is recorded separately below. Existing Uvicorn/WebSocket deprecation
warnings and the Vite large-chunk advisory did not fail these checks.

## User-confirmed final acceptance

The maintainer explicitly reported **Passed** for all ten checks below for
the tested standalone Windows executable. These are user-confirmed manual results,
including clean-machine testing and Gemini/agent operation. They were not
independently repeated during this documentation update.

| # | Final acceptance test | User-reported result |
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

**Result: 10/10 user-confirmed acceptance tests passed.** Windows 10/11 x64 is the
release target. The confirmation does not specify an exhaustive OS-build/hardware
matrix and is not universal compatibility, antivirus approval, penetration-test
certification or a guarantee against every secret or vulnerability. The existing
[publication audit and licensing concerns](VERIFICATION.md#publication-audit) remain
relevant; the security acceptance result does not rewrite that bounded audit.

## Release scope and documentation checks

v1.0.0 is a portable, **unsigned** executable. Windows SmartScreen or an
unknown-publisher warning can appear. End users do not need Python, Node.js or
Git. No installer, code-signing certificate, automatic update mechanism or
authenticated public server is supplied. Monitoring and deterministic analysis
remain local; optional Gemini investigations require internet access and the
user's own model access/quota.

The release documentation review covers local Markdown/HTML links and anchors,
supporting image paths, Mermaid rendering, external documentation links, sensitive
content and a documentation-only diff. The planned release asset URL is an explicit
publication-time exception: an unavailable download before publication is expected.
Localhost URLs describe services on a running installation, not hosted web pages.

The documentation commit uses GitHub's `[skip ci]` instruction so push/PR events
do not start Actions jobs. Workflow files and repository Actions settings are not
changed. No runtime tests or executable build are run by this documentation work,
and no release is created or merged into `main`.
