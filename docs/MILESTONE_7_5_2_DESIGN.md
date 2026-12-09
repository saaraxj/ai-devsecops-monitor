# M7.5.2 — Signal Desk design finalization

Status: **earlier design proposal, superseded by approved Spectrum Console**.

Visual direction superseded for review by
[M7.5.3 — Spectrum Console](MILESTONE_7_5_3_VISUAL_REVIEW.md). This document remains
the earlier proposal; its usability and functionality-preservation requirements
carry forward. See [production implementation](MILESTONE_7_5_3_IMPLEMENTATION.md) for the subsequent user-approved rollout.

## Baseline and branch

Fetched `origin/main` and created `feature/frontend-refinement-m7-5` from
`034a572c17f12ea2964a8d530bcd71d65783592a`. All subsequent M7.5 work belongs on
this feature branch. No main-branch edit, merge, new commit or push was performed.

Verified ancestry for M1 (`486da8e`), M2 (`00e71cd`), M3 (`d231221`), M4
(`ae33b44`), Gemini fixes (`65e2d33`), M5 (`d504c5a`), M6 (`191da94`), M7.1
(`3dddfb8`), M7.2 (`ed5f483`), M7.3 (`5436595`), M7.4 (`12d3dd7`), dashboard
personalization/settings (`04a171c`) and design tools (`034a572`). Their source
markers and all eleven design skill instructions are present. M7.5.1 was an audit
delivered for review, not a production implementation commit; its findings are
carried forward below.

## Approval artifacts

- [Portable eight-page concept](design/m7-5-2/index.html): one self-contained HTML
  document. All data and states are explicitly illustrative. No API calls,
  external assets, accounts or keys are involved.
- The review bundle contains 32 final screenshots: eight pages × two themes ×
  desktop/mobile. Supplemental screenshots show the mobile menu, evidence
  inspector and unavailable-data state. A gallery provides page/theme/size filters.
- Interaction examples cover navigation, theme switching, disclosures, a mobile
  menu, evidence dialog, finding search and pause-following-live. A Start, Stop,
  Train, Generate, Download or approval control never executes a backend action
  from this concept.
- Charts in this document are small inline SVG illustrations. **Production keeps
  Recharts**; this document does not introduce an alternative chart dependency.

For local review from the repository root:

```sh
python -m http.server 5176 --bind 127.0.0.1 --directory docs/design/m7-5-2
```

Open `http://127.0.0.1:5176/`. A page can be selected with
`?page=process&theme=dark`, where `page` is one of `home`, `process`, `system`,
`analytics`, `anomalies`, `investigation`, `reports`, `settings`.
`?page=home&theme=light&state=unavailable` shows a missing-data concept.
Choose any free, non-reserved local port if 5176 is occupied. This review server
is not part of application installation or startup.

## The finalized identity

**Signal Desk** is the common visual system. Its signature is a compact scope
bar, precise numeric readings, aligned signals, and a contextual evidence
inspector. **Trace Ledger** provides a sequential, readable evidence narrative
for Investigation and Reports. **Instrument Grid** contributes compact resource
plots, rate groups and counter rows to monitoring. The three influences share
one typography, palette, control system and navigation; they are not separate
page themes.

The creative work is in composition and behavior: the primary signal gets the
largest region; metadata becomes a compact toolbar; source observations sit
beside their interpretation; long technical explanations have named disclosures.
There are no decorative glows, shader backgrounds, ambient animations or giant
score rings.

### Color roles

| Role | Dark | Light |
|---|---|---|
| Canvas | `#101418` | `#F4F7F8` |
| Surface | `#181E24` | `#FFFFFF` |
| Raised / selected neutral | `#202830` | `#EDF2F4` |
| Primary text | `#E9EFF2` | `#17232D` |
| Supporting text | `#A9B6BF` | `#52636F` |
| Border | `#35414B` | `#C4D0D6` |
| Teal action / focus / selected signal | `#62D5C4` | `#076E64` |
| Teal-button text | `#102823` | `#FFFFFF` |
| Second series / interpretation rule | `#91BAFF` | `#245DA7` |
| Warning | `#E6B66A` | `#855400` |
| Error / Stop emphasis | `#FF959E` | `#AB3041` |

