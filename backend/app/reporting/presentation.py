"""Deterministic, read-only presentation of redacted M3/M4 evidence.

This module never calls a provider, assigns severity or changes measurements.
PDF and dashboard consume the same saved presentation document.
"""

from datetime import UTC, datetime
from math import isfinite

MISSING = "Not available"
LABELS = {
    "cpu_percent": "CPU usage",
    "rss_bytes": "Application memory (RSS)",
    "threads": "Thread count",
    "ram_used_bytes": "System memory in use",
    "ram_total_bytes": "Installed memory",
    "ram_available_bytes": "Available memory",
    "ram_percent": "System memory usage",
    "upload_bytes_per_second": "Network upload rate",
    "download_bytes_per_second": "Network download rate",
    "disk_read_bytes_per_second": "Disk read rate",
    "disk_write_bytes_per_second": "Disk write rate",
    "io_read_bytes_per_second": "Application I/O read rate",
    "io_write_bytes_per_second": "Application I/O write rate",
    "disk_busy_percent": "Disk activity",
}
ANOMALIES = {
    "sustained_cpu": "Sustained high CPU usage",
    "cpu_spike": "CPU usage spike",
    "rapid_memory_growth": "Rapid memory increase",
    "sustained_memory_growth": "Sustained memory increase",
    "thread_change": "Thread count change",
    "bandwidth_spike": "Network transfer spike",
    "disk_activity": "Elevated disk activity",
    "network_errors": "Network errors or dropped packets",
    "multivariate_outlier": "Unusual combination of resource measurements",
}
SIGNIFICANCE = {
    "sustained_cpu": "Demand exceeded the configured CPU threshold. Compare with expected workload "
    "before deciding whether a capacity or code change is needed.",
    "cpu_spike": "A short increase can be expected during bursts of work. Check whether it "
    "coincided with a user-visible slowdown.",
    "rapid_memory_growth": "Memory increased during the recorded window. This alone does not "
    "establish a memory leak.",
    "sustained_memory_growth": "Repeated memory growth warrants comparison with a longer, "
    "comparable capture; a leak is not confirmed.",
    "thread_change": "Concurrency changed. Compare with expected worker or request activity.",
    "bandwidth_spike": "Host transfer demand increased; this does not identify which application "
    "generated the traffic.",
    "disk_activity": "Host disk activity was elevated. Device throughput does not establish "
    "application latency or identify a cause.",
    "network_errors": "Recorded error/drop counters increased. Review interface conditions and "
    "coverage before attributing an application failure.",
    "multivariate_outlier": "Isolation Forest marked this combination as unusual relative to its "
    "training baseline. It is not a probability of failure or proof of a root cause.",
}
TOOLS = {
    "get_session_metrics": "Stored performance measurements",
    "get_session_anomalies": "Stored anomaly review",
    "inspect_process": "Selected process inspection",
    "read_authorized_log": "Authorized application log",
    "run_security_scan": "Authorized source security scan",
    "verify_session_integrity": "Capture evidence verification",
}
COUNTERS = {
    "bytes_sent": "Data uploaded",
    "bytes_recv": "Data downloaded",
    "packets_sent": "Packets sent",
    "packets_recv": "Packets received",
    "errin": "Receive errors",
    "errout": "Send errors",
    "dropin": "Incoming packets dropped",
    "dropout": "Outgoing packets dropped",
    "read_bytes": "Data read",
    "write_bytes": "Data written",
    "read_count": "Read operations",
    "write_count": "Write operations",
    "read_time": "Read time",
    "write_time": "Write time",
    "busy_time": "Busy time",
    "io_read_bytes": "Application data read",
    "io_write_bytes": "Application data written",
    "io_read_count": "Application read operations",
    "io_write_count": "Application write operations",
}
OUTCOMES = {
    "completed": "Completed",
    "complete": "Completed",
    "denied": "Denied",
    "unavailable": "Unavailable",
    "failed": "Failed",
    "error": "Failed",
    "awaiting_approval": "Awaiting human approval",
    "interrupted": "Interrupted",
    "queued": "Queued",
    "collecting_evidence": "Collecting evidence",
    "selecting_tools": "Selecting diagnostics",
    "executing_tools": "Running diagnostics",
    "analyzing": "Analyzing evidence",
    "verifying": "Verifying evidence",
    "rejected": "Rejected",
    "pending": "Pending",
    "expired": "Expired",
    "stopped": "Stopped",
    "terminated": "Target exited",
    "not_analyzed": "Not analyzed",
}
GLOSSARY = [
    [
        "RSS",
        "Resident Set Size: the application's physical memory currently held in RAM; "
        "not all installed memory or all virtual address space.",
    ],
    [
        "P95",
        "95th percentile: 95% of recorded valid readings are at or below this value. "
        "It describes the capture, not a service-level guarantee.",
    ],
    [
        "Isolation Forest",
        "A machine-learning method that compares combinations of measurements "
        "with an explicitly trained baseline. Unusual readings need investigation.",
    ],
    [
        "Statistical outlier",
        "A measurement that differs from its baseline. It does not by itself "
        "confirm a fault, vulnerability or cause.",
    ],
    [
        "KiB / MiB / GiB",
        "Binary units: 1 KiB = 1,024 bytes; 1 MiB = 1,024 KiB. "
        "A /s suffix means an observed transfer rate per second.",
    ],
]


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def numeric(value, decimals=1):
    if not number(value):
        return MISSING
    return f"{value:,.{decimals}f}"


