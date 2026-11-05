from collections import deque
from datetime import datetime
from math import isfinite

import numpy as np

PROCESS_METRICS = {
    "cpu_percent": ("% of one logical CPU", "process"),
    "rss_bytes": ("bytes", "process"),
    "threads": ("count", "process"),
    "io_read_bytes_per_second": ("bytes/s", "process I/O"),
    "io_write_bytes_per_second": ("bytes/s", "process I/O"),
}
SYSTEM_METRICS = {
    "cpu_percent": ("% of machine", "system"),
    "ram_used_bytes": ("bytes", "system"),
    "ram_percent": ("%", "system"),
    "upload_bytes_per_second": ("bytes/s", "system network"),
    "download_bytes_per_second": ("bytes/s", "system network"),
    "disk_read_bytes_per_second": ("bytes/s", "system disk"),
    "disk_write_bytes_per_second": ("bytes/s", "system disk"),
    "disk_busy_percent": ("% average device busy", "system disk"),
}


def seconds(timestamp: str) -> float:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp()


def number(value):
    return float(value) if isinstance(value, (int, float)) and isfinite(value) else None


def prepare(rows: list[dict], mode: str, gap: float) -> list[dict]:
    result = sorted(
        ({**row, "_time": seconds(row["timestamp"])} for row in rows),
        key=lambda row: (row["_time"], row["id"]),
    )
    if mode == "process":
        for index, row in enumerate(result):
            previous = result[index - 1] if index else None
            elapsed = row["_time"] - previous["_time"] if previous else 0
            row["_process_elapsed_seconds"] = elapsed if 0 < elapsed <= gap else None
            for field in ("io_read_bytes", "io_write_bytes"):
                before = number(previous.get(field)) if previous else None
                after = number(row.get(field))
                row[f"{field}_per_second"] = (
                    (after - before) / elapsed
                    if before is not None
                    and after is not None
                    and after >= before
                    and 0 < elapsed <= gap
                    else None
                )
    return result


def summarize(rows: list[dict], mode: str, session: dict, window: float = 5) -> dict:
    gap = session["sample_interval_seconds"] * 3
    metrics = PROCESS_METRICS if mode == "process" else SYSTEM_METRICS
    series = [{"id": row["id"], "timestamp": row["timestamp"]} for row in rows]
    summaries = {}
    for field, (unit, scope) in metrics.items():
        observations = [(row["_time"], number(row.get(field)), row["timestamp"]) for row in rows]
        valid = [(t, value, stamp) for t, value, stamp in observations if value is not None]
        values = np.array([item[1] for item in valid], dtype=float)
        area, coverage = 0.0, 0.0
        for before, after in zip(observations, observations[1:], strict=False):
            elapsed = after[0] - before[0]
            if before[1] is not None and after[1] is not None and 0 < elapsed <= gap:
                area += (before[1] + after[1]) / 2 * elapsed
                coverage += elapsed
        # Rate samples represent the preceding measured monotonic interval.
        if field.endswith("per_second"):
            intervals = [
                (
                    number(row.get(field)),
                    number(
                        row.get(
                            "elapsed_seconds" if mode == "system" else "_process_elapsed_seconds"
                        )
                    ),
                )
                for row in rows
            ]
            intervals = [
                (v, dt) for v, dt in intervals if v is not None and dt is not None and dt > 0
            ]
            coverage = sum(dt for _, dt in intervals)
            area = sum(v * dt for v, dt in intervals)
        slope = None
        if len(valid) > 1:
            x = np.array([item[0] - valid[0][0] for item in valid])
            denominator = float(np.sum((x - x.mean()) ** 2))
            if denominator:
                slope = float(np.sum((x - x.mean()) * (values - values.mean())) / denominator)
        peak = max(valid, key=lambda item: item[1]) if valid else None
        summaries[field] = {
            "unit": unit,
            "scope": scope,
            "count": len(valid),
            "missing": len(rows) - len(valid),
            "mean": float(values.mean()) if len(values) else None,
            "min": float(values.min()) if len(values) else None,
            "max": float(values.max()) if len(values) else None,
            "p95": float(np.percentile(values, 95)) if len(values) else None,
            "peak_at": peak[2] if peak else None,
            "time_weighted_mean": area / coverage if coverage else None,
            "covered_seconds": coverage,
            "net_change": valid[-1][1] - valid[0][1] if len(valid) > 1 else None,
            "growth_per_second": slope,
            "trend": "insufficient data"
            if slope is None
            else ("increasing" if slope > 1e-9 else "decreasing" if slope < -1e-9 else "stable"),
        }
        recent = deque()
        previous_time = None
        for index, (t, value, _) in enumerate(observations):
            if value is None or (
                previous_time is not None and (t <= previous_time or t - previous_time > gap)
            ):
                recent.clear()
            if value is not None:
                recent.append((t, value))
            while recent and t - recent[0][0] > window:
                recent.popleft()
            series[index][field] = value
            series[index][f"{field}_moving_average"] = (
                float(np.mean([item[1] for item in recent])) if recent else None
            )
            previous_time = t
    intervals = [
        after["_time"] - before["_time"] for before, after in zip(rows, rows[1:], strict=False)
    ]
    positive = [dt for dt in intervals if dt > 0]
    totals, caveats = {}, []
    if mode == "system":
        totals = session.get("counter_totals", {})
        caveats.extend(session.get("counter_coverage", []))
    else:
        for field in ("io_read_bytes", "io_write_bytes", "io_read_count", "io_write_count"):
            pairs = [
                (
                    number(before.get(field)),
                    number(after.get(field)),
                    after["_time"] - before["_time"],
                )
                for before, after in zip(rows, rows[1:], strict=False)
            ]
            known = [
                b - a
                for a, b, dt in pairs
                if a is not None and b is not None and b >= a and 0 < dt <= gap
            ]
            totals[field] = sum(known) if known else None
        caveats.append(
            "Process I/O deltas cover valid recorded intervals; Start baseline was not recorded."
        )
    if any(item["missing"] for item in summaries.values()):
        caveats.append(
            "Some metrics were unavailable; nulls are excluded, never replaced with zero."
        )
    if any(dt > gap or dt <= 0 for dt in intervals):
        caveats.append(
            "Gaps/duplicate timestamps reduce time coverage; sustained rules split at gaps."
        )
    indexes = (
        sorted(set(np.linspace(0, len(series) - 1, min(len(series), 1000), dtype=int)))
        if series
        else []
    )
    return {
        "mode": mode,
        "sample_count": len(rows),
        "duration_seconds": max(0, seconds(session["stopped_at"]) - seconds(session["started_at"])),
        "observed_seconds": rows[-1]["_time"] - rows[0]["_time"] if rows else 0,
        "sampling": {
            "configured_seconds": session["sample_interval_seconds"],
            "min_seconds": min(positive) if positive else None,
            "max_seconds": max(positive) if positive else None,
            "mean_seconds": float(np.mean(positive)) if positive else None,
            "gap_count": sum(dt > gap or dt <= 0 for dt in intervals),
        },
        "metrics": summaries,
        "counter_totals": totals,
        "caveats": caveats,
        "moving_window_seconds": window,
        "moving_average_method": "observed sample mean in time window; reset at gaps",
        "series": [series[index] for index in indexes],
        "series_downsampled": len(series) > 1000,
    }