The original light-teal proposal was darkened after a contrast check on a tinted
surface. Teal is reserved for an action, active selection or the selected signal.
Warnings use amber with a text label; errors use red with a text label. Series
use explicit legends and line styles. Neither a warning nor a diagnosis is
inferred from a resource's accent color. Saved graph images retain their original
colors and pixels; do not apply CSS inversion to historical report artifacts.

### Typography, spacing and shape

- Use the existing **system sans stack explicitly**, without an undeclared Inter
  dependency or remote font. Body and controls: 14px/1.55; supporting labels:
  12px minimum; section titles: 17px; page titles: 28px desktop / 25px mobile;
  primary readings: 28–30px desktop / 25–27px mobile.
- Use tabular numerals for measurements. Use system monospace only for stable IDs,
  timestamps and raw evidence. Sentence case replaces repeated uppercase eyebrows.
- Use 4/8/12/16/24/32px spacing. Panel insets: 20px desktop, 16px mobile. Reading
  sections have consistent boundaries rather than equal-size decorative boxes.
- Radius: 6px controls, 8px panels, 4px compact labels. Shadows are restricted to
  transient dialogs. Resting panels use borders, not layered shadows.
- Controls are 40px high on desktop and at least 44px on touch layouts. Help glyphs
  stay visually small within a properly sized hit area. Focus rings are visible
  over every surface.

### Shell and responsive behavior

Desktop: a 208px rail, a 56px header, and 28px main insets. The main workbench has
a flexible chart region and an approximately 278px inspector. At intermediate
widths the inspector becomes an explicit dialog rather than squeezing the plot.

At 850px and below the rail is replaced by a compact menu trigger. The main
workspace begins approximately 84px from the top in the approval document,
including its 28px review-only label. Production has no review label, giving a
56px header before main content, instead of the former 286px mobile navigation.
All eight page names and Session history remain discoverable.

The mobile menu and inspector use labelled dialogs: focus enters the dialog,
Tab stays inside, Escape closes it, and focus returns to the trigger. Main
navigation closes the menu and focuses the new page heading/content. An inspector
never obscures Stop without an explicit user action. Table overflow stays inside
labelled, keyboard-focusable scroll regions; the first identifying column should
remain visible where practical. Graph tick density adapts to available width.

## Page-wise improvement and preservation plan

