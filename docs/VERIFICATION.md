# Historical source verification record

For v1.0.0 results, including **317 Windows backend tests**, **95 frontend tests**,
actual executable smoke testing and **10/10 user-confirmed final acceptance tests**,
see [release verification](RELEASE_VERIFICATION.md). The older counts and execution
limits below apply to the source revision named here, before standalone packaging.

This record separates executed checks from configured CI and remaining platform or
provider acceptance. Application source is `68ad231`, the main revision used for
the documentation branch. Documentation checks span 10–11 December 2026
(Asia/Kolkata); screenshots were captured on 10 December. The branch changes no application source, tests, dependency
manifests/locks or workflows.

## Executed regression checks

Environment: Linux x86-64, Python 3.12.14, Node 24.22.1, npm 11.9.0 and installed
Chromium. Requirements were installed from the unchanged backend manifests and
frontend lockfile. Python requirements use bounded version ranges; the frontend
uses `npm ci` and its committed lockfile.

| Working directory | Command | Observed result |
| --- | --- | --- |
| backend | `.venv/bin/python -m pytest -q` | 302 passed, 125.60 s |
| frontend | `npm test` | 90 passed across 15 files, 37.78 s |
| frontend | `npm run build` | TypeScript/Vite passed, 7.40 s |
| frontend | `npm run lint` | Passed, zero warnings |
| backend | `.venv/bin/python -m ruff check app tests sample_apps scripts` | Passed |
| backend | `.venv/bin/python -m ruff format --check app tests sample_apps scripts` | Passed; 79 files already formatted |
| backend | `.venv/bin/python -m bandit -r app -q` | Passed; no findings |
| backend | `.venv/bin/python -m pip check` | No broken requirements |
| frontend | `npm audit --audit-level=high` | Zero vulnerabilities reported |

Vite reports the existing chunk-size advisory: JavaScript 836.63 kB / 248.93 kB
gzip, CSS 76.09 kB / 15.85 kB gzip, bundled font 22.29 kB. The build passed; no
dependencies or chunk thresholds were changed to suppress the advisory.

## Browser workflows

Browser suites use the repository's headless Playwright tests and installed
Chromium. They run sequentially with isolated test databases and no live Gemini
requests. Core tests use the normal backend. Agent/integration tests inject only
test reasoning while using actual collectors, tools, approval, storage and reports.

| Suite | Observed result |
| --- | --- |
| `npm run test:e2e` | 19 passed, 2.6 min |
| `npm run test:agent-e2e` | 2 passed, 24.9 s |
| `npm run test:integration-e2e` | 2 passed, 49.6 s |

The core suite covers real process/system capture, passive Home, ML baseline and
held-out evaluation, offline recovery, PDF/CSV, responsive navigation, themes,
keyboard sample inspection and continued recording while Pause view is enabled.
Agent/integrated suites cover both modes, actual authorized diagnostics, explicit
decisions, read-only follow-up, persisted history and immutable report versions.

The workspace reserves port 8000 for a system service. Uncommitted temporary
configuration copies used backend port 18000, matching frontend HTTP/WebSocket
proxies and test-server URLs, plus temporary SQLite locations. Tests/assertions and
application code were unchanged. These environment-only overrides are not new
installation requirements and are removed before commit.

An initial attempt correctly refused to reuse a still-running documentation
capture server. That owned server was stopped before the isolated suite run;
`reuseExistingServer` was not enabled to bypass isolation.

## Setup and documentation validation

The source-install commands match `requirements-dev.txt`, the venv layout,
`frontend/package.json`, `vite.config.ts`, `.env.example` and the actual `app.main:app`
entry point. Normal startup, REST health/OpenAPI, process/system capture, analysis,
baseline fitting, saved reporting and PDF retrieval were exercised for the
[application screenshots](images/README.md). That run used an isolated database,
an owned bounded workload and a permitted alternate loopback port. It made no
provider requests or host configuration changes.

The Windows PowerShell commands were checked against repository paths and the
equivalent Python/npm entry points; they were not executed on native Windows in
this Linux workspace. The macOS command path is documented, not locally certified.
The clone URL is the configured repository origin. `.env` copy commands preserve
existing configuration. The source frontend build described here requires a
separately running backend; the standalone Windows executable bundles and starts
its own backend.

Documentation validation checks relative Markdown/HTML links, heading anchors,
all supporting image paths and design metadata references. All three Mermaid
blocks are parsed **and rendered** with Mermaid 11 in Chromium. The README is also
rendered as Markdown and its local images loaded in a browser. External runtime
localhost links are instructions for a running installation, not hosted public URLs.

All **36 HTTP method/path operations** in the generated OpenAPI schema are covered
by the API reference, after normalizing path-parameter names and expanding both
session namespaces. Nine startup/health/schema/status/info routes returned 200;
an unapproved Origin returned 403 and Home returned `Cache-Control: no-store`.
Documented training, investigation and report JSON examples passed their actual
Pydantic request models. Versions-only diagnostics and workload/report utility
help commands completed without provider requests.

