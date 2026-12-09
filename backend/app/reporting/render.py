"""Headless PDF/PNG layout of a deterministic, redacted report document."""

import io
import threading
from bisect import bisect_right
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from matplotlib import get_data_path, rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import DateFormatter, num2date
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Flowable,
    Image,
    KeepTogether,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
)

from app.analytics.statistics import prepare
from app.reporting.data import csv_bytes
from app.reporting.presentation import build_presentation, label, number, scope_text
from app.reporting.timeline import bands, timeline

RENDER_LOCK = threading.Lock()
INK, MUTED, TEAL = "#202338", "#606981", "#6842cb"
WIDTH = 516


def chart_scale(key, maximum):
    if "bytes" not in key:
        return 1, "%" if "percent" in key else "Threads" if key == "threads" else "Count"
    divisor, unit = 1, "B"
    for candidate in ("KiB", "MiB", "GiB", "TiB"):
        if not number(maximum) or abs(maximum / divisor) < 1024:
            break
        divisor *= 1024
        unit = candidate
    return divisor, unit + ("/s" if key.endswith("per_second") else "")


def time_formatter(span):
    if span < 3:
        return FuncFormatter(
            lambda value, _position: num2date(value, tz=UTC).strftime("%H:%M:%S.%f")[:-3]
        )
    return DateFormatter("%d %b\n%H:%M" if span >= 86400 else "%H:%M:%S", tz=UTC)


