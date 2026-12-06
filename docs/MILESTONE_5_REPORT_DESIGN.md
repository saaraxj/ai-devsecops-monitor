# Milestone 5 — readable performance and investigation reports

## Reader journey

The report starts with a short, deterministic account of the capture, CPU/memory
measurements, recorded findings, AI availability and a proposed next investigation
step. It does not invent a health score, incident, root cause, severity or success.

1. **Executive Summary** — what was measured, major available findings, their
   significance and a next step grounded in the available evidence.
2. **Monitoring Overview** — target, mode, PID where applicable, start/end, duration,
   requested/observed sampling, sample count, gaps and collection outcome.
3. **Key Performance Indicators** — prominent CPU, memory, thread or system transfer
   indicators; scoped average/minimum/peak/P95/change tables and known counter deltas.
4. **Performance Analysis with Graphs** — titled plots with readable units, UTC axes,
   stored anomaly markers and a numerical interpretation for each available metric.
5. **Anomaly Detection Findings** — readable type, recorded detector severity, interval,
   duration, method, observed evidence and qualified practical significance.
6. **AI Root Cause Analysis** — saved observations distinguished from unverified
   hypotheses. Confidence is the model's stated assessment, not a probability.
7. **Security and Diagnostic Findings** — completed, unavailable, denied and failed
   checks remain distinct. Scanner findings retain their source severity/rule/location.
8. **Actionable Recommendations** — safe measurement-based investigation steps plus
   available validated AI recommendations. Suggestions are not executed changes.
9. **Verification, Uncertainty and Limitations** — evidence checks, human approval,
   uncertainty, source availability, sampling coverage and scope limits.
10. **Technical Appendix** — evidence index, internal metric names, audit values,
    source timestamps, model provenance, terminology and last-observed storage.
    Full redacted tool records and metadata are expandable in the dashboard.

RSS (physical application memory), P95 (95th percentile), Isolation Forest and
statistical outliers are explained. AI unavailability and absent ML baselines are
ordinary, readable states, not a blank page or a simulated conclusion.

## Implementation and numerical rules

backend/app/reporting/presentation.py is a pure formatter over a redacted saved
snapshot. It neither queries Gemini nor changes monitoring/analytics records.
render.py consumes the same structured document as ReportDocument.tsx.

Newly generated reports save presentation schema version 2 alongside their source
snapshot, then persist the PDF/CSV/PNG artifacts atomically through the existing M5
service. CSV retains its original raw measurement columns and numerical precision.
Six-significant-digit audit values keep appendix tables compact; the saved source
statistics and detailed dashboard evidence retain full precision.

Legacy preview responses add a derived presentation and legacy_layout=true without
writing it back to SQLite. Their original PDF, CSV and stored hashes remain
unchanged. The UI explains that Regenerate creates a new PDF version.

Formatting rules:

- Unavailable/null/non-finite values display as Not available; observed zero remains
  zero. Missing data is never substituted with a fabricated zero.
- Byte measurements use B/KiB/MiB/GiB/TiB (powers of 1,024); rates use /s. Counts,
  percentages and absolute percentage-point changes remain distinct.
- Application CPU is percent of one logical CPU and can exceed 100%. System CPU,
  RAM, network and disk describe the backend host. No process network attribution.
- Human dates display UTC explicitly; original unrounded timestamps remain in the
  appendix/source records. Duration and sampling values use practical precision.
- Average is the arithmetic mean of valid recorded samples; P95 describes this
  capture's distribution. Counter deltas are not averaged.
- Captions use stored mean, peak, peak timestamp, fitted trend, first/last change
  and valid/missing counts. They do not infer response times or causes.
- Graphs retain missing-value gaps and separate long gaps in non-downsampled series.
  Downsampled charts cannot resolve every short gap; full source records and M3
  sampling caveats remain authoritative. Rate tables/captions use full statistics.
- Nonnegative resource plots do not imply negative utilization through automatic
  axis padding. Short captures use millisecond tick labels where appropriate.
- ReportLab uses embedded fonts, bounded table widths, repeated table headers,
  cohesive chart/caption blocks, page headers and footers. Browser graphs reserve
  their aspect ratio and load as readers scroll.

## Evidence and safety

