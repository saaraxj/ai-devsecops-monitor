"""Measured timeline annotations only; never classify workloads or score evidence."""

import io
from datetime import UTC, datetime

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import DateFormatter, num2date
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator

SEVERITY = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def date(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(UTC) if parsed.tzinfo else None
    except (ValueError, AttributeError, TypeError):
        return None


def phase_window(snapshot):
    ai = snapshot.get("investigation") or {}
    profile = (ai.get("conclusion", {}).get("intelligence") or {}).get("profile") or {}
    summary = snapshot["summary"]
    series = summary.get("series") or []
    session_id = ai.get("session_id") or ai.get("process_session_id") or ai.get("system_session_id")
    if (
        ai.get("mode") != snapshot["mode"]
        or session_id != snapshot["session"].get("id")
        or profile.get("sample_count", 0) < 9
        or profile.get("sample_count") != summary.get("sample_count")
        or profile.get("gap_count")
        or profile.get("invalid_timestamp_count")
        or not series
    ):
        return None
    start, stop = date(series[0]["timestamp"]), date(series[-1]["timestamp"])
    if not start or not stop or stop <= start:
        return None
    step = (stop - start) / 3
    return [
        ("Early third", start, start + step),
        ("Middle third", start + step, stop - step),
        ("Late third", stop - step, stop),
    ]


def bands(axis, snapshot, field):
    for finding in snapshot["anomalies"]["items"]:
        if field not in finding.get("metrics", []):
            continue
        start, stop = date(finding.get("timestamp")), date(finding.get("ended_at"))
        if start is None:
            continue
        axis.axvline(start, color="#a94b60", alpha=0.6, linestyle="--", linewidth=0.8)
        if stop is not None and stop > start:
            axis.axvspan(start, stop, color="#d26f84", alpha=0.12)


def timeline(snapshot):
    start, stop = (date(snapshot["session"].get(key)) for key in ("started_at", "stopped_at"))
    if (
        not start
        or not stop
        or stop < start
        or (not snapshot["summary"].get("series") and not snapshot["anomalies"]["items"])
    ):
        return None
    findings = list(enumerate(snapshot["anomalies"]["items"], 1))
    selected = sorted(
        findings, key=lambda pair: (SEVERITY.get(pair[1].get("severity"), 4), pair[0])
    )[:12]
    selected.sort(key=lambda pair: (pair[1]["timestamp"], pair[0]))
    figure = Figure(figsize=(9, max(2.3, 1.5 + 0.27 * len(selected))), constrained_layout=True)
    axis = figure.subplots()
    axis.plot([start, stop], [0, 0], linewidth=2, color="#8076a3")
    sample_times = [date(row.get("timestamp")) for row in snapshot["summary"].get("series") or []]
    sample_times = [t for t in sample_times if t is not None]
    axis.scatter(sample_times, [0] * len(sample_times), s=6, color="#6842cb", zorder=3)
    labels = ["Capture bounds / samples"]
    for index, (reference, finding) in enumerate(selected, 1):
        before, after = date(finding.get("timestamp")), date(finding.get("ended_at"))
        if before is None:
            continue
        after = after if after is not None and after >= before else before
        color = "#9f3555" if finding.get("severity") in ("High", "Critical") else "#8c691b"
        axis.plot([before, after], [index, index], color=color, linewidth=6, solid_capstyle="round")
        axis.scatter([before], [index], color=color, s=16, zorder=3)
        labels.append(f"A{reference} · {finding.get('severity', 'Not recorded')}")
    for index, (name, before, after) in enumerate(phase_window(snapshot) or []):
        axis.axvspan(
            before, after, color=["#ece8f7", "#e7f1f6", "#f3eaf5"][index], alpha=0.6, zorder=-1
        )
        axis.text(
            before + (after - before) / 2,
            1.02,
            name,
            transform=axis.get_xaxis_transform(),
            ha="center",
            fontsize=9,
            color="#59617a",
        )
    axis.set_yticks(range(len(labels)), labels, fontsize=10)
    axis.set_ylim(len(labels) - 0.3, -0.7)
    axis.set_xlabel("Recorded capture time · UTC", fontsize=10)
    axis.xaxis.set_major_locator(MaxNLocator(5))
    if (stop - start).total_seconds() < 3:
        axis.xaxis.set_major_formatter(
            FuncFormatter(lambda value, _: num2date(value, tz=UTC).strftime("%H:%M:%S.%f")[:-3])
        )
    else:
        axis.xaxis.set_major_formatter(
            DateFormatter(
                "%d %b\n%H:%M" if (stop - start).total_seconds() >= 86400 else "%H:%M:%S", tz=UTC
            )
        )
    axis.tick_params(axis="x", labelsize=10)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.grid(axis="x", color="#e4e3ed", linewidth=0.6)
    if not sample_times:
        axis.text(
            0.5, 0.9, "No stored measurements", transform=axis.transAxes, ha="center", fontsize=8
        )
    output = io.BytesIO()
    FigureCanvasAgg(figure).print_png(output)
    figure.clear()
    return output.getvalue()