| Page | Final composition and meaningful interaction | Existing behavior that must survive |
|---|---|---|
| **Home** | Replace the dominant ring with a compact Resource headroom summary and a factor disclosure. A four-reading strip leads into a host CPU signal, current captures and recent activity. Phone readings form a two-by-two group. Refresh stays read-only. | Formula, numeric score, weights, thresholds, freshness gates, all mounted-volume checks, personalization, transient snapshots, recent session/finding/report links and no automatic persistent capture. The numeric score remains available with its factors. |
| **Application Monitoring** | Keep process/PID/state/window/Stop in a compact toolbar. Collapse target and sampling settings while recording, with clear access to the full form. One primary CPU plot, smaller RSS/thread plots and a selected-sample inspector replace equal-weight chart cards. Pause view freezes following, not collection. | Search/refresh/select, PID/create-time identity, interval bounds, explicit Start/Stop, raw sample access, sessions/history/pagination, stream retry, 300-sample live window and all persistent records. Active target cannot silently change. |
| **System & Network** | Instrument-style resource strip, CPU/RAM plots, grouped network and disk rates, then expandable per-core, counters and storage. Keep download/upload and read/write separately labelled even when grouped. | Independent host capture, six rate/resource series, per-core values, RAM details, all network/disk counters, totals, coverage, source limits, discovered volumes, history and separate Stop/reporting. No invented process-level network attribution. |
| **Analytics** | Move mode/capture/window/rerun controls into a scope bar. Put the selected historical signal first, with observed/moving-mean controls and contextual statistics in an inspector. Put full statistics, counters and editable thresholds below. | Completed-session selection, process/system scope, original timestamp/units, mean/time mean/P95/min/max/change/growth/missing data, downsample notices, rerun semantics, raw threshold JSON and every original validation. |
| **Anomalies** | A compact searchable/filterable finding list sits beside evidence for the selected row. Severity, method and time precede free-text interpretation. Baseline setup is a named advanced disclosure, not an equal-weight primary task. | Existing severity/search filters, result pagination, original threshold/method explanations, normal-baseline selection/confirmation, minimum-sample checks, separate models, explicit training and access to zero-finding states. Zero findings do not establish a healthy system. |
| **AI Investigation** | Trace Ledger sequence: scope → measured evidence → qualified interpretation → proposals/verification. Compact evidence-support bars include factors and caps; hypotheses retain uncertainty and contradictory evidence. Workload context and authorized sources remain accessible in a disclosure. Side contents navigation becomes wrapped jump links on mobile. | Model/configuration state, explicit quota-bearing Start, complete/anomaly scope, workload-context limits, tool records, raw evidence, progress/events, failed/incomplete/queued history, existing bounded tool permissions, approval/rejection/expiry and verification results. No automatic provider call from navigation. |
| **Reports** | A single page title, compact selection/export/version bar, then six readable narrative chapters. Replace large unavailable score cards with one clearly labelled assessment status; show actual scores and factors when saved. Keep contents navigation and version history accessible. | Automatic progress after Stop, statuses/retries, mode/session selection, original six-section content, all hypotheses and diagnostics, immutable older PDF/CSV/PNG artifacts, exact saved version IDs and explicit regeneration without new Gemini requests. Summary is progressive disclosure, never deletion of evidence. |
| **Settings** | Group Appearance, Dashboard, Capabilities and Data/setup with consistent section navigation. Theme controls have a clear selected state. Operational availability uses a status label plus source explanation. | Dark/light/system, device-local greeting, motion preference, OS reduced motion, read-only configuration refresh, model and tool bounds, scanner/source aliases, reporting availability and existing backend-only credential setup. No credential form in the browser. |

The existing `AppShell`, `Sidebar`, `MetricChart`, `HistoryChart`, `HomeVisuals`,
`HelpTip`, `EvidenceScoreCard`, `InvestigationIntelligence`, `ReportDocument` and
`ReportProgress` remain the starting points. Refine shared primitives before
touching page-specific composition. Keep current hooks, clients and types;
avoid a parallel component architecture or rewritten application state.

## Chart and inspector contract

1. Preserve actual timestamps and units. Process CPU may exceed 100%; host CPU and
   RAM remain bounded. Missing samples stay gaps, never zero, and separate units
   are not normalized into an unexplained wave.
2. Use linear CPU/rate lines and a step line for integer thread counts. Keep
   animation disabled on incoming data. The prototype illustrates geometry;
   production continues to use the installed Recharts components.
3. Live plots should use actual elapsed-time positions rather than categorical
   time strings. A selected timestamp and its inspector values must identify the
   same recorded sample. Selection remains stable as new samples arrive, with an
   explicit return-to-latest action.
4. Coordinate inspection only between series in the same capture/time context.
   Do not imply that a Home transient snapshot and a saved process capture are
   the same data source. Use separate scope labels and missing-data states.
5. Preserve Latest 60/300 controls and describe approximate duration only when
   the interval supports it. An optional saved-window brush must operate on
   already-loaded recorded data; it does not create a new time-query API.
6. Existing sample tables remain the accessible numeric alternative. Add keyboard
   selection or a named Inspect sample control; hover is never the only route.
