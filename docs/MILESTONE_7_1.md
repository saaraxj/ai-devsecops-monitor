# Milestone 7.1 — UI/UX transformation

## Base and scope

Implemented on `feature/ui-ux-redesign-m7-1`, created from the latest fetched
`origin/main` at **191da94e65e21f8fb08c5308f1ec5efd099b368d** (merged M6).
The base was fetched and verified again before restoring preserved work. Reviewed
the permanent master specification, current README/implementation plan, M1–M4
implementations and validation records, `MILESTONE_5.md`, report presentation design,
`MILESTONE_6_VALIDATION.md`, the seven existing pages, shared stream hook, API clients
and all three browser suites.

Previously uncommitted UI work was preserved separately, reviewed against this
exact base, then reapplied on the feature branch. The backup and stash remain
available. All implementation commits target this feature branch; `main` is not
modified. Delivery uses an open pull request targeting `main`, without merging.

This milestone changes frontend presentation and interactions only. React,
TypeScript, Tailwind, Recharts, Lucide, the existing hooks/services and the report
document are retained. No dependencies were added. There are no backend, API,
database, ML, agent, report renderer/pipeline or master-specification changes.
The existing Application Monitoring view remains the entry page. M7.2's home
dashboard and M7.3's Simple/Advanced modes are not implemented.

## Design and navigation

- A semantic token system in `frontend/src/styles.css` supplies dark navy/charcoal
  surfaces, violet accents, restrained gradients, chart colours, borders, typography,
  spacing, cards, form controls, status badges and focus treatments. Light mode uses
  soft neutral surfaces and independently tuned text, chart and interaction colours.
  The header uses a translucent surface; technical evidence stays easy to read.
- One persistent `AppShell` supplies navigation, breadcrumbs, document titles, a
  theme control, one main landmark and a keyboard skip link. `PageLayout` allows
  pages to reuse that shell while remaining renderable/testable on their own.
- Sidebar groups, icons, current-page semantics and animated indicators cover all seven
  pages. Collapsing preserves accessible names and icon tooltips. The responsive
  mobile navigation retains every destination. History anchors follow the page.
  Navigation focuses the main content. Home navigation selects the existing
  process view without reloading the app.
- Theme preferences support **Light, Dark and System**, follow OS changes in
  System mode and synchronize across tabs. Settings and the header use the same
  preference store. A small pre-paint script restores the theme before React loads.
  Local storage failures fall back to working in-memory preferences.
- Browser preference keys are `appmonitor.theme` (`light`, `dark`, `system`),
  `appmonitor.motion` (`system`, `reduced`) and `appmonitor.sidebar`
  (`expanded`, `collapsed`). They contain UI preferences only.

## Existing pages and functional interactions

| Page | Changes |
|---|---|
| Application Monitoring | Clear target controls, search, loading/busy treatments, session/connection badges, interactive resource cards, sample details and improved history table. Process CPU remains unbounded and may exceed 100%. |
| System & Network Monitoring | Responsive metric grid with larger CPU/RAM cards, bounded 0–100% utilization gauges, per-core tiles/meters, expandable raw counters and measured session deltas, storage/history tables and explicit coverage notices. |
| Analytics | Signal explorer appears before the wide statistics table; readable metric choices, toggles for moving mean/anomaly markers, full-capture/latest-60 window controls, themed chart legends/tooltips, statistics help, and the original baseline training controls. |
| Anomalies | Severity badges, text and severity filters scoped explicitly to the current paginated result, filter counts, no-match state and expandable measured evidence. Detection thresholds, pagination and ML/rule semantics are preserved. |
| AI Investigation | Visible status, the latest four timeline events with expandable earlier history, source evidence, grouped observation/hypothesis/recommendation cards, emphasized human-approval panel, uncertainty, verification and history. All approval/expiry and tool-evidence controls are retained. |
| Reports | The existing ten-section document, contents navigation, KPI cards, evidence and version history follow the shared themes. PDF and CSV use prominent download controls. Generation, regeneration, original downloads and saved graph images use the existing APIs unchanged. |
| Settings | Working theme previews and animation preference alongside the existing read-only AI/report capability/configuration views, refresh/recovery and measurement scope. Backend credentials remain backend-only. |

`MetricChart` retains its existing input contract. Observed data uses a subtle
area fill with nulls left as gaps, not interpolation. Live windows select the latest
60 or 300 retained samples; expandable tables expose the latest ten visible values.
Missing, waiting and measured-zero states remain distinct. Gauges are reserved for
host CPU/RAM, never process CPU or transfer rates. History overlays and windows
change the view only, not stored statistics or analysis results.

Contextual help explains CPU scope, RSS, threads, transfer rates, statistics and
moving means. Tooltips work with hover, focus and touch/click, stay within the
viewport, dismiss with Escape and close on scrolling/resizing. Status labels always
include text; colour is supplementary. Wide technical tables scroll within their
panels. Original report figures retain their saved light canvas and exact source
artifacts; dashboard themes do not rewrite PDFs or images.

