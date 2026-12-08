# M7.4 — Intelligent Report Transformation

## Scope and base

Implemented on `feature/intelligent-reports-m7-4` from freshly fetched `origin/main`
`5436595235784a274e6562205b80e4a7ec4fde40`, which merges M7.3 / PR #12. The master
specification, implementation plan, M5 reporting, M6 integration, M7.1 design,
M7.2 Home and M7.3 intelligence/scoring implementations and validation were
reviewed before changes. Main was neither checked out nor modified.

Validation date: **9 December 2026, Asia/Calcutta**. Report timestamps and axes
remain explicitly UTC. This milestone changes reporting and its presentation;
collectors, ML algorithms/models, anomaly thresholds, Gemini prompts/schema,
agent tools, security restrictions and approval execution are preserved. No new
dependencies, database migration, conversational assistant or mode switch.

## Seven-section document

New reports use presentation schema **3**, shared by the PDF renderer and Reports
UI. Existing numeric/unit/statistics/evidence formatters remain in use. The
version-2 builder remains available for compatibility; stored older presentations
and downloaded artifacts are never rewritten.

| Section | Presentation |
|---|---|
| Intelligent Executive Summary | Capture scope/outcome, KPI cards, available saved evidence-support gauges, saved observation and top recommendation. Missing/failed/incomplete AI is stated explicitly. |
| AI Root Cause Analysis | Saved hypothesis ranking, compact comparison table, supporting and contradictory fact references, uncertainty and potential impact. The score is explicitly for the capture, not a probability for each hypothesis. |
| Performance & Event Timeline | Capture/sample/event timeline, actual anomaly-duration bands, primary metric charts, saved temporal patterns and cross-metric relationships. |
| ML & Rule-Based Findings | Included detector counts and recorded severities, measured evidence, original-model baseline deviations, training/time context and imputation caveats. |
| Prioritized Action Plan | Saved recommendations sorted by their existing priority; exact duplicate action text is reduced. Source, reasoning, expected benefit and verification steps remain visible. No substitute generic plan is invented when none was saved. |
| Diagnostic Coverage & Limitations | Tool outcomes, capture coverage, missing/denied/failed diagnostics, analysis/AI availability, verification and approval state, and source limitations. |
| Technical Appendix | Capture metadata, all statistics/counter deltas, secondary charts, evidence/fact indices, score factors/caps/version, original baseline provenance, rules, diagnostic audit, withheld-claim audit, terminology and storage. Full redacted records remain expandable in the UI. |

The executive summary is concise; full recommendations and evidence appear in
their detailed sections. Ordinary findings stay together across page boundaries;
oversized text/tables can split with repeated table headers. Fonts are embedded,
colors use navy/violet on white for print, graph dimensions preserve aspect ratio,
and page headers/footers identify mode, UTC scope and page number. Priorities use
both text and color. Extra metric graphs move to the appendix, rather than being
removed or excluded from PNG downloads.

## Saved evidence only: no report-triggered Gemini

`ReportService` looks up the latest saved investigation in the requested session
and monitoring mode. It may await an **already running** investigation within the
existing configured wait. With no saved investigation, it generates the measured
report with an explicit unavailable state. It never starts an investigation,
constructs a provider, approves an action or requests Gemini. Generation,
regeneration, preview and download all obey this rule.

The existing request field `use_ai` and environment setting `REPORTS_USE_AI` remain
accepted for compatibility, but neither can enable new AI work. New report
metadata records `use_ai: false`; status exposes `new_ai_investigations: false`.
Historical report metadata retains its original values. The obsolete Reports
checkbox is removed. A functional **Open AI Investigation** shortcut leads to the
existing explicit Start workflow; returning and regenerating includes its saved
findings. Settings, README, example configuration and API documentation explain
this change. Existing report automation, queue/deduplication, analytic waits,
shutdown/recovery, download routes and immutable version handling remain intact.

M6/backend/browser integration tests now explicitly start the investigation after
the first measured report, regenerate to include pending approval, approve via the
existing workflow, then regenerate again. Monitoring, scan/log tools, approval,
verification, PDF/CSV, restart and old-byte assertions remain, with additional
assertions that the initial report creates **zero** investigations.

## Scores and claims: presentation, not new reasoning