[S1] identifies the original capture. [M1] etc. identify stored metric summaries;
[A1] etc. identify persisted anomalies; [D1] etc. identify diagnostic tool records;
[I1] identifies the investigation. Referenced evidence outside the included tool
page is retained as [E1] etc. with its original identifier in the appendix. Short
references are report-local, not new evidence or global identifiers.

Known UUIDs in AI text can be displayed as their corresponding short reference.
The source claim and full identifiers remain in the saved investigation/detailed
evidence. Formatting preserves validated meaning; it does not reclassify claims
as observed facts. Detector/scanner severity is copied from its saved source.

Diagnostic summaries use actual returned status/counts and explicit availability;
completed execution is not a security guarantee. A scan is bounded to its authorized
snapshot; warnings alone do not establish exploitability or performance causation.
Readable error explanations do not bypass denials or expose credentials.
Raw JSON is confined to the dashboard's collapsed technical evidence panel.

There is no action execution or automatic approval in the presentation layer.
Verification describes saved data checks or explicitly approved follow-up readings;
it never implies successful remediation. Existing redaction, evidence validation,
job deduplication, immutable versioning, CSV exports and integrity checks remain.

## Generate real example PDFs on Windows

Use Python 3.12 and the development environment from the main README. From repository
root, PowerShell:

~~~powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.generate_report_examples --output-dir data/report-review
~~~

The utility creates a unique timestamped directory under data/report-review. It
collects four seconds of real psutil measurements from its own Python process and
the local host at a requested 0.2-second interval, then generates application.pdf,
system.pdf, raw CSVs, rendered PDF page PNGs, contact sheets and layout-review.json.
The manifest records actual sample counts, CPU averages, AI availability and text
bounds checks. review.db retains the example capture/report source locally.

No dummy monitoring data or simulated AI conclusions are inserted. New AI is
explicitly disabled in this utility regardless of inherited environment keys.
These are short demonstration captures, not a benchmark or proof of production
health. They include the real collector/server overhead of the example process.
Use --seconds 10 for a longer bounded example (allowed range 2–30 seconds).

~~~powershell
$review = Get-ChildItem data/report-review -Directory | Sort-Object Name -Descending | Select-Object -First 1
Invoke-Item (Join-Path $review.FullName "application.pdf")
Invoke-Item (Join-Path $review.FullName "system.pdf")
Get-Content (Join-Path $review.FullName "layout-review.json")
~~~

The rendering dependency pypdfium2 is development-only. Production PDF generation
continues to use ReportLab and Matplotlib; it does not require an external PDF tool.

For an existing historical session, open Reports, select it and Regenerate. Keep
the earlier version downloaded for comparison. Check its unchanged hash/download
after the new version is complete. The original session data is never overwritten.

## Validation and visual review

Run existing backend/frontend/browser commands in MILESTONE_5.md, plus:

~~~powershell
# From backend:
.\.venv\Scripts\python.exe -m ruff check scripts/generate_report_examples.py
.\.venv\Scripts\python.exe -m ruff format --check scripts/generate_report_examples.py
.\.venv\Scripts\python.exe -m pytest tests/test_report_presentation.py -q
~~~

The report-review CI job captures real application/system evidence, renders all PDF
pages with PDFium, verifies glyph bounds and uploads PDFs, CSVs, page PNGs, contact
sheets and the actual manifest as milestone-5-readable-reports (14-day retention).
Browser checks exercise the full document in both modes, collapsed raw evidence,
KPI labels, every graph's image loading and mobile overflow. Existing artifact/
persistence/regeneration/security/approval assertions remain intact.

The selected Cloud executor failed provisioning. Actual execution therefore uses
GitHub Actions. Generated application/system page images and contact sheets are
inspected for visual hierarchy, readable narrative, clipped content, blank space,
table widths and numeric wrapping. This is separate from automatic text/PDF bounds
checks. Native Windows visual verification and live Gemini requests are not implied.

Actual revised results: 182 backend tests on both Linux and Windows, 28 frontend
unit tests, 11 Chromium regression/report cases and 2 agent browser cases pass.
Lint, format, build, Bandit, dependency checks and npm audit pass. Real example
PDFs rasterize with zero text-bound violations; first pages and full contact sheets
are visually reviewed. See the PR and M5 validation record for current artifact links. No M6 changes or
merge into main are part of this work.