def byte_value(value, rate=False):
    if not number(value):
        return MISSING
    divisor, unit = 1, "B"
    for candidate in ("KiB", "MiB", "GiB", "TiB"):
        if abs(value / divisor) < 1024:
            break
        divisor *= 1024
        unit = candidate
    scaled = value / divisor
    decimals = 0 if unit == "B" and float(scaled).is_integer() else (2 if abs(scaled) < 10 else 1)
    return f"{numeric(scaled, decimals)} {unit}{'/s' if rate else ''}"


def metric_value(key, value):
    if not number(value):
        return MISSING
    if "bytes" in key:
        return byte_value(value, key.endswith("per_second"))
    if key.endswith("percent") or key == "cpu_percent":
        if 0 < abs(value) < 0.01:
            return "<0.01%" if value > 0 else ">−0.01%"
        return numeric(value, 2 if 0 < abs(value) < 1 else 1) + "%"
    if key.endswith("_time"):
        return numeric(value, 0) + " ms"
    return numeric(value, 0 if float(value).is_integer() else 2)


def label(key):
    return LABELS.get(key, COUNTERS.get(key, key.replace("_", " ").strip().capitalize()))


def timestamp(value):
    if not isinstance(value, str) or not value:
        return MISSING
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return MISSING
        parsed = parsed.astimezone(UTC)
        fractional = f".{parsed.microsecond // 1000:03}" if parsed.microsecond else ""
        return parsed.strftime("%d %b %Y, %H:%M:%S") + fractional + " UTC"
    except ValueError:
        return MISSING


def duration(value):
    if not number(value) or value < 0:
        return MISSING
    if value < 60:
        return numeric(value, 2 if value < 10 else 1) + " s"
    minutes, seconds = divmod(value, 60)
    if minutes < 60:
        return f"{int(minutes)} min {seconds:.1f} s"
    hours, minutes = divmod(int(minutes), 60)
    return f"{hours} h {minutes} min {seconds:.1f} s"


def elapsed(start, end):
    try:
        before, after = (datetime.fromisoformat(v.replace("Z", "+00:00")) for v in (start, end))
        return max(0, (after - before).total_seconds())
    except (ValueError, TypeError, AttributeError):
        return None


def table(title, columns, rows):
    return {"title": title, "columns": columns, "rows": rows}


def section(number_, title, **content):
    return {
        "number": number_,
        "title": title,
        "paragraphs": [],
        "tables": [],
        "items": [],
        "cards": [],
        "graphs": [],
        **content,
    }


def outcome(value):
    return OUTCOMES.get(value, "Not recorded")


def scope_text(mode, key):
    if mode == "process":
        return (
            "Selected application; one logical CPU"
            if key == "cpu_percent"
            else "Selected application"
        )
    return "Whole host; average device activity" if key == "disk_busy_percent" else "Whole host"


