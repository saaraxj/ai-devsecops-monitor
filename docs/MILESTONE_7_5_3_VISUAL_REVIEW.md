# M7.5.3 — Spectrum Console visual review

**Status: Spectrum Console approved by the user and implemented across all eight production pages.**

See [production implementation and validation](MILESTONE_7_5_3_IMPLEMENTATION.md) for actual application screenshots and regression results. This document preserves the approved concept specification.

Continues on `feature/frontend-refinement-m7-5`, at baseline `034a572`.
During the original concept review, changes were confined to design documents
and approval assets; no production rollout had begun. Existing M7.5.2 artifacts
remain available as the earlier direction; the new visual proposal supersedes
their restrained visual treatment, while retaining their usability and
functionality-preservation requirements.

## Review scope

[Open the portable concept](design/m7-5-3/index.html). This revision covers **Home,
Application Monitoring and AI Investigation**, in dark/light and desktop/mobile
layouts. The review bundle includes twelve page screenshots and supplemental
navigation, inspector and unavailable-data states.

This is a labelled design fixture. Numbers, captures, findings and saved
assessments are example data; they are not measurements of the review machine
and are not generated AI results. Nothing in the preview can start a capture,
stop a real session, call a provider or execute an approval. The other five
navigation items explain that they are outside this review instead of implying
their production implementation changed.

To serve the concept from the repository root:

```sh
python -m http.server 5178 --bind 127.0.0.1 --directory docs/design/m7-5-3
```

Open `http://127.0.0.1:5178/`. Parameters: `?page=home&theme=dark`,
`?page=process&theme=light`, or `?page=investigation&theme=dark`.
Use `&state=unavailable` on Home or Investigation for the corresponding missing
data/configuration state. Choose another suitable local port if occupied. This
review command is not an additional application installation step.

## What changed beyond color

### Home — a resource bento

The old uniform reading strip and large chart are replaced with a varied
twelve-column composition: a prominent headroom panel, CPU sparkline, segmented
memory visualization, compact storage dial, paired network signals, active
captures and a contextual investigation entry point. Panels have different sizes
because their jobs differ. Headroom explains its meaning next to the radial
indicator and retains its factors. The mobile composition preserves paired
resource cards rather than turning every metric into a full-width tall panel.

### Application Monitoring — a live instrument

The primary plot becomes the visual anchor, with a cyan observed signal, subtle
area fill and a distinct dashed moving mean. CPU, memory and thread views share
one capture/time context. A bottom inspection strip links timestamp, CPU, RSS
and threads; pointer and keyboard selection update the same numeric record.
The metric summaries form a separate compact right column on desktop and a
paired group below the plot on mobile. Thread values use steps or integer bars,
not a smoothed invented curve.

Capture identity, sample window, Pause view and Stop remain close to the signal.
Pausing following is distinct from ending collection. Process identity and
sampling edits remain available in a disclosure without overwhelming the
recording workspace. Numerical samples and history remain accessible.

### AI Investigation — an evidence studio

The single long reading column becomes an evidence path plus an asymmetric
workspace. Observations, saved interpretation and human review form labelled
nodes; they describe provenance and review context, not simulated model activity.
A wider hypothesis panel keeps its uncertainty and contradiction visible.
Compact radial evidence scores sit alongside it, with their non-probability
meaning stated. Source facts and the explicit follow-up review occupy separate
panels. Original scope/context controls, tool records and history stay available.

The tool bar shows **4 of 8 allowed calls recorded** in the fixture. It is labelled
as limit use, not completion, success or time remaining. Human review remains
separate from whether a saved AI assessment finished.

## One cohesive, more expressive system

- **Dark:** ink canvas `#0B0D17`, layered surfaces `#141826` / `#1A2032`, clear
  text `#EEF1FF`. Violet `#BEAAFF`, cyan `#69DDEB`, teal `#6CDDC8` and emerald
  `#6FE4B3` distinguish brand, measured signals and evidence context.
- **Light:** pale mineral canvas `#F2F4FB`, white raised panels, text `#1C2440`.
  Darker violet `#6740B6`, cyan `#056F83`, teal `#067264` and emerald `#08744E`
  retain the same roles with readable contrast. This is a separate considered
  theme, not a simple inversion of the dark one.
- **Typography:** locally packaged Space Grotesk for branding, headings and
  numbers; system sans for operational text. Supporting labels are at least
  12px, controls/body approximately 13–14px, mobile touch controls 44px.
- **Brand:** a compact waveform symbol, a clear AppMonitor AI wordmark and an
  active-page treatment with restrained light. No stock assistant avatar or
  fictitious product logo is introduced.
- **Depth:** static directional gradients, modest shadows, a faint dot texture
  confined to the headroom visual and selective panel edges. Quiet surfaces
  preserve readable plots and evidence text. No animated background, particle
  system, WebGL scene or full-screen glass effect is needed.
