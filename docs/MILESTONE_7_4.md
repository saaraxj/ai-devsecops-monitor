# M7.4 — Intelligent Report Transformation

## Scope and delivery

All work remains on `feature/intelligent-reports-m7-4`, updating existing PR #13.
The branch was originally based on merged M7.3 / PR #12 at
`5436595235784a274e6562205b80e4a7ec4fde40`; this refinement starts from its existing
M7.4 commit `9aca7fbf01623577f924476c08e5845311df3d96`. M1–M6 and M7.1–M7.3,
master specification, reporting, saved intelligence and integration coverage were
reviewed. Main is not modified, pushed or merged.

Validation date: **9 December 2026, Asia/Calcutta**. Report timestamps remain UTC.
No dependencies, database migration, alternate report mode or conversational
assistant were added. Collectors, ML models, thresholds, score formulas, agent
workflow/tools, security restrictions and human approvals are unchanged.

## Concise single report format

New PDF and dashboard previews share presentation schema **4**. There is one
adaptive report, with no summary/detailed toggle. Short or incomplete captures can
be shorter than five pages; typical complete fixtures take 5–8 pages, and complex
unique findings or long saved explanations may require more. There is no hard page
cap that silently truncates tables or verification steps.

| Order | Section | Content |
|---|---|---|
| 1 | Intelligent Executive Summary | Scope, duration, count/severity, saved investigation status, KPI cards, unchanged confidence gauges and leading actions. |
| 2 | AI Findings and Root Cause Analysis | Saved temporal patterns, leading evidence-linked observations and up to three hypotheses in saved rank order; support, contradiction, impact, uncertainty and action verification references. Referenced facts are explained once. The number shown versus saved is disclosed. |
| 3 | Prioritized Action Plan | Earlier placement; deduplicated saved actions with existing priority, reasoning, benefit, verification and evidence references. Missing plans are explicitly unavailable. |
| 4 | Performance Trends and Anomaly Timeline | Grouped event lanes, real duration bands, aligned CPU/memory panels and relevant paired rate plots; saved cross-metric relationships. |
| 5 | Consolidated ML and Rule-Based Findings | Detector/severity/pattern groups, event counts and A references, measured example evidence, event-start windows and longest individual duration; leading saved baseline deviations grouped across equivalent features/baselines. |
| 6 | Key Statistics and Diagnostic Limitations | One statistics table, actual tool outcomes and coverage, capture-specific limitations, saved score factor/cap summary and a short source key. |

The action plan intentionally precedes graphs and detector details. The print
identity stays navy/violet on white, with embedded fonts, readable table headers,
KPI cards, score gauges, text-and-color priorities, UTC axes (including subsecond ticks for short captures) and page numbers.
Tables split dynamically and repeat headers; section/table titles stay with
following content. Related plots preserve aspect ratio and labelled units.

### Consolidation and preserved evidence

- Events group by **existing detector, severity, kind and metric set**. Groups
  retain every included event and count. A ranges compress only consecutive
  references; no additional event is implied. A representative example is labelled
  with its source reference, and repeated metric labels are removed.
- Timeline lanes match the G references in the findings table. Each actual event
  interval/point is drawn separately, retaining gaps. Up to 12 groups are shown in
  saved severity order; all included groups remain in the table. Event-start range
  is not described as continuous anomalous duration.
- The leading three deviations per saved baseline comparison are consolidated by
  feature, fitted mean and fitted scale. Observed and standardized-deviation ranges
  retain their event references. Positive means above the baseline, negative below;
  this is not feature importance, causal certainty or a probability. No new model
  load, inference or baseline reconstruction occurs. Full saved comparisons and
  imputation/provenance details remain accessible in the dashboard.
- Equivalent action text is merged. Similar wording additionally requires shared
  fact IDs, at least three shared substantive words and token overlap of 0.55.
  Direction, negation, metric scope and numerical conditions must also match;
  similar text alone does not merge unrelated evidence. Distinct reasoning,
  benefits, steps and references are retained; the highest **saved** priority wins.
  AI quotations and source paths stay exact; deterministic descriptions use readable
  units. No new recommendation, priority or causal verification is invented.
- CPU and memory use separate aligned axes. Upload/download and related disk/I/O
  rates share units and time. Disk plots appear when saved anomalies concern disk
  rates. No metric series is normalized or substituted for a missing measurement.
  Original individual metric PNGs remain downloadable, alongside combined figures.