M7.3's saved `conclusion.intelligence` supplies the three score values, factor
contributions, caps, methodology version, ranking, facts, baseline explanations,
recommendations, validation results and limitations. Reporting imports neither
its scoring calculator nor a provider. Tests forbid score/inference/provider
entry while report generation and regeneration reuse the saved result.

- Valid finite saved values from 0–100 are displayed as recorded. Zero is an
  available score; absent, malformed or out-of-range values remain unavailable,
  never converted to zero or clamped. Scope mismatches exclude enhanced scores
  and facts. No qualitative model opinion is converted into points.
- Both views label scores as evidence support, not calibrated probabilities or
  health/severity. The PDF appendix includes the **saved** factors and caps;
  reporting does not reproduce or update their formulas. See
  [M7.3 methodology](MILESTONE_7_3.md).
- Rankings follow the saved valid hypothesis order; older unranked hypotheses
  retain their original order and are labelled accordingly. Missing contradictory
  facts are not confirmation. Missing impact evidence is explicitly “not
  established”; no new impact diagnosis or likelihood is fabricated.
- Accepted observations/hypotheses/recommendations stay distinct from measured
  facts. M7.3's withheld claims remain audit-only. Legacy opinions are qualified,
  and failed/incomplete investigations never acquire an invented finding or score.
- AI prose and quoted source paths are preserved, apart from known UUID-to-short-
  reference substitutions. Friendly metric labels are used for controlled saved
  fact/pattern descriptions. Original strings, IDs and measurements remain in the
  saved snapshot/appendix, preserving traceability.

The Investigation and Reports UI share `EvidenceScoreCard`, including accessible
meters, factor expansion, unavailable states and contextual help. Priority colors
and explicit unknown-impact/evidence wording are consistent. The report preview
uses the same section document and chart PNG bytes embedded in its PDF; there is
no independent frontend reasoning or scoring implementation.

## Timeline, plots and ML fidelity

Metric plots retain recorded values and units, adding shaded anomaly intervals
and dashed event starts. Point events receive no invented duration. The compact
timeline selects at most 12 event lanes by **saved** severity, then displays them
chronologically with the corresponding A references. The full bounded anomaly
set remains in findings/evidence; source truncation limits are disclosed.

Equal-time thirds are descriptive annotations aligned to the saved M7.3 capture
and original sample endpoints. They require matching scope/count, at least nine
samples and no recorded gaps/out-of-window timestamps. They are not invented
named workload stages. Workload context remains user-reported/unverified. Saved
phase patterns and relationships are copied; no new correlation is computed.

For downsampled charts, the renderer uses original stored rows and existing rate
preparation to find gaps and missing observations hidden between plotted points.
It inserts line breaks, not zeros or interpolated measurements. Graphs remain
bounded at the existing summary's 1,000 points; all original samples remain in
statistics/CSV within existing limits. UTC tick precision adapts to short captures
and long windows. No available numeric data means no fabricated metric graph.

Baseline tables reuse M7.3's original fitted means, scales, deviations and model
IDs. They do not load the newest model or perform new inference/explainability.
Imputation elsewhere in an episode, missing statistics and the difference between
standardized deviations and feature importance/causation are disclosed. Tests
train a real Isolation Forest on controlled normal fixtures, save an investigation,
change model metadata afterward, and verify reports still show the saved original
comparison. These are synthetic fixtures, not live diagnoses.

## Compatibility and data integrity

- Stored version-2 documents retain their ten-section layout in preview. Snapshots
  without a presentation receive a read-only schema-3 preview, with a notice that
  the downloaded PDF remains original. Regeneration creates a new version.
- PDF/CSV/PNG URLs, response headers, artifact hashes/integrity checks, report and
  session bindings, CSV columns/full precision and formula escaping are preserved.
- Detailed statistics, model metadata, rule configuration, raw tool/approval
  records and withheld-claim audit remain available. Short S/M/A/D/I/F references
  map to original identifiers; baseline sources and score caps are indexed.
- The original M5 layout and missing-presentation fallback are tested without
  mutating snapshots or PDF bytes. New and old report versions survive restart.

## Executed validation