- **Component character:** 10px controls, 17px panels, shared inset/spacing scales
  and consistent focus treatment. Resource families have recognizable colors;
  status always has a text label and never relies on color alone.

## Motion and interaction

The preview demonstrates 160–180ms hover/press feedback, a single 360ms panel-group
arrival, metric-tab changes, pointer/keyboard sample inspection, native dialogs,
theme switching and explicit source navigation. Reduced motion disables
transitions and entrance animations; information stays visible.

Capacity and limit bars have short CSS width transitions **when their actual
value changes**. Radial stroke changes are similarly bounded. There is no timer
that fills a progress bar to imply work. Selected chart values are not eased
through fabricated intermediate measurements. Production line updates should
remain unanimated; UI transitions must not repeat on every metric sample.

The preview uses no recurring animation loop, canvas or WebGL context. This is
a design-cost constraint, not a benchmark of production performance.

## Data and functionality contract for an approved implementation

Every production dial, sparkline, bar, statistic, score and plot must read actual
live snapshots or original stored records. No fixture or pseudo-random generator
from this review may enter `frontend/src`. Missing readings render as unavailable;
the unknown-state dial does not expose an invalid numeric meter or substitute zero.

Preserve the current headroom formula and all its freshness/volume checks; allow
process CPU above 100%; retain host/process scope distinctions, actual timestamp
spacing, null gaps, accessible numeric alternatives and truthful pagination.
Evidence-support scores, factors, caps and source validation come from saved
assessments. Saved report images and PDF/CSV versions remain immutable.

Keep existing capture hooks and session identity, streams/retries, Start/Stop,
sampling bounds, active capture across navigation/themes, analytics thresholds,
separate ML models, explicit training, workload context, provider configuration,
bounded investigations, approval/rejection/expiry, verification, report generation,
history and local preferences. The compact mobile menu, keyboard focus return,
source inspectors and minimum type/target sizes from M7.5.2 remain requirements.

The original concept review covered three pages. The user subsequently approved
Spectrum Console across all eight production pages, retaining this shared system
and the prior functionality contract.

## Dependencies and portability

**No package or lockfile change is proposed or made.** Production keeps React,
TypeScript, Tailwind and Recharts. Preview SVG geometry is an approval artifact,
not a proposed replacement chart library. Existing Lucide icons remain available
for production controls. No animation engine, component framework or runtime
design SDK is needed.

One local variable-font asset is proposed: **Space Grotesk Latin, 22,288 bytes**,
packaged with its SIL Open Font License. Source: the well-known npm registry,
`@fontsource-variable/space-grotesk` 5.3.1. The original copyright and license are
in `assets/SPACE-GROTESK-LICENSE.txt`. It is served from the same build as the UI
with `font-display: swap`; there is no Google Fonts/CDN call or manual end-user
installation. The system font fallback remains usable. Other scripts/character
sets use the existing system fallback unless separately justified.

All preview asset links are relative. There are no machine-specific paths or
external runtime service URLs in the preview. A future implementation should
reuse current code and measure the font/bundle/update cost against the baseline.

## Skills and reference access

Taste's product-specific composition, real rendered content, controlled effect
budget and screenshot review informed the work. The user's explicit request for
violet, multiple accents and selective gradients overrides Taste's default bans
on violet/gradient buttons and its single-accent rule. Marketing full-screen
section heights, forced photographs and mandatory shader effects are not applied
to an operational monitoring workspace.

The available 21st reference, exploration and review skills were read and applied.
Following rejection of the earlier direction, these free metadata searches were
attempted:

1. `performance monitoring bento dashboard radial metrics`
2. `interactive time series monitoring dashboard`
3. `AI investigation evidence confidence visualization`

All stopped at the CLI's existing **Not signed in** requirement. No catalog
component is represented as verified inspiration or adopted code. No component
code retrieval, hosted generation or paid iteration was used. The local 21st
review ran successfully: zero errors/warnings; three informational hardcoded-color
suggestions correspond to preview palette/brand definitions, not proven defects.

## Review evidence and approval boundary

The package includes twelve final screenshots: three pages × dark/light ×
1440px desktop/390px mobile. Checks also cover document width at 320, 390, 768,
1024 and 1440px; local font loading; absence of external requests; axe A/AA rules;
skip navigation; mobile-menu focus return; keyboard chart selection; linked
numeric inspector values; metric tabs; mean visibility; pause/resume following;
theme changes; missing score semantics; and unavailable AI configuration.

These checks validate the **approval document**, not unchanged production behavior
or a complete accessibility/performance certification. The twelve captured
states had no axe A/AA findings or persistent document overflow. The browser
reported no JavaScript page errors or external service requests. The checked
reduced-motion state had no running animations.

**Decision requested:** approve or adjust this more expressive direction on the
three preview pages. Production rollout across all eight pages waits for visual
approval.
