"""Bounded, headless reports. No client file paths, HTML or external resources."""

import io
import json
import threading
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from matplotlib import get_data_path, rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.reporting.data import csv_bytes

RENDER_LOCK = threading.Lock()


def measured(value):
    if value is None:
        return "Unavailable"
    if isinstance(value, float):
        return f"{value:,.3f}"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def counter_rows(value, prefix=""):
    result = []
    for key, item in value.items():
        name = f"{prefix}{key}"
        if isinstance(item, dict):
            result.extend(counter_rows(item, name + " / "))
        else:
            result.append((name, measured(item)))
    return result


def charts(snapshot):
    result = []
    summary = snapshot["summary"]
    series = summary.get("series", [])
    for field, statistics in summary.get("metrics", {}).items():
        if not series or not statistics["count"]:
            continue
        figure = Figure(figsize=(9, 2.8), constrained_layout=True)
        axis = figure.subplots()
        times = [datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")) for row in series]
        divisor = 1024**2 if statistics["unit"].startswith("bytes") else 1
        unit = statistics["unit"].replace("bytes", "MiB") if divisor != 1 else statistics["unit"]
        values = [
            row[field] / divisor if isinstance(row.get(field), (float, int)) else float("nan")
            for row in series
        ]
        axis.plot(
            times, values, color="#087f80", linewidth=1.3, marker="." if len(times) == 1 else None
        )
        for finding in snapshot["anomalies"]["items"]:
            if field in finding["metrics"]:
                time = datetime.fromisoformat(finding["timestamp"].replace("Z", "+00:00"))
                axis.axvline(time, color="#ba4435", alpha=0.6, linestyle="--", linewidth=0.8)
        axis.set(
            title=field.replace("_", " "),
            ylabel=f"{unit} / {statistics['scope']}",
            xlabel="UTC capture time",
        )
        axis.xaxis.set_major_formatter(DateFormatter("%H:%M:%S", tz=UTC))
        axis.grid(alpha=0.2)
        output = io.BytesIO()
        FigureCanvasAgg(figure).print_png(output)
        result.append((field, output.getvalue()))
        figure.clear()
    return result


def pdf_bytes(snapshot, figures):
    output = io.BytesIO()
    # Bundle a Unicode font from Matplotlib, never load a client-specified file.
    if "ReportSans" not in pdfmetrics.getRegisteredFontNames():
        fonts = Path(get_data_path()) / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("ReportSans", str(fonts / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("ReportSansBold", str(fonts / "DejaVuSans-Bold.ttf")))
    styles = getSampleStyleSheet()
    for name in ("BodyText", "Heading1", "Heading2", "Title"):
        style = styles[name]
        style.fontName = "ReportSansBold" if "Bold" in style.fontName else "ReportSans"
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 12
    styles["Heading1"].textColor = colors.HexColor("#087f80")
    body = []

    def text(value, style="BodyText"):
        return Paragraph(escape(measured(value)).replace("\n", "<br/>"), styles[style])

    def heading(value):
        body.extend([Spacer(1, 12), text(value, "Heading2"), Spacer(1, 5)])

    def paragraph(value):
        body.append(text(value))

    def table(headers, rows, widths=None):
        items = [[text(value) for value in headers]]
        items.extend([[text(value) for value in row] for row in rows])
        if len(items) == 1:
            paragraph("No recorded entries.")
            return
        grid = LongTable(items, colWidths=widths, repeatRows=1, hAlign="LEFT", splitInRow=1)
        grid.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f2f2")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d5dfe3")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
        body.append(grid)

    body.append(text("AppMonitor AI", "Title"))
    body.append(text("Performance & Investigation Report", "Heading1"))
    session, summary = snapshot["session"], snapshot["summary"]
    paragraph(f"{snapshot['mode'].upper()} monitoring | Generated {snapshot['generated_at']}")
    heading("Capture details")
    table(
        ["Field", "Recorded value"],
        [
            (key.replace("_", " "), value)
            for key, value in session.items()
            if key not in {"counter_totals", "counter_coverage"}
        ],
        [1.7 * inch, 5.2 * inch],
    )
    paragraph(
        f"Duration: {measured(summary.get('duration_seconds'))} seconds. "
        f"Samples: {summary.get('sample_count', 0)}. "
        f"Observed sample window: {measured(summary.get('observed_seconds'))} seconds."
    )
    paragraph(f"Sampling details: {measured(summary.get('sampling'))}")
    heading("Statistics and trends")
    table(
        ["Metric / scope / unit", "Mean", "Min", "Peak", "P95", "Change"],
        [
            (
                f"{name} / {stat['scope']} / {stat['unit']}",
                stat["mean"],
                stat["min"],
                stat["max"],
                stat["p95"],
                stat["net_change"],
            )
            for name, stat in summary.get("metrics", {}).items()
        ],
        [2.4 * inch, *([0.9 * inch] * 5)],
    )
    heading("Known counter deltas")
    table(
        ["Counter / scope", "Known change"],
        counter_rows(summary.get("counter_totals", {})),
        [4.5 * inch, 2.4 * inch],
    )
    heading("Last observed telemetry (not an interval average)")
    table(
        ["Metric", "Recorded value"], snapshot["latest_metrics"].items(), [3.4 * inch, 3.5 * inch]
    )
    if snapshot["storage"]:
        heading("Last observed storage")
        for volume in snapshot["storage"]:
            paragraph(measured(volume))
    heading("Data availability and limitations")
    for item in snapshot["limitations"]:
        paragraph(item)
    body.append(PageBreak())
    heading("Performance graphs")
    paragraph(
        "Dashed red lines mark the included anomalies relevant to each metric. "
        "Missing samples remain gaps. Graphs are distinct from cumulative counter deltas."
    )
    if not figures:
        paragraph("No numeric samples are available for graphs.")
    for _name, content in figures:
        body.append(Image(io.BytesIO(content), width=6.9 * inch, height=2.15 * inch))
    heading("Rule-based and Isolation Forest findings")
    paragraph(
        f"Analytics: {snapshot['analysis']['status']}. "
        f"ML status: {measured(snapshot['analysis'].get('ml_status'))}. "
        f"Included anomalies: {len(snapshot['anomalies']['items'])} / "
        f"{snapshot['anomalies']['total']}."
    )
    for finding in snapshot["anomalies"]["items"]:
        paragraph(
            f"{finding['severity']} | {finding['method']} | {finding['kind']} | "
            f"{finding['timestamp']} - {finding['ended_at']}"
        )
        paragraph(finding["explanation"])
        paragraph("Measured evidence: " + measured(finding["evidence"]))
    if not snapshot["anomalies"]["items"]:
        paragraph("No stored findings. This is not proof of problem-free operation.")
    ai = snapshot["investigation"]
    heading("AI investigation and supporting evidence")
    paragraph(
        f"Status at generation: {ai['status']}; investigation ID: {ai.get('id', 'unavailable')}"
    )
    if ai.get("reason"):
        paragraph(ai["reason"])
    conclusion = ai.get("conclusion", {})
    for key, label in [
        ("observations", "AI observations (evidence-linked interpretations)"),
        ("hypotheses", "Possible root causes (unverified hypotheses)"),
        ("recommendations", "Recommendations"),
    ]:
        heading(label)
        for item in conclusion.get(key, []):
            paragraph(item["text"])
            paragraph(
                f"Evidence: {', '.join(item['evidence_ids'])}. "
                f"AI confidence: {item.get('confidence', 'not provided')}"
            )
        if not conclusion.get(key):
            paragraph("No AI findings available in this section.")
    for item in conclusion.get("uncertainties", []):
        paragraph("AI uncertainty: " + item)
    heading("Diagnostic tool evidence and security observations")
    for tool in ai.get("tools", []):
        paragraph(f"{tool['id']} | {tool['name']} | {tool['status']}")
        result = tool.get("result", {})
        if tool["name"] == "run_security_scan":
            paragraph(
                f"Scanner: {result.get('scanner', 'unavailable')}; "
                f"findings: {result.get('finding_count', 'unavailable')}; "
                f"coverage: {measured(result.get('coverage'))}"
            )
            for finding in result.get("findings", []):
                paragraph(measured(finding))
        else:
            paragraph("Validated inputs: " + measured(tool.get("arguments", {})))
            evidence = measured(result)
            paragraph("Recorded result: " + evidence[:5000])
            if len(evidence) > 5000:
                paragraph(
                    "PDF evidence excerpt is limited to 5000 characters; the dashboard "
                    "preview retains the full bounded redacted tool record."
                )
    paragraph(
        "Static security findings do not establish performance causation or complete security."
    )
    heading("Approval and verification")
    paragraph(measured(ai.get("approval", "No proposed action/decision available.")))
    paragraph(measured(ai.get("verification", "No verification available.")))
    paragraph("Report generation never approves actions or implies successful remediation.")

    def footer(canvas, document):
        canvas.setFont("ReportSans", 8)
        canvas.setFillColor(colors.HexColor("#61707e"))
        canvas.drawString(40, 24, "AppMonitor AI | Stored evidence | UTC")
        canvas.drawRightString(570, 24, f"Page {document.page}")

    SimpleDocTemplate(
        output,
        pagesize=(612, 792),
        rightMargin=40,
        leftMargin=40,
        topMargin=38,
        bottomMargin=40,
        title="AppMonitor AI Performance Report",
        author="AppMonitor AI",
    ).build(body, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()


def render(snapshot, records):
    with RENDER_LOCK, rc_context({"text.usetex": False, "font.family": "DejaVu Sans"}):
        figures = charts(snapshot)
        artifacts = [("figure", name, "image/png", content) for name, content in figures]
        try:
            csv = csv_bytes(records)
            artifacts.append(("csv", "metrics", "text/csv", csv))
        except ValueError:
            snapshot["limitations"].append(
                "Full CSV exceeds the 32 MiB export bound; use the paginated metrics API."
            )
        artifacts.append(("pdf", "report", "application/pdf", pdf_bytes(snapshot, figures)))
        if any(len(content) > 32 * 1024**2 for _, _, _, content in artifacts):
            raise ValueError("Artifact exceeds size limit")
        return artifacts