7. Markers must say whether they cover the current result page. A full event
   overlay requires a separately reviewed bounded fetching plan; do not imply
   pagination has been removed.
8. Keep report downloads immutable. Optional interactive on-screen views may
   inspect existing recorded JSON, but must not recompute or replace original
   saved graphs or report conclusions.

## Meaningful motion

Use 120–160ms opacity/transform changes for menus, inspector entry, selected rows
and disclosures. Brief pressed/focus feedback confirms an action. Avoid chart
redraw animation, scroll reveals, automatic carousels, skeleton theatrics and
animated score counters that suggest a measurement changed when it did not.

Pause view is explicitly distinct from Stop. During production capture, paused
following leaves sampling, persistence and stream reception intact. A bounded
visible window still applies. The prototype toggles the label only and makes no
collection claim.

Stageshow is **not proposed as a dependency**. Its one-action/clear-payoff and
compact-layout principles inform contextual hints. An optional future “Select →
Record → Review” guide would be user-invoked, dismissible and lazy-loaded, with a
static reduced-motion alternative. It is not required for this refinement and
must never activate a real capture, investigation or approval.

## Audit issue resolution map

| M7.5.1 finding | Finalized design / M7.5.3 change | Required verification |
|---|---|---|
| Unavailable `role=meter` missing `aria-valuenow` | Render labelled text/status while unknown. Add numeric meter semantics only for actual numeric readings. Never substitute zero. Apply to Home and bounded metric gauges. | Initial load, stale/offline and missing counters; axe plus screen-reader spot check. |
| Oversized mobile navigation | 56px compact header with all pages in an accessible menu. | 320/390/768px; menu focus trap, Escape, focus return, active-page label and keyboard navigation. |
| 7–11px text / 22px help targets | Minimum 12px supporting text, 14px controls/body, 44px touch targets; shared scale and spacing. | Both themes, 200% zoom, labels at 320px, touch target and spacing review. |
| Decorative purple/glow/card repetition | Graphite/chalk, restrained semantic teal, flat sections, one consistent radius/border system. | All eight pages side by side; hover/selected/error/disabled/focus states in both themes. |
| Score meaning and visual dominance | Compact Resource headroom with factors; evidence support scores use a different labelled context and retain methodology. | Same numeric outputs for identical input; missing remains missing; no probability/root-cause implication. |
| Disconnected charts and sample controls | Shared capture context, actual time scale, selected-sample inspector, step threads, explicit pause-following and truthful marker scope. | Irregular intervals/gaps, process CPU above 100%, nulls, keyboard sample access, new samples during selection and resume. |
| Implicit font dependency and hardcoded color drift | Explicit system stack; shared semantic tokens mapped into existing Tailwind/Recharts usage. Do not mechanically replace legitimate token definitions or compatibility mappings. | No font network requests; token/contrast review, zero page-specific brand-color exceptions without reason. |
| Repetitive prose / weak empty states | Concise operational instruction plus named detail disclosures; actionable unavailable/empty/loading/error states. | Existing exact data/diagnostic content still reachable; no evidence removed, no false confirmation. |
| Table discoverability and long mobile flows | Visible overflow cue, labelled focusable scroll containers and progressive disclosure. | No persistent document overflow; table content remains complete and reachable by keyboard/touch. |
| Resize overflow readings | Keep chart containers `min-width:0`, adapt ticks and stack small plots below narrow widths. The audit's earlier persistent-overflow claim was withdrawn after settling. | Measure after layout settles at 320/390/768/1024/1440px; test resize while streaming. |

These are **proposed production resolutions**, not claims that production defects
have already been fixed. The approval document demonstrates their visual intent.

## Optional 21st.dev candidates — maximum two

No specific catalog item was verified, retrieved or installed. Search remains
blocked here by the previously observed missing CLI authentication. These are
precise metadata searches to run locally, not instructions to fetch component
code before approval:

**1. Searchable process combobox**