def charts(snapshot, records=None):
    result = []
    summary = snapshot["summary"]
    series = summary.get("series") or []
    gap = snapshot["session"]["sample_interval_seconds"] * 3
    original = (
        prepare(records, snapshot["mode"], gap)
        if records and summary.get("series_downsampled")
        else []
    )
    real_gap_ends = [
        b["_time"]
        for a, b in zip(original, original[1:], strict=False)
        if b["_time"] - a["_time"] > gap
    ]

    def points(field, divisor):
        times, values = [], []
        missing_times = [r["_time"] for r in original if not number(r.get(field))]
        previous = None
        for row in series:
            time = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            if previous and (
                ((time - previous).total_seconds() > gap and not summary.get("series_downsampled"))
                or bisect_right(real_gap_ends, time.timestamp())
                > bisect_right(real_gap_ends, previous.timestamp())
                or bisect_right(missing_times, time.timestamp())
                > bisect_right(missing_times, previous.timestamp())
            ):
                times.append(previous + (time - previous) / 2)
                values.append(float("nan"))
            times.append(time)
            values.append(row[field] / divisor if number(row.get(field)) else float("nan"))
            previous = time
        return times, values

    for field, statistics in (summary.get("metrics") or {}).items():
        if not series or not statistics.get("count"):
            continue
        figure = Figure(figsize=(9, 2.6), constrained_layout=True)
        axis = figure.subplots()
        divisor, unit = chart_scale(field, statistics.get("max"))
        times, values = points(field, divisor)
        axis.plot(
            times,
            values,
            color=TEAL,
            linewidth=1.5,
            marker="." if len(times) < 8 else None,
            markersize=5,
        )
        bands(axis, snapshot, field)
        axis.set(title=label(field), ylabel=unit, xlabel="Recorded capture time · UTC")
        axis.title.set_fontsize(13)
        axis.title.set_fontweight("bold")
        axis.text(
            1,
            1.02,
            scope_text(snapshot["mode"], field),
            transform=axis.transAxes,
            ha="right",
            color=MUTED,
            fontsize=9,
        )
        axis.tick_params(labelsize=10, colors=MUTED)
        axis.xaxis.set_major_locator(MaxNLocator(5))
        span = (times[-1] - times[0]).total_seconds()
        axis.xaxis.set_major_formatter(time_formatter(span))
        valid = [value for value in values if number(value)]
        if valid and min(valid) >= 0 and axis.get_ylim()[0] < 0:
            axis.set_ylim(bottom=0)
        axis.yaxis.set_major_locator(MaxNLocator(5, integer=field == "threads"))
        axis.grid(axis="y", color="#e2e8ee", linewidth=0.7)
        axis.spines[["top", "right"]].set_visible(False)
        output = io.BytesIO()
        FigureCanvasAgg(figure).print_png(output)
        result.append((field, output.getvalue()))
        figure.clear()
    # Additional compact figures; retain the original individual PNG downloads.
    metrics = summary.get("metrics") or {}
    memory = "rss_bytes" if snapshot["mode"] == "process" else "ram_used_bytes"
    combinations = {
        "resource_summary": ["cpu_percent", memory],
        "network_rates": ["upload_bytes_per_second", "download_bytes_per_second"],
        "process_io_rates": ["io_read_bytes_per_second", "io_write_bytes_per_second"],
        "disk_rates": ["disk_read_bytes_per_second", "disk_write_bytes_per_second"],
    }
    for name, fields in combinations.items():
        fields = [f for f in fields if series and metrics.get(f, {}).get("count")]
        if not fields:
            continue
        resource = name == "resource_summary"
        figure = Figure(
            figsize=(9, 3.7 if resource and len(fields) > 1 else 2.6), constrained_layout=True
        )
        axes = list(figure.subplots(len(fields) if resource else 1, 1, squeeze=False).flat)
        maximum = max(metrics[f].get("max") or 0 for f in fields)
        for index, field in enumerate(fields):
            axis = axes[index] if resource else axes[0]
            divisor, unit = chart_scale(field, metrics[field].get("max") if resource else maximum)
            times, values = points(field, divisor)
            axis.plot(
                times,
                values,
                label=label(field),
                color=[TEAL, "#23847d"][index],
                linewidth=1.6,
                marker="." if len(times) < 8 else None,
            )
            bands(axis, snapshot, field)
            axis.set_ylabel(unit, fontsize=10)
            axis.xaxis.set_major_locator(MaxNLocator(5))
            span = (times[-1] - times[0]).total_seconds()
            axis.xaxis.set_major_formatter(time_formatter(span))
            axis.tick_params(labelsize=10, colors=MUTED)
            axis.yaxis.set_major_locator(MaxNLocator(4))
            axis.grid(axis="y", color="#e2e8ee", linewidth=0.7)
            axis.spines[["top", "right"]].set_visible(False)
            axis.legend(
                loc="lower left",
                bbox_to_anchor=(0, 1.01),
                ncol=2,
                fontsize=9,
                frameon=False,
                borderaxespad=0,
            )
        for axis in axes:
            axis.relim()
            axis.autoscale_view()
            axis.set_ylim(bottom=0)
        axes[-1].set_xlabel("Recorded capture time · UTC", fontsize=10)
        output = io.BytesIO()
        FigureCanvasAgg(figure).print_png(output)
        result.append((name, output.getvalue()))
        figure.clear()
    events = timeline(snapshot)
    if events is not None:
        result.append(("event_timeline", events))
    return result


class ScoreGauge(Flowable):
    """A saved score in text and ink; null is visibly unavailable, never zero."""

    def __init__(self, value):
        super().__init__()
        self.value, self.width, self.height = value, 145, 40

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(colors.HexColor(INK))
        canvas.setFont("ReportSansBold", 18 if self.value is not None else 11)
        canvas.drawString(
            0, 20, f"{self.value:g} / 100" if self.value is not None else "Not available"
        )
        canvas.setFillColor(colors.HexColor("#e5e0f3"))
        canvas.roundRect(0, 5, 145, 4, 2, stroke=0, fill=1)
        if self.value is not None and self.value > 0:
            canvas.setFillColor(colors.HexColor(TEAL))
            canvas.roundRect(
                0, 5, 145 * self.value / 100, 4, min(2, 145 * self.value / 200), stroke=0, fill=1
            )