## Session continuity and motion

Application and system views remain mounted in `App` when hidden. The shared shell
and preference updates do not replace those components, reset session IDs, stop
captures, create new captures, or replace the stream hook. Backend sampling and
all existing replay/reconnection behavior are unchanged. Reload recovery still
uses the existing session-history View controls; no new automatic capture is added.

Number transitions take 220 ms, update only the displayed number, and cancel the
previous animation frame when the measured value changes or the component unmounts.
Recharts streaming animations remain disabled. CSS hover/page transitions are short;
active-page indicators animate once on selection, and only actual loading icons
rotate. Both the OS reduced-motion setting and the
persisted animation preference suppress motion. No animation library, synthetic
metric, invented health score, provider call or new background polling was added.

## Validation

Fresh checks were run after restoration and completion on the feature branch.
Executed locally on this Linux Cloud environment with Python 3.12.14, Node 24.22.1 and
system Chromium. Browser suites run sequentially on their configured local
8000/5173 test servers. `MPLCONFIGDIR=/tmp/appmonitor-mpl` selects a writable cache;
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium` uses the installed browser.
No production credentials or Gemini requests are needed by these tests.

| Command | Actual result |
|---|---|
| Frontend `npm run lint` | Passed, zero warnings |
| Frontend `npm test` | **46 passed** across 10 files; all 34 pre-existing cases preserved |
| Frontend `npm run build` | Passed TypeScript and Vite production build |
| Frontend `npm run test:e2e` | **14 passed**, 1.3 min: all 11 original cases plus 3 M7.1 cases |
| Frontend `npm run test:agent-e2e` | **2 passed**, 18.5 s |
| Frontend `npm run test:integration-e2e` | **2 passed**, 31.2 s |
| Backend `.venv/bin/python -m pytest -q` | **197 passed**, 50.42 s; backend source/tests unchanged |
| Root `git diff --check` | Passed |
| Diff against `origin/main` for backend, master spec and package/lock files | Empty |

Added coverage includes system theme updates, explicit preference persistence and
remount/reload, cross-tab synchronization, storage denial, reduced motion, sidebar
persistence and navigation, main focus/landmarks, metric-window selection, actual
sample details, null/zero/process-CPU semantics, help and overlay controls, Settings
preferences, expandable investigation history and anomaly filtering. The added
real-browser session test starts actual process and system captures concurrently,
changes pages/theme/sidebar, checks growing stored samples, reloads, reconnects to
the same captures and stops both explicitly.

The responsive sweep checks **all seven pages in both themes at 1440, 768, 390 and
320 px**, including no document-level horizontal overflow and current navigation.
Review captures wait for loaded analysis/reports and chart resizing.
Keyboard coverage checks active-page animation/reduced-motion behavior, the skip
link, content focus, OS theme changes and manual override persistence. Existing
suites exercise real monitoring, analytics,
normal-baseline training/held-out inference, disconnected/invalid API states,
reports/graphs, PDF/CSV downloads, immutable versions, provider-unavailable views,
actual source evidence, approval/rejection, verification and stored history.
Provider reasoning in the agent/integration fixtures is test-only; collectors,
SQLite, authorized tools, follow-up measurements and report generation remain real.

During validation, moving the chart exposed an existing broad text selector that
matched a hidden metric option before its table cell. Human-readable option labels
fixed the ambiguity without changing or weakening the original test. Visual review
also caught a help popup extending beneath the collapsed sidebar; viewport-bounded
positioning and explicit Escape dismissal corrected it. Existing functional
assertions remain intact. The visual pass also
corrected a global label rule overriding flex checkbox spacing. Fresh feature-branch
validation reruns all three complete browser suites, including report flows and the
three M7.1 browser cases.
Storage-denial coverage also checks quota-style write failures with readable storage.

Visual captures are generated by the new browser suite as
`frontend/test-results/m7-*.png`. Each Playwright suite clears that directory, so
this run also retained review captures under `/tmp/m7-feature-review/` (runtime
artifacts, not tracked source). Desktop/mobile dark/light views and real monitoring,
report and investigation captures were inspected. Standard foreground tokens meet
at least 4.5:1 against their intended surfaces; form boundaries and focus indicators
use stronger contrast. Keyboard, viewport and semantic assertions are automated;
this is not a claim of a complete assistive-technology audit.

## Remaining limits

- Vite retains the pre-existing advisory for the main JavaScript chunk over 500 kB.
  The redesign adds no runtime dependency and does not suppress the warning.
- Native Windows/manual assistive-technology acceptance and a new live Gemini run
  were not performed in this Linux environment. Existing test-only provider fixtures
  establish workflow behavior, not live provider/model availability.
- Historical live-chart display remains capped at 300 samples and report figures
  retain their original artifacts. These are existing data/display contracts.