```sh
npx -y @21st-dev/cli search "accessible searchable combobox long process list keyboard navigation" --type c --free --limit 5 --json
```

Potential value: an operator can find a process without scrolling a long native
list, while retaining PID/create-time identity. Acceptance: visible label, proper
combobox/listbox semantics, Arrow/Enter/Escape behavior, empty/no-match/loading
states, large-list performance, theme tokens and no undocumented remote assets.
Fallback: refine the existing search input and native select. No adoption is
needed if they meet the usability requirements.

**2. Accessible responsive sheet/dialog**

```sh
npx -y @21st-dev/cli search "accessible responsive side sheet dialog focus trap escape restore focus" --type c --free --limit 5 --json
```

Potential value: one accessible primitive for the mobile menu and evidence
inspector. Acceptance: labelled dialog, focus containment/return, Escape,
background inertness, scroll handling, reduced motion and sensible 320px geometry.
Fallback: React state with the browser's native `dialog`, as demonstrated by this
approval document. Prefer that over a heavy animation or component stack.

Searches are metadata operations. Do not run `get`, `add`, registry-code retrieval,
hosted `generate` or `iterate` for this milestone. Compare candidate previews and
dependencies first if local search becomes available. If the two existing-control
fallbacks pass review, **skip both component fetches**.

## Dependencies, portability and performance

**Proposed dependency changes: none.** Keep React, TypeScript, Tailwind, Recharts,
Axios and Lucide. No component framework, animation engine, font package, 21st
runtime SDK or Stageshow runtime is needed. Any later candidate that introduces
dependencies must be justified and reviewed before adoption; this design does
not approve such an addition.

The existing package/lockfile, `npm ci`, build/dev/preview commands, backend
installation, environment setup, REST/WebSocket endpoints, storage, AI/ML and
report generation workflows remain unchanged. Development-time design tools
never enter the user flow. No end user needs a new account, key or design service.
There are no machine-specific paths or external image/font/CDN dependencies in
the portable concept.

Retain bounded sample windows, stable component keys and mounted active capture
views. Do not reset a session or websocket to switch theme, open an inspector or
change pages. Gate optional onboarding behind explicit use. Avoid per-sample
layout animation and a second chart library. The existing approximately 827kB
minified / 246kB gzip bundle is a comparison point, not a performance claim.
M7.5.3 should not increase it without a concrete measured reason. Measure update
cost at the supported sampling intervals and compare with the same baseline.

## Verification and approval boundary

The approval document is checked with Playwright screenshots in both themes,
layout measurements at five widths, axe A/AA checks and targeted menu/dialog,
theme, disclosure and missing-data interactions. The 21st CLI's local review of
the document returned no errors, warnings or suggestions. These checks apply to
the **concept document**, not the unchanged production frontend. Automated
checks are not a complete accessibility or performance certification.

For M7.5.3, after approval: refine shared tokens/type/shell first, then monitoring
and inspectors, then the narrative pages and Settings. Carry over existing tests
and add focused regression coverage only where behavior changes. Run frontend
lint/unit tests/build, the existing backend and browser regression suites as
appropriate, plus dark/light/mobile/keyboard/reduced-motion visual checks.
Verify retained capture across navigation/theme, current-vs-saved data, all
report versions/downloads and explicit investigation/approval boundaries.

Taste and the available 21st design/exploration/review skills inform the plan;
their marketing-site photography, full-screen section and effect requirements
are not applied to an operational monitoring workspace. The user-approved
Playwright workflow is used instead of Taste's failing launcher. No component
fetch or hosted AI call was used. No current live comparison with Linear,
Raycast, Vercel or Grafana is claimed; the previously documented network limits
remain. Their principles are reinterpreted around AppMonitor's existing data.

**Approval request:** approve the finalized combined direction, page plan,
zero-dependency baseline and optional-component policy. Until that approval,
M7.5.3 production changes do not proceed.