def pdf_bytes(snapshot, figures):
    document = snapshot.get("presentation") or build_presentation(snapshot)
    compact = document.get("schema_version", 0) >= 4
    output = io.BytesIO()
    if "ReportSans" not in pdfmetrics.getRegisteredFontNames():
        fonts = Path(get_data_path()) / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("ReportSans", str(fonts / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("ReportSansBold", str(fonts / "DejaVuSans-Bold.ttf")))
    styles = {
        "body": ParagraphStyle(
            "ReportBody",
            fontName="ReportSans",
            fontSize=9,
            leading=13.2,
            textColor=colors.HexColor(INK),
            spaceAfter=7,
        ),
        "small": ParagraphStyle(
            "ReportSmall",
            fontName="ReportSans",
            fontSize=7.8,
            leading=10.5,
            textColor=colors.HexColor(MUTED),
            spaceAfter=5,
        ),
        "table": ParagraphStyle(
            "ReportTable",
            fontName="ReportSans",
            fontSize=7.5,
            leading=10.3,
            textColor=colors.HexColor(INK),
            spaceAfter=0,
        ),
        "tablehead": ParagraphStyle(
            "ReportTableHead",
            fontName="ReportSansBold",
            fontSize=7.6,
            leading=10,
            textColor=colors.HexColor(INK),
        ),
        "heading": ParagraphStyle(
            "ReportHeading",
            fontName="ReportSansBold",
            fontSize=15,
            leading=20,
            textColor=colors.HexColor(TEAL),
            spaceBefore=15,
            spaceAfter=9,
            keepWithNext=True,
        ),
        "subheading": ParagraphStyle(
            "ReportSubheading",
            fontName="ReportSansBold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor(INK),
            spaceBefore=7,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "title": ParagraphStyle(
            "ReportTitle",
            fontName="ReportSansBold",
            fontSize=25,
            leading=31,
            textColor=colors.HexColor(INK),
            spaceAfter=10,
        ),
        "brand": ParagraphStyle(
            "ReportBrand",
            fontName="ReportSansBold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor(TEAL),
            spaceAfter=8,
        ),
        "kpi": ParagraphStyle(
            "ReportKpi",
            fontName="ReportSansBold",
            fontSize=17,
            leading=24,
            textColor=colors.HexColor(INK),
            spaceAfter=5,
        ),
    }

    styles["tabletitle"] = ParagraphStyle(
        "ReportTableTitle", parent=styles["subheading"], keepWithNext=compact
    )

    def text(value, style="body"):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])

    def table(value):
        if not value["rows"]:
            return []
        columns = value["columns"]
        count = len(columns)
        widths = {
            2: [155, 361],
            3: [40, 140, 336],
            4: [32, 125, 70, 289],
            5: [180, 84, 84, 84, 84],
            6: [156, 72, 72, 72, 72, 72],
        }.get(count, [WIDTH / count] * count)
        if value["title"] == "Root cause comparison":
            widths = [36, 190, 58, 78, 154]
        if value["title"] == "Detector comparison · included events":
            widths = [140, 50, 326]
        if value["title"].startswith("Original baseline feature deviations"):
            widths = [172, 86, 86, 86, 86]
        if value["title"] in {
            "Saved score methodology and factors",
            "Saved intelligence fact index",
            "Diagnostic audit",
            "Withheld claims · audit only, excluded from findings",
        }:
            widths = [105, 105, 306]
        if value["title"].startswith("Statistics and trends"):
            widths = [216, 75, 75, 75, 75]
        if value["title"] == "Last observed storage":
            widths = [180, 84, 84, 84, 84]
        if compact:
            widths = {
                "Saved hypotheses": [170, 95, 120, 131],
                "Evidence at a glance": [40, 476],
                "Prioritized actions": [53, 112, 145, 143, 63],
                "Consolidated findings": [156, 57, 43, 170, 90],
                "Leading baseline deviations": [162, 90, 90, 84, 90],
                "Essential statistics": [176, 85, 85, 85, 85],
                "Diagnostic coverage": [137, 78, 301],
                "Confidence methodology summary": [155, 361],
                "Evidence reference key": [40, 476],
            }.get(value["title"], widths)
        items = [[text(value, "tablehead") for value in columns]]
        items.extend([[text(value, "table") for value in row] for row in value["rows"]])
        if compact and value["title"] == "Prioritized actions":
            for index, row in enumerate(value["rows"], 1):
                priority = str(row[0]).split(" · ")[-1]
                tone = {"high": "#a13755", "medium": "#885a16", "low": "#256d62"}.get(
                    priority, MUTED
                )
                items[index][0] = Paragraph(
                    escape(str(row[0])),
                    ParagraphStyle(
                        "PriorityCell", parent=styles["table"], textColor=colors.HexColor(tone)
                    ),
                )
        grid = LongTable(items, colWidths=widths, repeatRows=1, hAlign="LEFT", splitInRow=1)
        grid.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#efebf9")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#d8d0ec")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4 if compact else 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 if compact else 6),
            ]
        )
        return [
            CondPageBreak(65 if compact else 100),
            text(value["title"], "tabletitle"),
            *([text(value["note"], "small")] if value.get("note") else []),
            grid,
            Spacer(1, 9),
        ]

    def cards(values):
        cells = []
        for value in values:
            cells.append(
                [
                    text(value["label"], "small"),
                    text(value["value"], "kpi"),
                    text(
                        value["detail"]
                        + (" [" + value["reference"] + "]" if value.get("reference") else ""),
                        "small",
                    ),
                ]
            )
        if len(cells) % 3:
            cells += [""] * (3 - len(cells) % 3)
        rows = [cells[index : index + 3] for index in range(0, len(cells), 3)]
        grid = Table(rows, colWidths=[172] * 3, hAlign="LEFT")
        grid.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f0fa")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#dfd8ef")),
                ("INNERGRID", (0, 0), (-1, -1), 4, colors.white),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
        return grid

    def score_cards(values):
        cells = [
            [text(v["label"], "tablehead") for v in values],
            [ScoreGauge(v["value"]) for v in values],
            [text(v["detail"], "small") for v in values],
        ]
        grid = Table(cells, colWidths=[172] * len(values), hAlign="LEFT")
        grid.setStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f0fa")),
                ("INNERGRID", (0, 0), (-1, -1), 5, colors.white),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
            ]
        )
        return grid

    body = [
        text("APPMONITOR AI / SESSION REPORT", "brand"),
        text(document["title"], "title"),
        text(document["subtitle"]),
        text("Generated " + document["generated_at"] + " · Saved evidence", "small"),
        Spacer(1, 5),
    ]
    pictures = dict(figures)
    for part in document["sections"]:
        body.append(CondPageBreak(65 if compact else 160 if part["tables"] else 85))
        body.append(text(f"{part['number']:02}  {part['title']}", "heading"))
        if part.get("scores"):
            body.extend([score_cards(part["scores"]), Spacer(1, 10)])
        if part["cards"]:
            body.extend([cards(part["cards"]), Spacer(1, 10)])
        body.extend(text(value) for value in part["paragraphs"])
        for value in part["tables"]:
            body.extend(table(value))
        for graph in part["graphs"]:
            if graph["name"] not in pictures:
                continue
            picture = Image(io.BytesIO(pictures[graph["name"]]))
            picture.drawWidth = WIDTH
            picture.drawHeight = WIDTH * picture.imageHeight / picture.imageWidth
            block = [
                text(graph["title"] + " [" + graph["reference"] + "]", "subheading"),
                picture,
                text(graph["caption"], "small"),
                Spacer(1, 6),
            ]
            body.append(KeepTogether(block))
        if (
            part["title"]
            in {
                "Performance Trends and Anomaly Timeline",
                "Performance & Event Timeline",
                "Performance Analysis with Graphs",
            }
            and not part["graphs"]
        ):
            body.append(text("No numeric samples are available for graphs."))
        for item in part["items"]:
            item_start = len(body)
            title = item["title"] + (f" · {item['badge']}" if item.get("badge") else "")
            title += " [" + item["reference"] + "]" if item.get("reference") else ""
            if item.get("priority"):
                tone = {"high": "#a13755", "medium": "#885a16", "low": "#256d62"}.get(
                    item["priority"], MUTED
                )
                body.append(CondPageBreak(80))
                badge_style = ParagraphStyle(
                    "Priority", parent=styles["subheading"], textColor=colors.HexColor(tone)
                )
                body.append(Paragraph(escape(title), badge_style))
            else:
                body.append(text(title, "subheading"))
            body.append(text(item["text"]))
            if item.get("detail"):
                body.append(text(item["detail"], "small"))
            for key, heading in (
                ("reasoning", "Reasoning"),
                ("expected_benefit", "Expected benefit"),
                ("impact", "Potential impact"),
            ):
                if item.get(key):
                    body.append(text(heading + ": " + str(item[key])))
            for key, heading in (
                ("supporting", "Supporting evidence"),
                ("contradictory", "Contradictory evidence"),
            ):
                values = item.get(key) or []
                if values:
                    body.append(text(heading, "subheading"))
                    body.extend(
                        text(v["text"] + " [" + v["reference"] + "]", "small") for v in values
                    )
                elif item.get("kind") == "ai_hypothesis":
                    body.append(
                        text(heading + ": not cited; absence is not confirmation.", "small")
                    )
            for key, heading in (
                ("uncertainties", "Uncertainty"),
                ("verification_steps", "Verification"),
            ):
                for value in item.get(key) or []:
                    body.append(text(heading + ": " + str(value), "small"))
            if item.get("significance"):
                body.append(text("Why it matters: " + item["significance"]))
            if item.get("evidence"):
                body.extend(
                    table(
                        {
                            "title": "Measured evidence",
                            "columns": ["Measurement", "Recorded value"],
                            "rows": item["evidence"],
                        }
                    )
                )
            # Keep ordinary findings together; oversized findings may still split.
            block = body[item_start:]
            if not compact:
                body[item_start:] = [KeepTogether(block)]

    def chrome(canvas, page):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#cddce2"))
        canvas.line(48, 756, 564, 756)
        canvas.setFont("ReportSans", 7)
        canvas.setFillColor(colors.HexColor(MUTED))
        mode_label = "Application" if snapshot["mode"] == "process" else "System & network"
        canvas.drawString(48, 765, "AppMonitor AI  |  " + mode_label)
        canvas.drawRightString(564, 765, "Performance & investigation")
        canvas.line(48, 34, 564, 34)
        canvas.drawString(48, 22, "Recorded evidence · AI hypotheses are unverified · UTC")
        canvas.drawRightString(564, 22, f"Page {page.page}")
        canvas.restoreState()

    SimpleDocTemplate(
        output,
        pagesize=(612, 792),
        rightMargin=48,
        leftMargin=48,
        topMargin=49,
        bottomMargin=48,
        title="AppMonitor AI Performance Report",
        author="AppMonitor AI",
    ).build(body, onFirstPage=chrome, onLaterPages=chrome)
    return output.getvalue()


def render(snapshot, records):
    with RENDER_LOCK, rc_context({"text.usetex": False, "font.family": "DejaVu Sans"}):
        figures = charts(snapshot, records)
        artifacts = [("figure", name, "image/png", content) for name, content in figures]
        try:
            csv = csv_bytes(records)
            artifacts.append(("csv", "metrics", "text/csv", csv))
        except ValueError:
            snapshot["limitations"].append(
                "Full CSV exceeds the 32 MiB export bound; use the paginated metrics API."
            )
        snapshot["presentation"] = build_presentation(snapshot)
        artifacts.append(("pdf", "report", "application/pdf", pdf_bytes(snapshot, figures)))
        if any(len(content) > 32 * 1024**2 for _, _, _, content in artifacts):
            raise ValueError("Artifact exceeds size limit")
        return artifacts
