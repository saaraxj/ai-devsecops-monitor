# M7.5.3 — Spectrum Console production refinement

The user-approved Spectrum Console identity is implemented on `feature/frontend-refinement-m7-5`, based on `origin/main` at `034a572`. Main remains unchanged. The PR is intended to remain unmerged for local testing.

## Production design

All eight pages share local Space Grotesk display typography, rich layered surfaces, violet/cyan/teal/emerald semantic colours, selective gradients and glows, visible keyboard focus, and matching dark/light themes. Texture is confined to the Home headroom panel. Short transitions respect both system and in-app reduced-motion preferences; chart signals do not animate through invented samples.

| Page | Production improvements |
| --- | --- |
| Home | Varied twelve-column resource bento; headroom radial; CPU sparkline; proportionate segmented RAM meter; selected-volume storage radial; paired network signals; actual active captures and historical activity. Mobile retains paired resource cards. |
| Application Monitoring | Dominant selectable CPU/memory/thread chart, compact companion plots, linked timestamp tooltips, pointer and keyboard sample inspection, optional dashed five-sample mean, and a separate Pause view control. Capture setup folds while recording; Stop stays visible. |
| System & Network | Instrument grid with dominant CPU/RAM plots, compact network/disk charts, real per-core meters and original counters/capacity history. |
| Analytics | Selected-metric mean/P95/peak readings lead into the historical signal explorer; full statistics, thresholds, overlays and counter evidence remain available. |
| Anomalies | Severity distribution derived from loaded findings, interactive severity cards, search/filter controls, evidence/threshold disclosures and the existing explicit baseline-training workflow. Counts describe the loaded result page. |
| AI Investigation | Labelled evidence path; saved score radials; wider hypothesis presentation; distinct observations, source evidence, uncertainty and recommendations; original workload context, bounded tools, approval/expiry/rejection and verification. |
| Reports | Traceable report chapters, semantic metric/evidence cards, themed reading surfaces and original saved graph artifacts. PDF, CSV, version history and regeneration remain intact. |
| Settings | Rich theme miniatures, animation preference, existing personalization editor, and visually distinct AI/report capability panels. |

Compact navigation uses a native modal with focus containment, Escape dismissal, focus return and all eight destinations. Scrollable data tables have explicit keyboard focus. Shared primitives remain in use; the existing capture hooks, API clients, persistence, architecture and installation/start commands are retained.

## Data contract

- Dials, segments, severity shares, charts and readings use actual API measurements or saved backend assessments. No concept fixtures were copied into production.
- Existing Home score weights, freshness checks and storage selection rules are preserved. Unknown values show unavailable states rather than numeric zero or invalid ARIA meters.
- Process CPU can exceed 100%. Integer thread readings use a stepped plot. Missing measurements retain gaps and charts use actual timestamp spacing.
- The optional live-chart mean is explicitly a mean of up to five measured samples in the visible window, excluding missing values and retaining their gaps. Historical time-weighted analytics remain unchanged.
- Pause view freezes only the visible sample array; capture, stream ingestion and database recording continue. The inspector presents original sample values without count-up animation.
- Investigation score factors and caveats are retained. Scores are not probabilities of a cause. The evidence path describes provenance and human authority, not simulated progress.
- Original report graphs and PDF/CSV versions remain immutable. Saved chart images retain their original rendering rather than being recoloured into different evidence.

## Validation

Validation uses the existing Python Playwright + installed Chromium workflow, not Taste's Chromium launcher. The environment's reserved port 8000 is untouched; temporary test configurations use isolated databases and alternate loopback ports. These are development verification details, not new installation steps.

- Backend: **302 regression tests passed**.
- Frontend: **90 tests passed**, including view freezing/resumption and unavailable data.
- TypeScript/Vite production build and ESLint passed.
- Browser: **19 core + 2 agent + 2 integrated workflow tests passed**. Coverage includes real process/system captures, concurrent navigation/theme changes, ML training and evaluation, bounded tools, approve/reject, report generation, PDF/CSV downloads, pointer/keyboard inspection and mobile navigation.
- Screenshot review covers all eight actual production pages in both themes at desktop and mobile sizes. Settled layouts are checked at 320, 390, 768, 1024 and 1440 pixels. Accessibility review uses axe WCAG 2 A/AA, 2.1 AA and 2.2 AA rules on desktop and mobile.

The primary screenshot set uses the normal backend with real captured measurements and saved reports. Gemini is unconfigured in this environment, so the production Investigation screenshot truthfully shows that unavailable state. Existing agent/integration suites inject a local test reasoning provider while exercising real measurements, tool execution, saved scores and approval/report services; those results do not represent a hosted Gemini response. No hosted AI calls are made for validation.

[Actual production screenshots](design/m7-5-3/production/README.md) include desktop/mobile contact sheets in both themes and supplemental saved-evidence workspace views. The full-page PNG review bundle is attached to the implementation chat. Final validation records 80 settled layouts, 32 primary axe audits and four supplemental saved-investigation audits, with no reported overflow or rule violations.

## Runtime cost and design tools

No package or lockfile changes. No new accounts, API keys, remote assets, animation engines or runtime design services. The existing optional backend Gemini configuration is unchanged.

One self-hosted variable font is bundled: Space Grotesk Latin, **22,288 bytes**, with its SIL Open Font License. Production output is approximately **837 kB JS / 249 kB gzip** and **76 kB CSS / 16 kB gzip**. The previous build was approximately 827 kB JS / 246 kB gzip. Vite's existing large-chunk advisory remains; this work does not claim a runtime monitoring-overhead benchmark. Rendering remains bounded by the existing sample windows, and visual effects use static CSS or short event-driven transitions.

Taste's composition, hierarchy, typography, effect budget and browser-review principles were applied to this operational UI. The user-approved Spectrum Console palette overrides generic minimal/monochrome defaults. Available 21st design/build/review guidance was used; `.21st` records the approved project context. Offline deterministic review reports no errors or warnings; its hardcoded-colour suggestions concern declared theme tokens, original chart colour mappings and theme previews. They do not justify removing the approved palette.

21st catalog search still requires authentication in this environment. No catalog component code, component fetch or hosted AI generation was requested or consumed. Design tooling is development-only.
