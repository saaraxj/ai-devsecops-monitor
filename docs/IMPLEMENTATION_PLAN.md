# Implementation plan

The master specification is the permanent contract. This file records progress
and verification; it does not change requirements.

## Current status

M1–M6 and M7.1–M7.3 are merged into main. M7.4 continues on
`feature/intelligent-reports-m7-4`, based on freshly fetched `origin/main` at
`5436595` (M7.3 / PR #12). Reports reuse saved evidence and scores without new
Gemini requests. New PDF/dashboard presentations have six concise intelligent sections;
older snapshots and artifacts remain immutable. Details, validation and limits
are in MILESTONE_7_4.md. The master specification is unchanged.

| Milestone | Delivered | Verification |
|---|---|---|
| M1 — Application foundation | Process discovery/identity, Start/Stop, CPU/RSS/threads, SQLite, live charts/history | User-confirmed local Windows; preserved regressions |
| M2 — System & Network | Independent host CPU/RAM, network bytes/packets/rates, disk/storage, counter deltas/coverage | User-confirmed local Windows; preserved regressions |
| M3 — Analytics/anomalies | Scoped summaries/trends, configurable rules, persisted events, separate safe Isolation Forest baselines | User-confirmed local Windows; preserved regressions |
| M4 — Autonomous investigation | Genuine Gemini/LangGraph tools, evidence validation, authorized logs/scans, explicit bounded approval/verification | User-confirmed local Windows including latest Gemini fixes; no new live claim |
| M5 — Reports | Automatic asynchronous reports in both modes, PDF/CSV/preview/history/regeneration, immutable artifacts and readable ten-section layout | User-confirmed local Windows; preserved rendering/integrity regressions |
| M6 — Integration/final validation | Reliability fixes, full browser/backend workflow tests, security/benchmark/demo validation, final documentation | Merged; actual results and remaining manual acceptance in MILESTONE_6_VALIDATION.md |
| M7.1 — UI/UX transformation | Shared themes/navigation, seven redesigned pages, chart interactions, help, gauges and appearance preferences | Local lint/build, 46 frontend, 197 backend and 18 browser cases pass; MILESTONE_7_1.md |
| M7.2 — Personalized Home | Default Home, read-only live metrics, transparent headroom score, current/historical insights, quick actions and recent detail navigation | 73 frontend, 204 backend and 21 browser cases pass; MILESTONE_7_2.md; merged via PR #11 |
| M7.3 — Enhanced AI intelligence | Full-window evidence, original baseline deviations, ranked hypotheses/contradictions, workload context, evidence scores, claim checks and actionable verification | MILESTONE_7_3.md records regression results and remaining Windows/live-Gemini validation; merged via PR #12 |
| M7.4 — Intelligent reports | Six-section concise PDF/UI, saved score gauges and root-cause comparison, event bands, original baseline explanations, prioritized action plan and diagnostic/audit coverage | MILESTONE_7_4.md records tests, PDF inspections and remaining manual acceptance; feature PR for review |

Historical methods/results remain in VALIDATION.md, MILESTONE_2_VALIDATION.md,
MILESTONE_3.md / MILESTONE_3_VALIDATION.md, MILESTONE_4.md /
MILESTONE_4_VALIDATION.md, GEMINI_DIAGNOSTICS.md, MILESTONE_5.md and
MILESTONE_5_REPORT_DESIGN.md. Statements in those records about later milestones
being deferred describe their original scope, not current status.

## Milestone 7.4 — Intelligent Report Transformation

Based on merged M7.3 at `5436595`; all changes use
`feature/intelligent-reports-m7-4`. Report generation now reads saved investigations
only, including failed/incomplete/pending cases. The old `use_ai` request and
REPORTS_USE_AI setting remain accepted but cannot initiate Gemini work. Six
sections present saved scores/factors, ranked hypotheses, contradictory evidence,
original-model feature deviations, actual anomaly duration bands, action priorities,
verification and diagnostic limits. Similar anomalies/baselines consolidate into
referenced tables, related plots combine, and the action plan moves earlier. Full
technical evidence remains in the dashboard, saved records and existing exports.
Existing PDF/CSV/PNG endpoints, immutable old versions, collectors, models,
thresholds and approval mechanisms are preserved.

[MILESTONE_7_4.md](MILESTONE_7_4.md) records regression results, synthetic scenario
PDFs, real collector/browser coverage, visual checks and platform/provider limits.
Delivery is an open feature PR, never a direct main push or merge.

## Milestone 7.3 — Enhanced AI Intelligence & Confidence Scoring

Based on merged M7.2 at `ed5f483`; all work uses
`feature/enhanced-ai-intelligence-m7-3`. The existing LangGraph/Gemini investigation
workflow receives full-window metric facts and original fitted baseline
comparisons. Three deterministic evidence-support rubrics, hypothesis ranking,
contradictions, optional workload context and structured measurement/quote checks
are displayed in AI Investigation. Unsupported claims are withheld before report
conclusions are saved. Collectors, model training/inference, anomaly thresholds,
action allowlists, human approval and report layouts are preserved. No database
migration, dependencies, modes, chat or M7.4 redesign.

See [MILESTONE_7_3.md](MILESTONE_7_3.md) for formulas, bounds, regression results,
mocked versus real validation and the remaining live-Gemini/Windows acceptance.
Delivery is a feature-branch PR for manual review, not a merge.

## Milestone 7.2 — Personalized Home Dashboard

Based on merged M7.1 at `3dddfb8`; all work uses `feature/home-dashboard-m7-2`.
Home is the default and adds optional local personalization, read-only live
CPU/RAM/storage/network bento cards, a transparent deterministic headroom score,
current observations, explicitly historical findings, quick actions and recent
session/anomaly/report navigation. One additive GET reads transient snapshots and
all supported active sessions without creating persistent work. Existing capture,
ML/agents, reports, APIs and database schemas remain unchanged. M7.3 is excluded.

Frontend lint/build and 73 unit tests, 204 backend regressions, Ruff lint/format,
and all 21 browser cases across the three suites pass locally. Details, scoring
formula, sampling/history bounds and manual Windows/live-provider limits are in
[MILESTONE_7_2.md](MILESTONE_7_2.md). Delivery is an open PR to main, not a merge.

## Milestone 7.1 — UI/UX transformation

Based on merged M6 at `191da94`, fetched from `origin/main` before source changes.
Shared persistent navigation, collapsible sidebar, semantic dark/light theme tokens,
OS-aware persistent appearance preferences, interactive metric cards and history
charts, system gauges, contextual help, anomaly filters, compact expandable
investigation progress, and consistent report/settings presentation are implemented.
Existing monitoring hooks, API clients, ML/agents, backend and immutable report
pipelines are preserved. No dependencies, home dashboard (M7.2), or Simple/Advanced
modes (M7.3) were added.

Local validation: 46 frontend unit tests, 197 backend regressions, all 18 browser
cases across the three suites, lint and production build pass. The browser cases
include both themes, seven pages, 320–1440 px layouts, keyboard navigation, concurrent
real captures across theme/navigation changes, ML training, evidence/approvals and
PDF/CSV regeneration/history. Details and remaining Windows/live-provider limits:
[MILESTONE_7_1.md](MILESTONE_7_1.md).

## M6 implementation

- Inspect master sections 14–18 and audit the integrated Definition of Done.
  Preserve the existing architecture, APIs, SQLite history, Gemini model/schema/
  native history handling, tool boundaries, and redesigned reports.
- Capture a terminal **actual** application sample on Stop, including immediate
  Stop; preserve idempotency, PID identity and ongoing system capture.
- Stop/cancel report producers before waiting for analytics on shutdown. Validate recovery
  for running captures, analysis/training, tools, investigations and report jobs;
  pending human approval never auto-executes.
- Reject oversized analysis/report jobs with a count query before loading metric
  JSON; make report status/history/downloads avoid hydrating full snapshots.
- Sanitize unexpected analytics failures by class, keeping safe backend-authored
  baseline validation guidance. No raw exception/evidence/credentials in API errors.
- Map tool:<UUID> and saved tool UUID to the same short report evidence reference,
  preserving saved artifacts and internal evidence validation.
- Recover post-Stop report status polling after transient backend failure.
  Fix same-mode Reports selection clearing capture options. Preserve mounted
  application/system views; make home/history navigation consistent.
- Improve checkbox label spacing/readability while preserving the existing theme.
  Replace the obsolete Settings placeholder with read-only backend AI/report
  capability/configuration status; no browser credential entry or provider probe.
- Add backend integration cases for both actual collectors, analytics, test-only
  reasoning with real tools/approval/follow-up, automatic reports/regeneration,
  raw CSV, immutable PDF hashes, reload/restart, concurrency and resource bounds.
- Add Chromium end-to-end coverage through capture → analytics → actual authorized
  log/Bandit tools → explicit approval → report regeneration/PDF/CSV/history for
  both modes. Preserve original 11 monitoring/report and 2 agent browser cases.
- Add seven bounded normal/CPU/memory/thread/network/disk/structured-error workload
  scenarios. Validate real measurements, detector outputs and cleanup; never
  inject monitoring rows. Label demonstration thresholds and host noise.
- Add an owned-server concurrent capture/latency/resource/report-time benchmark
  and real unclean restart oracle. CI uses a three-minute capture; local default
  is 60 seconds. Record CPU units, RSS, sample spacing, actual counts and bounds.
- Add actual repository-local Semgrep scanning and agent-adapter smoke coverage,
  resolved Python vulnerability auditing, and retain Bandit/pip check/npm audit.
  Upgrade pytest to >=9.0.3,<10 for the advisory identified by pip-audit; do not
  ignore it or alter production Gemini dependencies.
- Finalize README and DEMO_GUIDE.md with exact Windows setup/demos, baseline
  training/held-out evaluation, live diagnostics, approval/report flows and
  acceptance checklist. MILESTONE_6_VALIDATION.md records executed results and
  specification/Definition-of-Done coverage.

## M6 verification and remaining acceptance

The selected cloud executor failed provisioning; repository changes are prepared
through GitHub and actual execution uses GitHub Actions. No local workspace test,
running Web Preview, new live Gemini success or native Windows manual UI/PDF
review is implied.

Current authoritative results, CI links, performance observations, vulnerability
resolution and artifact references are in
[MILESTONE_6_VALIDATION.md](MILESTONE_6_VALIDATION.md).
All 182 original backend regressions remain, with 15 M6 cases; original frontend/
browser tests are preserved. New test-only reasoning does not change production
providers, fabricate metrics or bypass approvals.

M6 manual Windows/live-provider acceptance remains unchecked until actually
performed. Follow [DEMO_GUIDE.md](DEMO_GUIDE.md), record outcomes on the PR, review
all limitations, and merge only after review. Longer soak testing, optional native
Windows Semgrep support and remote authenticated deployment are not established
by these bounded CI runs. No new milestone or unrelated architectural rewrite.
