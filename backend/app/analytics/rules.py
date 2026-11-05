from collections import deque
from statistics import median

from pydantic import BaseModel, ConfigDict, Field

from app.analytics.statistics import number


class RuleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    cpu_high_percent: float = Field(85, gt=0, le=10000)
    cpu_jump_percent: float = Field(40, gt=0, le=10000)
    cpu_sustained_seconds: float = Field(5, ge=0.2, le=3600)
    memory_growth_bytes_per_second: float = Field(64 * 1024**2, gt=0)
    memory_sustained_seconds: float = Field(10, ge=0.2, le=3600)
    memory_net_growth_bytes: float = Field(32 * 1024**2, gt=0)
    thread_change_count: int = Field(10, ge=1)
    bandwidth_bytes_per_second: float = Field(10 * 1024**2, gt=0)
    disk_bytes_per_second: float = Field(50 * 1024**2, gt=0)
    rate_sustained_seconds: float = Field(1, ge=0, le=3600)
    baseline_multiplier: float = Field(3, ge=1, le=100)
    baseline_window_seconds: float = Field(5, ge=0.2, le=3600)
    network_error_increase: int = Field(1, ge=1)


def episodes(rows, flags, gap, duration=0, previous_start=False):
    group = []
    for index, flagged in enumerate(flags):
        if group and (
            not flagged
            or rows[index]["_time"] - rows[index - 1]["_time"] > gap
            or rows[index]["_time"] <= rows[index - 1]["_time"]
        ):
            yield from eligible(rows, group, duration, previous_start)
            group = []
        if flagged:
            group.append(index)
    yield from eligible(rows, group, duration, previous_start)


def eligible(rows, group, duration, previous_start):
    if group:
        start = max(0, group[0] - 1) if previous_start else group[0]
        if rows[group[-1]]["_time"] - rows[start]["_time"] >= duration:
            yield start, group[-1]


def event(
    rows, start, end, kind, fields, severity, evidence, explanation, method="Rule-Based", score=None
):
    return {
        "timestamp": rows[start]["timestamp"],
        "ended_at": rows[end]["timestamp"],
        "kind": kind,
        "metrics": fields,
        "severity": severity,
        "method": method,
        "explanation": explanation,
        "ml_score": score,
        "evidence": {
            **evidence,
            "duration_seconds": rows[end]["_time"] - rows[start]["_time"],
            "sample_ids": [rows[index]["id"] for index in range(start, min(end + 1, start + 20))],
            "sample_count": end - start + 1,
            "observed": {
                field: [number(rows[index].get(field)) for index in sorted({start, end})]
                for field in fields
            },
        },
    }