Badge assets are bundled locally, avoiding external image availability/tracking.
Vendor documentation hosts unavailable to the workspace were replaced with
accessible upstream GitHub SDK/integration source references. External citations
are checked by HTTP request; localhost documentation/status routes are verified
against the running application/schema rather than treated as public websites.
The final four external citations returned HTTP 200. The local check covered
127 link/anchor targets and loaded all 21 README image references, including the
eight local technology badges and the application symbol. All 12 PNG assets were
also checked for EXIF/GPS/comment metadata; none was present.

The following implementation sources were inspected to validate technical claims:

| Claim area | Source of truth |
| --- | --- |
| API/lifecycle and Origin handling | [main.py](../backend/app/main.py), [API routers](../backend/app/api/) |
| Process identity, CPU and lifecycle | [processes.py](../backend/app/monitoring/processes.py), [service.py](../backend/app/monitoring/service.py) |
| System counter rates/coverage | [system.py](../backend/app/monitoring/system.py), [system_service.py](../backend/app/monitoring/system_service.py) |
| Statistics, rules and baseline pipeline | [statistics.py](../backend/app/analytics/statistics.py), [rules.py](../backend/app/analytics/rules.py), [ml.py](../backend/app/analytics/ml.py) |
| Home caching, score and preferences | [home.py](../backend/app/monitoring/home.py), [health.ts](../frontend/src/home/health.ts), [preferences.ts](../frontend/src/ui/preferences.ts) |
| Agent graph and provider protocol | [workflow.py](../backend/app/agents/workflow.py), [provider.py](../backend/app/agents/provider.py) |
| Permissions, scoring and claims | [tools.py](../backend/app/agents/tools.py), [intelligence.py](../backend/app/agents/intelligence.py), [measurement_validation.py](../backend/app/agents/measurement_validation.py), [service.py](../backend/app/agents/service.py) |
| Source access, scanners and redaction | [files.py](../backend/app/agents/files.py), [scanners.py](../backend/app/agents/scanners.py), [redaction.py](../backend/app/agents/redaction.py) |
| Reports never start AI and preserve artifacts | [service.py](../backend/app/reporting/service.py), [data.py](../backend/app/reporting/data.py), [render.py](../backend/app/reporting/render.py), [compact.py](../backend/app/reporting/compact.py) |
| Persistence | [models.py](../backend/app/db/models.py), [database.py](../backend/app/db/database.py) |
| UI behavior and regression contracts | [pages](../frontend/src/pages/), [components](../frontend/src/components/), [backend tests](../backend/tests/), [browser tests](../frontend/e2e/) |

## Publication audit

The repository cleanup audit used Gitleaks 8.30.0, downloaded with release-checksum
verification, default rules and fully redacted output. It reported zero findings
in the complete tracked snapshot, staged cleanup changes and **63 reachable
historical commits**, including merge-parent diffs after fetching every advertised
origin branch and tags. Supplemental pattern inspection examined 2,455 historical
blobs and commit messages for private user paths/network addresses, credential URLs
and private-key headers; matches were code/imports or generic examples.

One distinct contributor email address outside GitHub/noreply domains occurs in
history. The value is withheld. Old screenshots contain historical demo readings
and generated session references; deleting them from the current tree did not
remove them from history. No secret value was displayed or tested, and no history
was rewritten. Deleted/unadvertised refs and unknown secret patterns are outside
this bounded audit's guarantees.

No top-level project license is present. Choose distribution terms separately and
review the redistribution rights of third-party optional development-tool media,
icons and fonts. Existing notices and the production font license remain intact.
Current screenshots were captured with no private identity, credentials or source
aliases configured and were visually reviewed before publication.

## Checks that require separate acceptance

The [CI workflow](../.github/workflows/ci.yml) defines Ubuntu/Windows backend jobs,
browser suites, report rendering, dependency audits, isolated Semgrep plus actual
adapter smoke checks, and bounded platform/scenario runs. Those definitions are not
proof of a current hosted result. The current local run did not repeat pip-audit,
optional Semgrep or the 180-second platform benchmark. Previous benchmark/security
records remain in Git history; fresh measurements can be generated with the
retained [validation utilities](TECHNICAL_REFERENCE.md#validation-and-diagnostic-utilities).

No new live Gemini calls, native Windows browser/PDF/printer tests, comprehensive
assistive-technology/PDF-UA audit or hours-long soak were performed. See the
[demonstration checklist](DEMO_GUIDE.md) and [provider probes](GEMINI_DIAGNOSTICS.md)
to record those outcomes on the intended machine/account. Test fixtures do not
establish live provider quality or correctness of causal diagnosis.