- Raw identifiers, hashes, configurations, full fact dumps and repeated statistical
  narratives are excluded from the new PDF. Controlled measurement descriptions
  use friendly labels, binary byte units and rounded decimal values. AI source-path
  quotations remain intact. Full redacted snapshot, original anomalies, model/rule
  metadata, diagnostic and approval records, fact/reference mappings and withheld
  claims remain expandable in the dashboard and unchanged in stored evidence.
  Existing full-precision measurement CSV exports are unchanged.

The v3 presentation adapter remains an internal compatibility composition step;
there is no second report option. Stored v2/v3 presentations and artifacts keep
their original layout and bytes. A missing presentation receives a read-only v4
preview with an explicit original-PDF notice. Regeneration creates a new immutable
version. Existing routes, download headers, hashes, limits and CSV columns remain.

## Saved evidence, confidence and safeguards

`ReportService` reuses the latest saved investigation in the requested mode and
session, including failed/incomplete/pending cases. It can await an already-running
job within the existing bound. It never starts an investigation, constructs a
provider, approves an action or requests Gemini. Legacy `use_ai` and
`REPORTS_USE_AI` are accepted but cannot enable new AI work; status advertises
`new_ai_investigations: false`. The explicit Investigation shortcut is preserved.

M7.3 supplies all scores, factors, caps, versions, ranks, facts and recommendations.
Reporting imports no scoring calculator or provider. Zero remains an available
score; missing, malformed, wrong-scope or out-of-range values remain unavailable.
Scores describe evidence support for the captured session, not causal probabilities
or current PC health. No per-hypothesis probability is manufactured. Unsupported
claims remain audit-only; old saved rejections are not silently revalidated or
rewritten when generating a report. New findings require an explicit investigation
and regeneration. Latency/impact and verified causes remain unknown when unmeasured.

Equal-time thirds are descriptive time windows, not inferred named workload stages.
They require matching saved scope/count, at least nine samples and no recorded
gaps/out-of-window timestamps. Original rows reveal gaps/missing values hidden by
chart downsampling; combined and individual plots insert breaks instead of zeros.
Both lines contribute to a shared rate graph's vertical range, tested explicitly
against clipping. No fresh temporal analysis or scoring occurs during reporting.

### Numerical-claim mismatch investigation

Reproduced two defects in M7.3 structured numeric validation: a comma-formatted
`1,024` was tokenized as separate numbers, and byte conversions treated decimal
MB and binary MiB interchangeably. Structured outputs using a correct explicitly
labelled display value could also disagree with an authoritative stored-byte field.

A small deterministic normalization helper now parses grouped numbers, scientific
notation and Unicode minus signs. It distinguishes B/KB/MB/GB from KiB/MiB/GiB,
rates from quantities, percent from counts, and milliseconds from seconds. Baseline
features use the existing metric-unit catalog when no explicit unit is saved.
Count, correlation and standardized-deviation fields do not inherit byte units.

Fact identity, cited successful evidence, cited field binding and diagnostic quote
checks remain mandatory. Raw checks retain their original strict tolerance. A
converted structured value must appear in the prose with an explicit compatible
unit and equal the saved value rounded to that displayed precision; it must also
stay within 0.5% of the converted measurement (with a 1e-9 numerical floor), so
coarse rounding cannot turn substantial measurements into zero. Prose is checked
against successfully verified authoritative fields, never failed check values.
Mismatched units/signs/values, fabricated sources and quotations remain withheld.
No prompts, structured-output schema, scoring formulas or autonomous workflow changed.

## Validation

Cloud Linux, Python 3.12, Node 24, Chromium. Existing scripts and dependencies only;
`MPLCONFIGDIR=/tmp/appmonitor-mpl`, browser executable `/usr/bin/chromium`.
All browser suites run sequentially with their configured test servers. No user
browser/preview session was opened.

| Check | Result |
|---|---|
| Full backend regression | 302 passed; 49 new refinement cases, existing coverage retained |
| Ruff lint and format: app/tests/sample_apps/scripts | Pass |
| Frontend lint | Pass |
| Frontend unit tests | 81 passed |
| Production build | Pass; existing >500 kB bundle warning remains |
| Main Playwright suite | 17 passed |
| Agent Playwright suite | 2 passed |
| Integration Playwright suite | 2 passed |
| Diff whitespace validation | Pass |