def graph_description(key, stat):
    if not stat.get("count"):
        return "No valid measurements were recorded for this metric."
    trend = {"increasing": "rising", "decreasing": "falling", "stable": "approximately flat"}
    text = (
        f"{label(key)} averaged {metric_value(key, stat.get('mean'))} and peaked at "
        f"{metric_value(key, stat.get('max'))} ({timestamp(stat.get('peak_at'))}). "
    )
    if stat.get("trend") in trend:
        text += f"The fitted trend across the recorded readings was {trend[stat['trend']]}. "
    else:
        text += "There were too few valid readings to establish a fitted trend. "
    change = stat.get("net_change")
    if number(change):
        unit = "percentage points" if "percent" in key else None
        change_text = (
            numeric(abs(change), 2) + " " + unit if unit else metric_value(key, abs(change))
        )
        text += (
            "The last reading equaled the first. "
            if change == 0
            else f"The last reading was {change_text} "
            f"{'above' if change > 0 else 'below'} the first. "
        )
    text += f"Valid readings: {stat.get('count', 0):,}; unavailable: {stat.get('missing', 0):,}."
    return text


def evidence_rows(finding):
    evidence = finding.get("evidence") or {}
    rows = []
    for key, values in (evidence.get("observed") or {}).items():
        if isinstance(values, list):
            rows.append([label(key), " → ".join(metric_value(key, v) for v in values)])
    features = evidence.get("feature_values_at_minimum_score") or evidence.get("features")
    if isinstance(features, dict):
        rows.extend(
            [label(key), metric_value(key, value)]
            for key, value in features.items()
            if number(value)
        )
    metric = next(iter(finding.get("metrics", [])), "")
    for key in (
        "threshold",
        "jump_threshold",
        "baseline_at_start",
        "bytes_per_second_threshold",
        "absolute_bytes_per_second_threshold",
        "net_growth_bytes",
        "absolute_change_threshold",
        "counter_increase_threshold",
    ):
        value = evidence.get(key)
        if not number(value):
            continue
        if "bytes" in key:
            rendered = byte_value(value, "second" in key)
        elif key == "jump_threshold" and "percent" in metric:
            rendered = numeric(value) + " percentage points"
        else:
            rendered = metric_value(metric, value)
        rows.append([label(key), rendered])
    if number(evidence.get("sample_count")):
        rows.append(["Readings in this event", numeric(evidence["sample_count"], 0)])
    return rows


def diagnostic(tool):
    result = tool.get("result") or {}
    status = result.get("status", tool.get("status"))
    state = outcome(status)
    name = tool.get("name", "")
    if status not in {"completed", "complete"}:
        reasons = {
            "process_exited": "The selected process had exited by diagnostic time.",
            "pid_reused": "The process identity changed; inspection was not performed.",
            "process_permission_denied": "The operating system denied access to this process.",
            "log_source_not_authorized": "The requested log source was not authorized.",
            "scan_root_not_authorized": "The requested source project was not authorized.",
            "bandit_not_installed": "Bandit was not installed on the backend.",
            "semgrep_not_installed": "Semgrep was not installed on the backend.",
            "scanner_timeout": "The bounded security scan exceeded its time limit.",
        }
        return state, reasons.get(
            result.get("error"),
            "No usable result was returned. See the referenced diagnostic record.",
        )
    if result.get("truncated"):
        return (
            state,
            "Only a bounded result excerpt was retained; detailed coverage is unavailable.",
        )
    if name == "get_session_metrics":
        return (
            state,
            f"Retrieved {numeric(result.get('sample_count'), 0)} stored readings; "
            f"analytics: {outcome(result.get('analysis_status')).lower()}.",
        )
    if name == "get_session_anomalies":
        return (
            state,
            f"Retrieved {numeric(result.get('total'), 0)} stored findings; "
            "the diagnostic's own result limit may apply.",
        )
    if name == "inspect_process":
        return (
            state,
            f"At diagnostic time: memory {byte_value(result.get('rss_bytes'))}, "
            f"threads {numeric(result.get('threads'), 0)}. This may be after Stop.",
        )
    if name == "read_authorized_log":
        return (
            state,
            f"Read {numeric(result.get('returned_lines'), 0)} lines from authorized log "
            f"source {result.get('source', MISSING)}. Log times may differ from the capture.",
        )
    if name == "run_security_scan":
        coverage = result.get("coverage") or {}
        return (
            state,
            f"{str(result.get('scanner', 'Scanner')).title()} reported "
            f"{numeric(result.get('finding_count'), 0)} static findings; scanned "
            f"{numeric(coverage.get('files'), 0)} source files, skipped "
            f"{numeric(coverage.get('skipped'), 0)}. "
            f"Coverage {'was limited' if coverage.get('truncated') else 'is bounded'}.",
        )
    if name == "verify_session_integrity":
        passed = result.get("passed")
        verdict = (
            "passed"
            if passed is True
            else "did not pass"
            if passed is False
            else "was not recorded"
        )
        return (
            state,
            f"Data-availability verification {verdict}; "
            "this does not verify a root cause or successful remediation.",
        )
    return state, "A diagnostic result was recorded; details remain in the technical evidence view."


