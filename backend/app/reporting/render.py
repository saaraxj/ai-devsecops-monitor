"""Headless PDF/PNG layout of a deterministic, redacted report document."""

import io
import threading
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
    Image,
    KeepTogether,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
)

from app.reporting.data import csv_bytes
from app.reporting.presentation import build_presentation, label, number, scope_text

RENDER_LOCK = threading.Lock()
INK, MUTED, TEAL = "#172e42", "#526779", "#087f80"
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


def charts(snapshot):
    result = []
    summary = snapshot["summary"]
    series = summary.get("series") or []
    gap = snapshot["session"]["sample_interval_seconds"] * 3
    for field, statistics in (summary.get("metrics") or {}).items():
        if not series or not statistics.get("count"):
            continue
        figure = Figure(figsize=(9, 2.6), constrained_layout=True)
        axis = figure.subplots()
        divisor, unit = chart_scale(field, statistics.get("max"))
        times, values = [], []
        previous = None
        for row in series:
            time = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            if (
                previous
                and (time - previous).total_seconds() > gap
                and not summary.get("series_downsampled")
            ):
                times.append(previous + (time - previous) / 2)
                values.append(float("nan"))
            times.append(time)
            values.append(row[field] / divisor if number(row.get(field)) else float("nan"))
            previous = time
        axis.plot(
            times,
            values,
            color=TEAL,
            linewidth=1.5,
            marker="." if len(times) < 8 else None,
            markersize=5,
        )
        for finding in snapshot["anomalies"]["items"]:
            if field in finding.get("metrics", []):
                time = datetime.fromisoformat(finding["timestamp"].replace("Z", "+00:00"))
                axis.axvline(time, color="#b14c3e", alpha=0.7, linestyle="--", linewidth=0.9)
        axis.set(title=label(field), ylabel=unit, xlabel="Recorded capture time · UTC")
        axis.title.set_fontsize(11)
        axis.title.set_fontweight("bold")
        axis.text(
            1,
            1.02,
            scope_text(snapshot["mode"], field),
            transform=axis.transAxes,
            ha="right",
            color=MUTED,
            fontsize=7,
        )
        axis.tick_params(labelsize=8, colors=MUTED)
        axis.xaxis.set_major_locator(MaxNLocator(5))
        span = (times[-1] - times[0]).total_seconds()
        if span < 3:
            axis.xaxis.set_major_formatter(
                FuncFormatter(
                    lambda value, _position: num2date(value, tz=UTC).strftime("%H:%M:%S.%f")[:-3]
                )
            )
        else:
            pattern = "%d %b\n%H:%M" if span >= 86400 else "%H:%M:%S"
            axis.xaxis.set_major_formatter(DateFormatter(pattern, tz=UTC))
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
    return result


def pdf_bytes(snapshot, figures):
    document = snapshot.get("presentation") or build_presentation(snapshot)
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
        "ReportTableTitle", parent=styles["subheading"], keepWithNext=False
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
        if value["title"].startswith("Statistics and trends"):
            widths = [216, 75, 75, 75, 75]
        if value["title"] == "Last observed storage":
            widths = [180, 84, 84, 84, 84]
        items = [[text(value, "tablehead") for value in columns]]
        items.extend([[text(value, "table") for value in row] for row in value["rows"]])
        grid = LongTable(items, colWidths=widths, repeatRows=1, hAlign="LEFT", splitInRow=1)
        grid.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f3f3")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#bed6d8")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
        return [CondPageBreak(100), text(value["title"], "tabletitle"), grid, Spacer(1, 9)]

    def cards(values):
        cells = []
        for value in values:
            cells.append(
                [
                    text(value["label"], "small"),
                    text(value["value"], "kpi"),
                    text(value["detail"] + " [" + value["reference"] + "]", "small"),
                ]
            )
        if len(cells) % 3:
            cells += [""] * (3 - len(cells) % 3)
        rows = [cells[index : index + 3] for index in range(0, len(cells), 3)]
        grid = Table(rows, colWidths=[172] * 3, hAlign="LEFT")
        grid.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef6f6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#d5e6e7")),
                ("INNERGRID", (0, 0), (-1, -1), 4, colors.white),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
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
        body.append(CondPageBreak(160 if part["tables"] else 85))
        body.append(text(f"{part['number']:02}  {part['title']}", "heading"))
        if part["cards"]:
            body.extend([cards(part["cards"]), Spacer(1, 10)])
        body.extend(text(value) for value in part["paragraphs"])
        for value in part["tables"]:
            body.extend(table(value))
        for graph in part["graphs"]:
            if graph["name"] not in pictures:
                continue
            block = [
                text(graph["title"] + " [" + graph["reference"] + "]", "subheading"),
                Image(io.BytesIO(pictures[graph["name"]]), width=WIDTH, height=149),
                text(graph["caption"], "small"),
                Spacer(1, 6),
            ]
            body.append(KeepTogether(block))
        if part["number"] == 4 and not part["graphs"]:
            body.append(text("No numeric samples are available for graphs."))
        for item in part["items"]:
            title = item["title"] + (f" · {item['badge']}" if item.get("badge") else "")
            title += " [" + item["reference"] + "]" if item.get("reference") else ""
            body.append(text(title, "subheading"))
            body.append(text(item["text"]))
            if item.get("detail"):
                body.append(text(item["detail"], "small"))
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
        figures = charts(snapshot)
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
