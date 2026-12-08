# M7.3 — Enhanced AI Intelligence & Confidence Scoring

## Scope and base

Implemented on `feature/enhanced-ai-intelligence-m7-3`, created from freshly fetched
`origin/main` at `ed5f483df7ab14b5ae5a63c65d2323310ac9c4f9` (merged M7.2 / PR #11).
The master specification, README, implementation plan, M1–M6 code/validation and
M7.1/M7.2 records were reviewed before implementation. M5 reporting and the M6
integration validation are present. Main was not checked out, modified or pushed.
Historical preserved changes/stashes were not reapplied.

Only investigation intelligence is extended. The existing LangGraph graph,
Gemini adapter/native tool history, model selection, bounded tool allowlist,
redaction, approvals, follow-up execution, collectors, anomaly detectors,
Isolation Forest training/inference, database schema and report renderers remain
in place. No dependencies, new endpoints, monitoring sessions or provider calls
are introduced merely by opening a page. M7.4 PDF redesign, modes and chat are
excluded.

## Why findings were generic

The metrics tool exposed only the last 20 application or 5 system samples and
removed the analytics series. This hid early spikes, transitions and recovery.
Its summary could describe averages without the relationships or workload phases
needed to distinguish competing explanations. ML events contained worst-sample
feature values but no comparison to the fitted baseline. Conclusion validation
checked successful tool IDs, not measurement agreement or diagnostic quotations.
Recommendations had only free text and evidence IDs.

## Evidence and investigation changes

`backend/app/agents/intelligence.py` compiles full-window scalar evidence using
existing statistics/rule helpers. The metrics tool selects scalar columns only,
avoiding full per-device inventories for every row. It reuses the analytics
100,000-sample bound; oversize captures produce explicit unavailable evidence.
No chart downsampling or last-N inference is used. Work runs inside the existing
bounded diagnostic worker/thread, not a monitoring collector or new poller.

The packet contains counts, units, first/last/min/max/mean/net change, equal-time
third phase means, valid adjacent coverage, gaps, out-of-window timestamps,
capture age, bounded patterns and up to three strong paired relationships.
All nulls stay missing. CPU is machine percent in system mode and percent of one
logical CPU in application mode; process CPU can exceed 100%.

- CPU sustained intervals use the saved rule configuration and split at gaps or
  missing CPU. Transition requires late minus early mean at least the configured
  CPU jump; recovery requires peak minus early mean at least that jump and late
  mean within one quarter jump of early mean.
- Memory growth describes increasing early/middle/late means with net growth at
  least the saved memory-net-growth value. It does not label a memory leak.
- Host transfer activity uses the saved bandwidth threshold. Recovery requires
  late activity below that threshold and a peak at least the configured baseline
  multiplier times both early and late activity. Link capacity/application
  ownership are unknown; activity is not diagnosed as saturation or exfiltration.
- Phase inferences need at least 9 observed metric values and 80% availability;
  no gaps or out-of-window samples. Pearson relationships need at least 8 pairs
  and 80% paired coverage, variation in both metrics and |r| >= 0.7. Gaps and
  invalid capture timestamps suppress correlations. The strongest three are
  returned, excluding the redundant RAM-bytes/RAM-percent pair. These are
  descriptive, potentially confounded associations, never directional causation.

The existing anomaly tool prioritizes the selected saved anomaly, returns up to
20 records and explains up to three ML events using **each event's original
model ID**, not the newest model. It reads existing `features`, `scaler_mean`,
`scaler_scale` and `training_rows` metadata. Deviation is
`(observed_feature - fitted_scaler_mean) / fitted_scaler_scale`. These are
median-imputed fitted baseline statistics, not raw-baseline quantiles, SHAP,
Isolation Forest feature importance, probabilities or causal contributions.
Missing features/statistics remain unavailable. Scale 1 may represent a constant
training feature. Imputation elsewhere in the episode is disclosed.

Stable fact IDs bind metric/pattern/capture/baseline facts to actual tool
records. Live process facts carry unique tool IDs and explicitly describe
post-capture measurements. The 20,000-character tool result limit is retained:
redundant raw tail/analytics detail is reduced first; anomaly tails are shortened
before dropping selected evidence or fitted statistics. Reduction is disclosed.
The existing excerpt fallback still applies to an exceptional oversized result;
an excerpt does not become a structured measurement fact.

Gemini receives explicit instructions to compare phases, sustained demand,
recovery, memory and I/O/network relationships; consider intended/normal work;
use original baseline deviations; and distinguish historical from live evidence.
Recommendations now have priority, measurement-specific reasoning, expected
benefit and verification steps. Deterministic next steps from measured patterns
provide an additional grounded comparison, not a second autonomous agent.

An optional `workload_context` (maximum 2,000 characters) is accepted on the
existing start API, redacted, persisted in the existing conclusion JSON and
shown with findings. It is user-reported, unverified data, not tool instructions
or score credit. Empty/omitted context preserves the old request format.

## Scores: version 7.3.1

All three are programmatic integers from 0–100, computed without Gemini. They are
**evidence-support rubrics, not AI self-confidence, calibrated probabilities,
percent certainty, severity or the M7.2 PC health score**. Factors and caps are
persisted with the investigation so old results do not silently change later.
Each factor earns `weight * clamp(fraction, 0, 1)`; factors round to two decimals
and their sum rounds to an integer (Python rounding). The 30-sample/30-second
conventions express evidence depth; they are not learned/calibrated cutoffs.

| Score | Factors, maximum points | Caps and interpretation |
|---|---|---|
| Data Quality Score | Sample depth: 30 × samples/30; scalar availability: 30 × observed/expected scalar values; time coverage: 25 × valid covered seconds/capture duration; successfully stopped without error: 15 | Minimum of factor sum, scalar availability percentage and in-window timestamp percentage. Missing everything yields zero. Optional unsupported measurements reduce availability honestly. |
| Behavioural Interpretation Confidence | Depth: 25 × samples/30; time coverage: 25 × covered/duration; CPU and memory availability: 25 × observed/expected core values; temporal resolution: 25 × duration/30, only with >=9 samples and no gaps | Capped by CPU/memory availability and in-window timestamp percentage. High support can describe stable/normal work; it does not imply a fault or identify a cause. |
| Root Cause Evidence Score | Measured temporal pattern: 20; cross-metric association with a pattern: 15; persisted anomaly evidence: 10; in-window authorized log containing a non-negated, nonzero error/timeout/exception/failed/retry/pressure clue: 10; causal verification: 45 | Minimum of factor sum and Data Quality Score. Causal verification always earns zero with current capabilities, so the maximum is **55**, never 100. Timestamp/keyword overlap is a clue, not verified relevance. Integrity checks, static scans, post-capture PID inspection and read-only follow-ups earn no causal credit. |

Valid coverage sums positive adjacent intervals no longer than three configured
intervals, with both endpoints inside the capture timestamps. Expected scalar
values use the existing process/system metric catalogs, including derived process
I/O rates. Missing/first-rate observations are not filled with zero.

A capture older than five minutes (or with unknown end time) is explicitly
historical. The UI also checks the stored end timestamp at view time, so an old
investigation cannot retain a stale “recent” badge. Age does not invalidate what was observed in the original window;
findings never imply the machine is still in that state. New process inspection
is labelled post-capture. Log credit requires an explicit ISO-8601 timestamp
with timezone inside the original window; timezone-ambiguous, missing or newer
log timestamps do not earn credit. Obvious negated messages and zero/false error
values do not earn diagnostic credit either; keyword parsing still cannot certify
semantic relevance or cause. No causal profiler/intervention support is
fabricated to fill the reserved 45 points.

## Claim checks, ranking and compatibility

The shared Gemini wire schema still uses only inline objects, arrays, primitives
and enums, without refs, nullable unions, bounds or closed-object keywords.
Strict Pydantic bounds/allowlists still apply internally. New claim fields have
defaults so older provider responses and saved investigations remain readable;
proposal remains optional and requires the existing explicit persisted approval.
The old qualitative `confidence` enum is retained for API/report compatibility;
the enhanced UI does not present it as a calculated score.

Checks enforce successful cited tool IDs, fact provenance within those cited
records (including repeat tool calls), numeric field/value agreement and exact
authorized log/scanner quotations. Numerical prose outside literal diagnostic
quotes needs structured checks; bytes may be displayed in binary units.
Structured values use 0.01% relative / 0.0001 absolute tolerance; prose allows
0.5% / 0.005 for rounding. A conservative language guard withholds unqualified
claims of definitive causation. This is not an NLP proof system: arbitrary
free-text semantics, completeness of evidence and correct interpretation of
correlations cannot be certified. Provenance-only legacy prose is labelled as
such, not described as fully validated.

Failed claims are excluded from accepted observations/hypotheses/recommendations
**before persistence**, so existing reports consume accepted conclusions. Their
text and rejection reasons remain in a separate audit list. No PDF layouts or
artifact versions are changed. Successful hypotheses are ranked by the count of
distinct supporting fact IDs minus distinct contradictory IDs; ties retain
provider order. This transparent ranking is evidence organization, not causal
importance. Supporting/contradictory measured facts and per-hypothesis uncertainty
are displayed alongside it. No contradictory facts cited is explicitly not
confirmation.

Old investigations do not receive made-up scores: the UI displays “Evidence
scores unavailable” and preserves their findings/approvals. All additions fit
existing JSON columns. Old request payloads, conclusions, APIs and saved report
snapshots remain valid; no migrations or automatic reruns are performed.

## Validation

Executed on the cloud Linux executor with Python 3.12, Node 24 and Chromium.
Commands run from `backend`/`frontend` as appropriate. `MPLCONFIGDIR` was directed
to `/tmp/appmonitor-mpl`; browser suites used
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium` and ran sequentially on
their existing test-server ports. No personal preview was opened.

| Check | Result |
|---|---|
| Backend regression (`python -m pytest -q tests`) | 236 passed (including 32 new intelligence cases) |
| Ruff lint and format check (app/tests/sample_apps/scripts) | Pass |
| Frontend lint (`npm run lint`) | Pass |
| Frontend unit tests (`npm test`) | 76 passed |
| Production build (`npm run build`) | Pass; existing >500 kB bundle warning remains |
| Main Playwright suite | 17 passed; active-capture case completed in 24.3s |
| Agent Playwright suite | 2 passed (both modes, real tools/approval, mocked reasoning) |
| Integration Playwright suite | 2 passed (real captures/tools/PDF/CSV, mocked reasoning) |
| `git diff --check` | Pass |

New backend tests cover normal, transient CPU spike/recovery, sustained CPU,
transition, increasing memory and simultaneous activity in both modes; host
network recovery and persisted anomalies; incomplete/failed captures, gaps,
missing values/out-of-window timestamps; failed diagnostics; historical and
aligned/unaligned logs and negated/zero error messages; original versus newer ML baseline statistics; missing ML
statistics; fact/measurement/quote/causation validation; quote bypass attempts;
repeat tool provenance; bounded payloads; redacted workload context, persistence,
ranking, excluded claims and old schemas. They use **synthetic measurement
fixtures and mocked providers**, not claimed real-world diagnoses.

New frontend tests cover optional context (no implicit start), scope reset,
legacy unavailable scores, accessible score meters/factor expansion, supporting
and contradictory facts, uncertainty, ML comparison tables, recommendation
verification and withheld-claim audit. Updated agent browser cases exercise real
collectors, SQLite, diagnostics, context, score factors, approval/rejection and
reload in both modes, with **test-only mocked reasoning**. Existing suites retain
monitoring, Home, themes/navigation, analytics, training, report/PDF/CSV and
integration coverage.

Two initial main-suite runs passed 16/17; the active-capture/theme case exceeded
its 30-second test budget, with a running restored capture in the failure snapshot,
and cleanup saw a closed request context. This long two-capture test now has a
60-second budget, as the existing multi-page sweep does. All assertions remain.
The final full-suite result is recorded in the table. New agent-test selectors
were also scoped to distinguish the saved context from its textarea and the
factor term from its appended point value; these were test-locator corrections.

## Limitations and manual acceptance

- **No live Gemini validation:** neither a provider key in the environment nor
  `backend/.env` is available. Native message/schema and failure tests use mocked
  Gemini SDK responses. Scenario differences prove deterministic evidence and
  recommendations, not live model quality or provider acceptance of every new
  field. Existing schema compatibility regressions pass; a real provider run
  remains necessary for semantic acceptance.
- On the user's Windows backend, capture idle work, a bounded CPU task with
  recovery, memory growth and a known transfer. Investigate both monitoring modes,
  with and without workload context. Confirm differing supported hypotheses,
  cited values/quotes, contradictions, recommendations and score factors. Include
  denied/unavailable logs, a stopped process and a historical capture. Review
  normal explanations without forcing a fault; compare ML findings against the
  original selected training model. Approve/reject follow-ups and regenerate a
  PDF/CSV to check local integration. No secret needs to be shared in the PR.
- Confidence rubrics are intentionally conservative and not statistically
  calibrated. Phase summaries can hide within-phase detail; short/fragmented
  captures suppress inference. Correlation does not control for confounders.
  Actual response latency, source-level traces, workload identity, link capacity
  and intervention/counterfactual measurements remain unavailable.
- Existing generated PDFs retain the M5 layout. New score panels and enhanced
  fields are shown in AI Investigation; report redesign is deferred to M7.4.