Cloud Linux, Python 3.12, Node 24, Chromium. Backend commands use the existing
`.venv`; frontend commands use existing npm scripts. Browser suites use
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium` and their configured test
servers, sequentially. `MPLCONFIGDIR=/tmp/appmonitor-mpl` avoids a readonly font
cache. No user preview/browser session was opened.

| Check | Result |
|---|---|
| Backend regression, `python -m pytest -q tests` | 253 passed; all existing coverage retained |
| Ruff lint / format (app, tests, sample_apps, scripts) | Pass |
| Frontend lint, `npm run lint` | Pass |
| Frontend unit tests, `npm test` | 79 passed |
| Production build, `npm run build` | Pass; existing >500 kB bundle warning remains |
| Main Playwright suite | 17 passed |
| Agent Playwright suite | 2 passed |
| Integration Playwright suite | 2 passed; final copy/score-cap rerun also passed |
| `git diff --check` | Pass |

Seventeen new backend cases cover both modes across normal, anomalous, incomplete
and failed-investigation scenarios; exact saved score/factor/recommendation/rank
fidelity; no new provider requests for either legacy flag; real fitted baseline
reuse after metadata drift; missing/invalid/wrong-scope scores; gaps hidden by
downsampling; long evidence/recommendation pagination; genuine v2 layout/byte
immutability; and unaltered source-path quotations. Frontend additions check v3
scores (including zero versus unavailable), evidence, uncertainties, priorities,
verification expansion, v2 compatibility and explicit navigation to investigation.

All scenario PDF fixtures use **synthetic measurements and mocked reasoning**.
Existing browser suites exercise **real psutil captures, SQLite, tools/scanners,
ML training, approval and PDF/CSV generation**; Gemini reasoning remains mocked in
agent/integration test entry points. No live Gemini validation is claimed or
needed to format saved evidence, and no provider credential was available.

The initial main browser run still used the removed AI checkbox and timed out in
the two report cases. Those assertions now verify its absence and unavailable
meters instead; generation, regeneration, graph/download, mobile and immutable-
byte assertions remain. The complete rerun passed. Other initial test updates
reflect the intentional seven-section schema and explicit investigation workflow;
functional coverage was retained rather than deleting those cases.

## PDF inspection and reproducibility

Generated and visually inspected both modes, including normal, anomalous,
incomplete/failed AI and original-baseline examples. Review included first-page
hierarchy, multi-page findings/tables, banded plots, glyphs, page chrome, appendix
and unavailable gauges. Poppler rasterizations/contact sheets and text bounding
boxes supplement PyPDF checks for section/value fidelity, page content, page
numbers and oversized evidence splitting. All ten inspected PDFs had zero words outside the checked page-safe text bounds
(44–568 pt horizontally, 10–783 pt vertically on 612 × 792 pt pages). The eight
core scenarios span 9–16 pages; original-baseline examples span 16–20 pages.
Final graph labels were enlarged for print and the 17 PDF-focused cases were
rerun successfully. The samples were regenerated from the final formatter.

To retain validation PDFs and their source preview JSON locally:

```bash
cd backend
MPLCONFIGDIR=/tmp/appmonitor-mpl M74_REPORT_ARTIFACTS=/tmp/m7-4-review \
  .venv/bin/python -m pytest -q tests/test_intelligent_reports.py
```

`M74_REPORT_ARTIFACTS` is test-only; production artifact storage stays in SQLite.
The workspace review directory is `/workspace/m7-4-review` (outside the checkout)
and is not committed. The PDFs there are explicitly synthetic validation samples.

## Remaining limits / local acceptance

- Native Windows/PDF-viewer/printer acceptance remains manual. Linux PDF rendering,
  raw-value checks and browser workflows do not establish every Windows font,
  counter permission, device or viewer behavior.
- Reports do not repair absent/failed AI or recompute old scores. Start a new
  investigation explicitly and regenerate when newer findings are desired.
  Current analytics may postdate the saved investigation; both provenance records
  and this limitation remain visible. No current-state claim is inferred from an
  old capture.
- M7.3 does not provide verified per-hypothesis causal probabilities, measured
  user-facing latency/impact or named workload telemetry. These remain unknown;
  the report does not infer them to fill the layout.
- Existing bounds remain: 100,000 capture samples, 500 included findings, bounded
  agent evidence, 1,000 graph points and 32 MiB per artifact. The compact timeline
  shows up to 12 lanes; remaining findings and secondary plots stay accessible.
- Very large source sets can produce a long technical appendix. No compression of
  evidence silently drops detailed audit/statistical information. PDF text is
  selectable and fonts are embedded; PDF/UA tagging and a formal screen-reader
  certification are not added in this milestone.