def counter_table(totals, mode):
    rows = []
    for group, value in totals.items():
        values = value.items() if isinstance(value, dict) else [(group, value)]
        for key, amount in values:
            scope = (
                "System network"
                if group == "network"
                else "System disk"
                if group == "disk"
                else "Application I/O"
                if mode == "process"
                else label(group)
            )
            rows.append([scope + " · " + label(key), metric_value(key, amount)])
    return rows


def build_legacy_presentation(data):
    mode = data["mode"]
    session, summary = data["session"], data["summary"]
    metrics = summary.get("metrics") or {}
    ai = data.get("investigation") or {}
    conclusion = ai.get("conclusion") or {}
    findings = data.get("anomalies", {}).get("items", [])
    tools = ai.get("tools") or []
    references = [
        {
            "ref": "S1",
            "id": session.get("id", ""),
            "type": "Monitoring session",
            "description": "Original capture interval and stored measurements",
        }
    ]
    aliases = {}

    def reference(identifier, kind, description, prefix):
        if not identifier:
            return ""
        if identifier in aliases:
            return aliases[identifier]
        short = prefix + str(1 + sum(item["ref"].startswith(prefix) for item in references))
        aliases[identifier] = short
        references.append(
            {"ref": short, "id": identifier, "type": kind, "description": description}
        )
        return short

    metric_refs = {key: f"M{index}" for index, key in enumerate(metrics, 1)}
    references.extend(
        {
            "ref": short,
            "id": key,
            "type": "Stored metric",
            "description": scope_text(mode, key) + " · " + label(key),
        }
        for key, short in metric_refs.items()
    )
    for item in findings:
        reference(
            item.get("id"), "Anomaly", ANOMALIES.get(item.get("kind"), "Recorded anomaly"), "A"
        )
    for tool in tools:
        short = reference(
            tool.get("id"), "Diagnostic record", TOOLS.get(tool.get("name"), "Diagnostic"), "D"
        )
        if tool.get("id"):
            aliases["tool:" + tool["id"]] = short
    inv_ref = reference(ai.get("id"), "Investigation", "Saved, validated M4 investigation", "I")

    def claims(key):
        result = []
        for claim in conclusion.get(key, []):
            refs = [
                reference(
                    identifier, "Referenced evidence", "See detailed investigation evidence", "E"
                )
                for identifier in claim.get("evidence_ids", [])
            ]
            confidence = claim.get("confidence")
            claim_text = claim.get("text", "")
            for identifier in sorted(aliases, key=len, reverse=True):
                short = aliases[identifier]
                if len(identifier) >= 32 and identifier.count("-") == 4:
                    claim_text = claim_text.replace(identifier, "[" + short + "]")
            result.append(
                {
                    "title": "AI interpretation"
                    if key == "observations"
                    else "Unverified hypothesis"
                    if key == "hypotheses"
                    else "AI recommendation",
                    "text": claim_text,
                    "reference": ", ".join(filter(None, refs)),
                    "detail": "AI confidence: "
                    + str(confidence or "not provided")
                    + ". Confidence is the model's stated assessment, not a measured probability.",
                }
            )
        return result

    observations, hypotheses, recommendations = (
        claims("observations"),
        claims("hypotheses"),
        claims("recommendations"),
    )
    cpu = metrics.get("cpu_percent") or {}
    memory_key = "rss_bytes" if mode == "process" else "ram_used_bytes"
    memory = metrics.get(memory_key) or {}
    sample_count = summary.get("sample_count", 0)
    total = data.get("anomalies", {}).get("total", len(findings))
    mode_label = "Application Monitoring" if mode == "process" else "System & Network Monitoring"
    target = session.get("process_name") or (
        "Selected application" if mode == "process" else "Backend host"
    )
    overview = [
        ["Monitoring mode", mode_label],
        ["Target", target],
        ["Capture started", timestamp(session.get("started_at"))],
        ["Capture ended", timestamp(session.get("stopped_at"))],
        ["Duration", duration(summary.get("duration_seconds"))],
        ["Requested sampling interval", duration(session.get("sample_interval_seconds"))],
        ["Stored readings", numeric(sample_count, 0)],
        ["Sample window", duration(summary.get("observed_seconds"))],
    ]
    overview.append(["Capture outcome", outcome(session.get("state"))])
    if session.get("error"):
        overview.append(["Collection notice", str(session["error"])])
    if mode == "process":
        overview.insert(2, ["Process ID", str(session.get("pid", MISSING))])
    sampling = summary.get("sampling") or {}
    if sampling:
        overview.extend(
            [
                ["Observed mean interval", duration(sampling.get("mean_seconds"))],
                ["Long gaps / duplicate timestamps", numeric(sampling.get("gap_count"), 0)],
            ]
        )
    readings = numeric(sample_count, 0)
    executive = [
        f"{target} was observed for {duration(summary.get('duration_seconds'))}, with "
        f"{readings} stored readings. These measurements describe the backend host. [S1]"
    ]
    if cpu.get("count"):
        executive.append(
            f"Average CPU usage was {metric_value('cpu_percent', cpu.get('mean'))}; "
            f"peak CPU usage was {metric_value('cpu_percent', cpu.get('max'))}. "
            f"Peak memory in use was {byte_value(memory.get('max'))}. "
            f"[{metric_refs.get('cpu_percent', 'S1')}, {metric_refs.get(memory_key, 'S1')}]"
        )
    elif not sample_count:
        executive.append(
            "No samples were collected. Performance and health cannot be assessed from "
            "this capture."
        )
    else:
        executive.append(
            "CPU or memory data was unavailable; available sources are shown separately below."
        )
    if total:
        severities = {}
        for finding in findings:
            key = finding.get("severity", "Not recorded")
            severities[key] = severities.get(key, 0) + 1
        detail = ", ".join(f"{count} {severity.lower()}" for severity, count in severities.items())
        executive.append(
            f"{total:,} stored anomaly findings were recorded; included findings: {detail}. "
            "They identify readings to investigate, not confirmed incidents or causes."
        )
    else:
        executive.append(
            "No stored anomaly findings were recorded. This does not establish that the "
            "application or host was problem-free."
        )
    executive.append(
        "AI investigation: "
        + outcome(ai.get("status")).lower()
        + ". "
        + (
            "Validated, evidence-linked interpretations are available below; hypotheses "
            "remain unverified."
            if conclusion
            else "No AI root cause is asserted; the numerical analysis remains usable."
        )
    )
    if observations and len(observations[0]["text"]) <= 260:
        executive.append(
            "Saved AI observation: "
            + observations[0]["text"]
            + " ["
            + observations[0]["reference"]
            + "]"
        )
    if any(
        tool.get("name") == "run_security_scan"
        and number((tool.get("result") or {}).get("finding_count"))
        and tool["result"]["finding_count"] > 0
        for tool in tools
    ):
        executive.append(
            "Source security checks recorded findings for engineering review. "
            "Static findings do not establish exploitability or a performance cause."
        )
    executive.append(
        "Next step: "
        + (
            "review the flagged time windows against the expected workload, "
            "then verify any suspected cause with a comparable capture."
            if total
            else "compare these measurements with an expected-workload "
            "baseline before deciding whether changes are needed."
        )
        if sample_count
        else "Next step: repeat a capture using an accessible target and confirm readings "
        "are saved."
    )
    kpi_keys = (
        ["cpu_percent", memory_key, "threads"]
        if mode == "process"
        else [
            "cpu_percent",
            "ram_used_bytes",
            "upload_bytes_per_second",
            "download_bytes_per_second",
            "disk_read_bytes_per_second",
            "disk_write_bytes_per_second",
        ]
    )
    cards = []
    for key in kpi_keys:
        stat = metrics.get(key) or {}
        use_peak = key in {memory_key, "threads"}
        cards.append(
            {
                "label": label(key) + (" · peak" if use_peak else " · average"),
                "value": metric_value(key, stat.get("max" if use_peak else "mean")),
                "detail": scope_text(mode, key),
                "reference": metric_refs.get(key, "S1"),
            }
        )
    metric_rows = [
        [
            label(key) + " · " + scope_text(mode, key),
            *[
                metric_value(key, stat.get(field))
                for field in ("mean", "min", "max", "p95", "net_change")
            ],
        ]
        for key, stat in metrics.items()
    ]
    # Percentage change here is an absolute difference, not a relative percent.
    for row, key in zip(metric_rows, metrics, strict=True):
        change = metrics[key].get("net_change")
        if "percent" in key and number(change):
            row[-1] = numeric(change, 2) + " pp"
    graphs = [
        {
            "name": key,
            "title": label(key),
            "reference": metric_refs[key],
            "caption": graph_description(key, stat),
            "scope": scope_text(mode, key),
        }
        for key, stat in metrics.items()
        if stat.get("count") and summary.get("series")
    ]
    anomaly_items = []
    for finding in findings:
        short = aliases.get(finding.get("id"), "")
        kind = finding.get("kind")
        start, end = timestamp(finding.get("timestamp")), timestamp(finding.get("ended_at"))
        event_duration = duration(elapsed(finding.get("timestamp"), finding.get("ended_at")))
        method = (
            "Isolation Forest (statistical)"
            if finding.get("method") in {"ML-Based", "Isolation Forest"}
            else finding.get("method", MISSING)
        )
        anomaly_items.append(
            {
                "title": ANOMALIES.get(kind, label(kind or "Recorded anomaly")),
                "reference": short,
                "badge": finding.get("severity") or "Severity not recorded",
                "text": finding.get("explanation") or "A stored detector finding was recorded.",
                "detail": f"{start} to {end} · duration {event_duration} · {method}",
                "significance": SIGNIFICANCE.get(
                    kind,
                    "Compare this finding with the expected workload; "
                    "a detector flag alone does not establish a fault.",
                ),
                "evidence": evidence_rows(finding),
            }
        )
    diagnostic_rows, security_items = [], []
    for tool in tools:
        state, text = diagnostic(tool)
        short = aliases.get(tool.get("id"), "")
        diagnostic_rows.append(
            [short, TOOLS.get(tool.get("name"), "Recorded diagnostic"), state, text]
        )
        if tool.get("name") == "run_security_scan":
            result = tool.get("result") or {}
            if result.get("status", tool.get("status")) == "completed":
                for finding in result.get("findings", []):
                    location = (
                        f"{finding.get('rule', MISSING)} · "
                        f"{finding.get('file', MISSING)}:{finding.get('line', MISSING)}"
                    )
                    security_items.append(
                        {
                            "title": finding.get("description")
                            or "Recorded static security finding",
                            "reference": short,
                            "badge": str(finding.get("severity", "Not recorded")),
                            "text": (
                                "Static scanner finding; runtime exploitability and "
                                "performance causation are not established."
                            ),
                            "detail": location,
                        }
                    )
    next_steps = [
        {
            "title": "Measured-evidence next step",
            "reference": "S1",
            "text": (
                "Review the flagged windows and compare them with expected workload before "
                "changing capacity or application behavior."
                if total
                else "Compare this capture with a representative workload baseline; do not "
                "infer health from the absence of alerts."
            )
            if sample_count
            else "Repeat the capture with an accessible target and verify samples are stored.",
            "detail": "A suggested investigation step, not an AI diagnosis or an executed action.",
        }
    ]
    if security_items:
        next_steps.append(
            {
                "title": "Security review",
                "reference": ", ".join(dict.fromkeys(item["reference"] for item in security_items)),
                "text": "Have an engineer review the "
                "referenced scanner findings in their source context before deciding on "
                "remediation.",
                "detail": "Static findings have not been confirmed exploitable.",
            }
        )
    next_steps.extend(recommendations)
    ml_status = data.get("analysis", {}).get("ml_status") or {}
    limitations = list(data.get("limitations") or [])
    if not ml_status.get("ready") or ml_status.get("inference") != "complete":
        limitations.append(
            "Saved ML availability / assessment: "
            + str(ml_status.get("reason") or "No trained/scored ML result is established here.")
        )
    limitations.extend(
        [
            "Average means the arithmetic mean of valid recorded readings. Missing "
            "readings are excluded, "
            "not replaced with zero; pp means an absolute difference in percentage points.",
            "AI findings reflect their saved evidence snapshot and may predate later "
            "analytics reruns. "
            "Formatting never contacts Gemini or rechecks a hypothesis.",
            "No health score, additional severity or remediation success is inferred by "
            "this report.",
        ]
    )
    verification = ai.get("verification") or {}
    approval = ai.get("approval")
    verification_rows = [
        ["Investigation outcome", outcome(ai.get("status"))],
        ["Approval", outcome(approval.get("status")) if approval else "No approval record"],
        [
            "Decision",
            str(approval.get("decision") or "No decision")
            if approval
            else "No action approved by this report",
        ],
    ]
    checks = verification.get("checks") or {}
    for key, passed in checks.items():
        verification_rows.append(
            [
                label(key),
                "Passed" if passed is True else "Did not pass" if passed is False else MISSING,
            ]
        )
    if "passed" in verification:
        verification_rows.append(
            [
                "Evidence verification",
                "Passed"
                if verification["passed"] is True
                else "Did not pass"
                if verification["passed"] is False
                else MISSING,
            ]
        )
    storage_rows = []
    for volume in data.get("storage") or []:
        storage_rows.append(
            [
                str(volume.get("mountpoint", volume.get("device", MISSING))),
                byte_value(volume.get("total_bytes")),
                byte_value(volume.get("used_bytes")),
                byte_value(volume.get("free_bytes")),
                metric_value("ram_percent", volume.get("used_percent")),
            ]
        )
    appendix_rows = [
        [
            key,
            *[
                format(stat[field], ".6g") if number(stat.get(field)) else MISSING
                for field in ("mean", "min", "max", "p95")
            ],
        ]
        for key, stat in metrics.items()
    ]
    appendix_tables = [
        table(
            "Evidence reference index",
            ["Ref", "Source", "Identifier / metric"],
            [[item["ref"], item["type"], str(item["id"])] for item in references],
        ),
        table(
            "Statistics and trends · audit values (6 significant digits)",
            ["Internal metric", "Mean", "Min", "Max", "P95"],
            appendix_rows,
        ),
        table(
            "Original timestamps (unrounded)",
            ["Field", "Stored value"],
            [[key, str(session.get(key, MISSING))] for key in ("started_at", "stopped_at")],
        ),
        table(
            "Analysis provenance",
            ["Field", "Recorded value"],
            [
                ["Analysis status", str(data.get("analysis", {}).get("status", MISSING))],
                ["Investigation model", str(ai.get("model") or MISSING)],
                ["Investigation ID", str(ai.get("id") or MISSING)],
                ["Investigation created", timestamp(ai.get("created_at"))],
                [
                    "ML availability",
                    str(ml_status.get("reason") or ml_status.get("inference") or MISSING),
                ],
            ],
        ),
        table("Terminology", ["Term", "Meaning"], GLOSSARY),
    ]
    # Small redacted excerpts; full tool records stay in the dashboard.
    log_excerpts = [
        {
            "title": TOOLS.get(tool.get("name"), "Diagnostic")
            + " · "
            + aliases.get(tool.get("id"), ""),
            "text": str(tool.get("result", {}).get("text", ""))[:500],
            "detail": "Redacted excerpt, at most 500 characters. Full bounded record in dashboard.",
            "reference": aliases.get(tool.get("id"), ""),
        }
        for tool in tools
        if tool.get("name") == "read_authorized_log"
    ]
    sections = [
        section(1, "Executive Summary", paragraphs=executive),
        section(
            2,
            "Monitoring Overview",
            tables=[table("Capture details", ["Field", "Recorded value"], overview)],
        ),
        section(
            3,
            "Key Performance Indicators",
            cards=cards,
            paragraphs=[
                "CPU measures resource utilization, not response time. Application CPU is "
                "a percentage "
                "of one logical CPU and may exceed 100%."
                if mode == "process"
                else "All measurements below describe the whole backend host. Network and "
                "disk traffic "
                "cannot be attributed to an individual application.",
                ("RSS is the application's physical memory in RAM. " if mode == "process" else "")
                + "P95 means 95% of valid readings were at or below that value. "
                "KiB, MiB and GiB are powers of 1,024 bytes; /s is per second.",
                "Change compares the last and first valid readings. pp means an absolute "
                "difference "
                "in percentage points, not a relative percentage change.",
            ],
            tables=[
                table(
                    "Statistics",
                    ["Metric / scope", "Average", "Lowest", "Peak", "P95", "Change"],
                    metric_rows,
                ),
                table(
                    "Known session counter changes",
                    ["Scope / counter", "Recorded change"],
                    counter_table(summary.get("counter_totals") or {}, mode),
                ),
            ],
        ),
        section(
            4,
            "Performance Analysis with Graphs",
            paragraphs=[
                "Plots use recorded measurements only. Red dashed lines mark included "
                "detector events; "
                "missing readings and sampling gaps are not filled with invented values.",
                "Descriptions summarize this capture numerically; they do not establish "
                "service impact "
                "or root causes. Full statistics use all samples; graphs may be downsampled.",
            ],
            graphs=graphs,
        ),
        section(
            5,
            "Anomaly Detection Findings",
            paragraphs=[
                f"Stored findings: {total:,}; included here: {len(findings):,}. "
                "Severity comes from "
                "the saved detector result, not this report's formatting.",
                "Rule-Based findings compare measurements with configured thresholds. "
                "Isolation Forest "
                "findings are statistical outliers relative to a trained baseline; "
                "neither proves a cause."
                if findings
                else "No stored findings. This is not proof of problem-free operation.",
            ],
            items=anomaly_items,
        ),
        section(
            6,
            "AI Root Cause Analysis",
            paragraphs=[
                "Saved investigation: "
                + outcome(ai.get("status"))
                + (f" [{inv_ref}]" if inv_ref else ""),
                ai.get("reason")
                or (
                    "AI observations are evidence-linked interpretations; possible "
                    "root causes below remain hypotheses."
                    if conclusion
                    else "No validated AI root cause findings are available for this capture."
                ),
            ],
            items=observations + hypotheses,
        ),
        section(
            7,
            "Security and Diagnostic Findings",
            paragraphs=[
                "Diagnostic outcomes are reported separately from performance and AI hypotheses. "
                "A completed check does not establish that the system is secure.",
                "No diagnostic tool evidence available."
                if not tools
                else "Short references link each summary to its saved diagnostic record "
                "in the appendix.",
            ],
            tables=[
                table(
                    "Diagnostic outcomes",
                    ["Ref", "Diagnostic", "Outcome", "What was recorded"],
                    diagnostic_rows,
                )
            ],
            items=security_items,
        ),
        section(
            8,
            "Actionable Recommendations",
            paragraphs=[
                "Recommendations are proposed next steps, not executed changes. Reports "
                "never approve actions.",
            ],
            items=next_steps,
        ),
        section(
            9,
            "Verification, Uncertainty and Limitations",
            paragraphs=[
                "Verification checks data availability or explicitly approved follow-up "
                "measurements; "
                "it is not evidence of a confirmed cause or successful remediation.",
                *[str(item) for item in conclusion.get("uncertainties", [])],
                *list(dict.fromkeys(limitations)),
            ],
            tables=[
                table(
                    "Verification and human approval",
                    ["Check", "Recorded outcome"],
                    verification_rows,
                )
            ],
        ),
        section(
            10,
            "Technical Appendix",
            paragraphs=[
                "Short references preserve traceability to immutable saved evidence. "
                "UUIDs and internal "
                "metric names are intentionally confined to this appendix. Detailed "
                "redacted tool records, "
                "thresholds and model metadata remain in the dashboard's expandable "
                "technical evidence view. "
                "Audit numbers use six significant digits; full precision is retained in the CSV "
                "and detailed evidence view.",
            ],
            tables=appendix_tables
            + (
                [
                    table(
                        "Last observed storage",
                        ["Volume", "Total", "Used", "Free", "Used %"],
                        storage_rows,
                    )
                ]
                if storage_rows
                else []
            ),
            items=log_excerpts,
        ),
    ]
    return {
        "schema_version": 2,
        "title": "Performance & Investigation Report",
        "subtitle": mode_label + " · " + target,
        "generated_at": timestamp(data.get("generated_at")),
        "references": references,
        "sections": sections,
    }


def build_presentation(data):
    """New artifacts use v4; stored v2/v3 documents and artifacts remain immutable."""
    from app.reporting.compact import transform as compact
    from app.reporting.intelligent import transform

    return compact(data, transform(data, build_legacy_presentation(data)))