def detect(rows, mode, interval, config: RuleConfig):
    result = []
    gap = interval * 3

    def record(flags, kind, fields, severity, evidence, message, duration=0, previous_start=False):
        for start, end in episodes(rows, flags, gap, duration, previous_start):
            result.append(event(rows, start, end, kind, fields, severity, evidence, message))

    cpu = [number(row.get("cpu_percent")) for row in rows]
    high = [value is not None and value >= config.cpu_high_percent for value in cpu]
    record(
        high,
        "sustained_cpu",
        ["cpu_percent"],
        "High",
        {"threshold": config.cpu_high_percent, "minimum_seconds": config.cpu_sustained_seconds},
        "CPU remained above the configured threshold.",
        config.cpu_sustained_seconds,
    )
    for anomaly in result:
        if anomaly["evidence"]["duration_seconds"] >= 2 * config.cpu_sustained_seconds:
            anomaly["severity"] = "Critical"
    baselines = preceding_baselines(rows, "cpu_percent", config.baseline_window_seconds, gap)
    jumps = [
        value is not None and baseline is not None and value - baseline >= config.cpu_jump_percent
        for value, baseline in zip(cpu, baselines, strict=True)
    ]
    record(
        jumps,
        "cpu_spike",
        ["cpu_percent"],
        "Medium",
        {
            "jump_threshold": config.cpu_jump_percent,
            "baseline_window_seconds": config.baseline_window_seconds,
            "baseline_method": "preceding observed median (at least 3 samples)",
        },
        "CPU rose above its preceding baseline; a spike alone does not establish a cause.",
    )
    for finding in result:
        if finding["kind"] == "cpu_spike":
            start = next(
                i for i, row in enumerate(rows) if row["timestamp"] == finding["timestamp"]
            )
            finding["evidence"]["baseline_at_start"] = baselines[start]
    memory = "rss_bytes" if mode == "process" else "ram_used_bytes"
    growth, thread_changes, error_changes = [], [], []
    for index, row in enumerate(rows):
        previous = rows[index - 1] if index else {}
        dt = row["_time"] - previous.get("_time", row["_time"])
        before, after = number(previous.get(memory)), number(row.get(memory))
        growth.append(
            (after - before) / dt
            if before is not None and after is not None and 0 < dt <= gap
            else None
        )
        a, b = number(previous.get("threads")), number(row.get("threads"))
        thread_changes.append(
            abs(b - a) if a is not None and b is not None and 0 < dt <= gap else None
        )
        current_net = row.get("session_deltas", {}).get("network", {})
        previous_net = previous.get("session_deltas", {}).get("network", {})
        differences = [
            (number(current_net.get(key)), number(previous_net.get(key)))
            for key in ("errin", "errout", "dropin", "dropout")
        ]
        error_changes.append(
            sum(a - b for a, b in differences if a is not None and b is not None and a >= b)
            if index and 0 < dt <= gap
            else 0
        )
    record(
        [v is not None and v >= config.memory_growth_bytes_per_second for v in growth],
        "rapid_memory_growth",
        [memory],
        "Medium",
        {"bytes_per_second_threshold": config.memory_growth_bytes_per_second},
        "Memory grew rapidly; this observation alone does not diagnose a memory leak.",
        previous_start=True,
    )
    for start, end in episodes(
        rows, [v is not None and v > 0 for v in growth], gap, config.memory_sustained_seconds, True
    ):
        net = rows[end][memory] - rows[start][memory]
        if net >= config.memory_net_growth_bytes:
            result.append(
                event(
                    rows,
                    start,
                    end,
                    "sustained_memory_growth",
                    [memory],
                    "High",
                    {
                        "net_growth_bytes": net,
                        "threshold": config.memory_net_growth_bytes,
                        "minimum_seconds": config.memory_sustained_seconds,
                    },
                    "Memory increased throughout the window; this is not a confirmed leak.",
                )
            )
    if mode == "process":
        record(
            [v is not None and v >= config.thread_change_count for v in thread_changes],
            "thread_change",
            ["threads"],
            "Low",
            {"absolute_change_threshold": config.thread_change_count},
            "Thread count changed by at least the configured absolute amount.",
            previous_start=True,
        )
    else:
        record(
            [v >= config.network_error_increase for v in error_changes],
            "network_errors",
            ["network_errin", "network_errout", "network_dropin", "network_dropout"],
            "Medium",
            {"counter_increase_threshold": config.network_error_increase},
            "Known session error/drop counters increased; raw resets are not counted as errors.",
        )
        for field in (
            "upload_bytes_per_second",
            "download_bytes_per_second",
            "disk_read_bytes_per_second",
            "disk_write_bytes_per_second",
        ):
            threshold = (
                config.bandwidth_bytes_per_second
                if field.startswith(("upload", "download"))
                else config.disk_bytes_per_second
            )
            baselines = preceding_baselines(rows, field, config.baseline_window_seconds, gap)
            flags = [
                number(row.get(field)) is not None
                and row[field] >= threshold
                and (baseline is None or row[field] >= baseline * config.baseline_multiplier)
                for row, baseline in zip(rows, baselines, strict=True)
            ]
            prior_count = len(result)
            record(
                flags,
                "bandwidth_spike" if field.startswith(("upload", "download")) else "disk_activity",
                [field],
                "Medium",
                {
                    "absolute_bytes_per_second_threshold": threshold,
                    "baseline_multiplier": config.baseline_multiplier,
                    "minimum_seconds": config.rate_sustained_seconds,
                },
                "Transfer rate exceeded its absolute threshold and available preceding baseline.",
                config.rate_sustained_seconds,
            )
            by_timestamp = {
                row["timestamp"]: baseline for row, baseline in zip(rows, baselines, strict=True)
            }
            for finding in result[prior_count:]:
                finding["evidence"]["baseline_at_start"] = by_timestamp[finding["timestamp"]]
    return result


def preceding_baselines(rows, field, window, gap):
    recent = deque()
    result = []
    previous = None
    for row in rows:
        t = row["_time"]
        if previous is not None and (t <= previous or t - previous > gap):
            recent.clear()
        while recent and t - recent[0][0] > window:
            recent.popleft()
        result.append(median(value for _, value in recent) if len(recent) >= 3 else None)
        value = number(row.get(field))
        if value is None:
            recent.clear()
        else:
            recent.append((t, value))
        previous = t
    return result