Seventeen compact-report cases and 32 numeric-validation cases were added.
New coverage includes both modes with 0, 2, 12 and 96 anomalies, exact group
membership/counts, unchanged source snapshots and saved scores, deduplication that
retains distinct verification/benefit/evidence, legacy v3 rendering, paired graph
range and numeric normalization/negative validation. Existing normal/anomalous,
incomplete/failed AI, unavailable/no-provider, real fitted-model baseline,
wrong-scope, hidden-gap, long-text pagination, genuine v2 immutability, CSV,
restart, scan/log redaction, approvals and collector tests remain.

The interrupted work was inspected and backed up before resuming. Existing branch
and open PR #13 were verified against the remote; no implementation was restarted.
Review added conservative action-intent guards, exact AI quotation preservation,
subsecond graph ticks and explicit uncited legacy references. The initial full
backend rerun exposed a new test that selected the first action despite priority
sorting (300 passed, one test assertion failed); it now locates its intended action.
The complete suite then passed all 302 cases after that correction and final
deduplication checks. All 21 browser cases passed (17 main, 2 agent, 2 integration).
Final logs and generated review artifacts are outside the checkout under
`/workspace/m7-4-*`; source, tests and this document are committed together.

The initial layout-dependent assertions were updated to the six-section format;
raw-log and internal-ID assertions now verify retained source records rather than
PDF dumps. Inspection caught an orphan table title and combined-rate vertical
clipping; both were fixed before final validation. Long-table assertions normalize
line wrapping while still requiring the final uncertainty and verification text.

### Reproducible page-count comparison and inspection

The user's original 32-page PDF and its exact saved investigation are not in this
checkout. The comparison below uses a self-contained **equivalent-duration/count
synthetic fixture**, with 77 readings spanning exactly 76 seconds and 12 saved
events, unchanged M7.3 scores, baseline deviations, hypotheses and actions. Both
renderers receive the same saved snapshot and figures.

| Monitoring mode | Previous v3 layout | Refined v4 layout |
|---|---:|---:|
| Application | 18 pages | 5 pages |
| System & Network | 20 pages | 5 pages |

The 0/2/96-event fixtures also assert a maximum of eight pages; normal/anomalous,
incomplete/failed and fitted-baseline PDF scenarios exercise adaptive length.
This demonstrates substantial reduction, not a claim that the exact original
user PDF was regenerated. Graphs, tables, references, glyphs, readable units,
source score values, repeated headers, final text and page numbers are inspected
using rasterized PDFs, selectable text and automated assertions. The inspected
complete normal/anomalous cases take five pages, incomplete/failed cases four,
and fitted-model examples six to eight. Twelve PDFs had zero words outside the
checked safe page bounds (44–568 pt horizontally, 10–783 pt vertically on Letter
pages). Raster inspection confirmed readable gauges, paired graph legends and
ranges, repeated table headers and intact source references. These checks do not
constitute PDF/UA certification.

Reproduce PDFs and before/after counts outside the repository:

```bash
cd backend
MPLCONFIGDIR=/tmp/appmonitor-mpl M74_REPORT_ARTIFACTS=/tmp/m7-4-review \
  .venv/bin/python -m pytest -q tests/test_compact_reports.py tests/test_intelligent_reports.py
```

Review artifacts in this workspace: `/workspace/m7-4-refinement-review` (not
committed). These fixtures are synthetic, with mocked/saved reasoning; no live
Gemini validation or real diagnosis is claimed. Existing browser suites exercise
real psutil captures, SQLite, ML training, scan/log tools, approvals and PDF/CSV;
agent/integration reasoning uses existing mocked providers.

## Limits and manual acceptance

Native Windows viewers/printers and local device permissions remain manual
acceptance. PDF/UA certification is not added. Complex unique baselines, many
distinct groups or unusually long saved recommendations can exceed eight pages;
meaningful evidence/steps are not silently discarded to meet a page cap. Existing
bounds remain 100,000 samples, 500 included anomalies, 1,000 chart points and
32 MiB per artifact. Source truncation and unavailable diagnostics are disclosed.
Older PDF files are immutable: regenerate explicitly to use the concise layout.
