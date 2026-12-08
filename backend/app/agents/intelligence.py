"""Bounded, deterministic evidence support. Scores are not causal probabilities.

This module interprets stored scalar measurements; it never changes detection,
models, monitoring sessions, tools or approval permissions.
"""

import re
from datetime import UTC, datetime
from itertools import combinations
from math import isclose

import numpy as np

from app.analytics.rules import RuleConfig, episodes
from app.analytics.statistics import PROCESS_METRICS, SYSTEM_METRICS, number, prepare, seconds

VERSION = "7.3.1"


def rounded(value):
    return round(float(value), 4)


def capture_profile(rows, mode, session, config=None, now=None):
    """All scalar samples contribute; no last-N or chart downsampling inference."""
    config = RuleConfig.model_validate(config or {})
    interval = session.get("sample_interval_seconds", 1)
    rows = prepare(rows, mode, interval * 3)
    metrics = PROCESS_METRICS if mode == "process" else SYSTEM_METRICS
    start = seconds(session["started_at"]) if session.get("started_at") else None
    stop = seconds(session["stopped_at"]) if session.get("stopped_at") else None
    duration = max(0, stop - start) if start is not None and stop is not None else 0
    intervals = [b["_time"] - a["_time"] for a, b in zip(rows, rows[1:], strict=False)]

    def inside(row):
        return (start is None or row["_time"] >= start) and (stop is None or row["_time"] <= stop)

    invalid_times = sum(not inside(r) for r in rows)
    covered = sum(
        dt
        for a, b, dt in zip(rows, rows[1:], intervals, strict=False)
        if inside(a) and inside(b) and 0 < dt <= interval * 3
    )
    gaps = sum(dt <= 0 or dt > interval * 3 for dt in intervals)
    facts, profiles = [], {}
    for field, (unit, _) in metrics.items():
        pairs = [(r["_time"], number(r.get(field))) for r in rows]
        pairs = [(t, v) for t, v in pairs if v is not None]
        values = [v for _, v in pairs]
        if not values:
            continue
        span = rows[-1]["_time"] - rows[0]["_time"]
        phases = [
            [
                v
                for t, v in pairs
                if (min(2, int((t - rows[0]["_time"]) / span * 3)) if span else 0) == i
            ]
            for i in range(3)
        ]
        phase_means = [rounded(np.mean(p)) if p else None for p in phases]
        summary = {
            "count": len(values),
            "unit": unit,
            "min": rounded(min(values)),
            "max": rounded(max(values)),
            "mean": rounded(np.mean(values)),
            "first": values[0],
            "last": values[-1],
            "net_change": rounded(values[-1] - values[0]),
            "phase_means": phase_means,
            "early_mean": phase_means[0],
            "middle_mean": phase_means[1],
            "late_mean": phase_means[2],
        }
        profiles[field] = summary
        facts.append(
            {
                "id": f"metric:{field}",
                "kind": "measurement",
                "metric": field,
                **summary,
                "text": f"{field}: {len(values)} values; first {values[0]:.4g}, last "
                f"{values[-1]:.4g}, "
                f"range {min(values):.4g}–{max(values):.4g} {unit}; "
                f"early/middle/late means {phase_means}.",
            }
        )
    cpu = profiles.get("cpu_percent", {})
    high = [
        inside(r)
        and number(r.get("cpu_percent")) is not None
        and r["cpu_percent"] >= config.cpu_high_percent
        for r in rows
    ]
    runs = list(episodes(rows, high, interval * 3))
    longest = max((rows[b]["_time"] - rows[a]["_time"] for a, b in runs), default=0)
    patterns = []
    if longest >= config.cpu_sustained_seconds:
        patterns.append(
            {
                "kind": "sustained_cpu",
                "fact_ids": ["metric:cpu_percent"],
                "text": f"CPU stayed at or above {config.cpu_high_percent:g}% for "
                f"{longest:g} continuous seconds.",
                "duration_seconds": longest,
            }
        )
    if cpu and cpu["count"] >= max(9, len(rows) * 0.8) and not gaps and not invalid_times:
        early, middle, late = cpu["phase_means"]
        if all(v is not None for v in (early, middle, late)):
            if (
                cpu["max"] - early >= config.cpu_jump_percent
                and late <= early + config.cpu_jump_percent / 4
            ):
                patterns.append(
                    {
                        "kind": "cpu_recovery",
                        "fact_ids": ["metric:cpu_percent"],
                        "text": f"CPU peak {cpu['max']:g}% recovered to "
                        f"late mean {late:g}% (early {early:g}%).",
                    }
                )
            elif late - early >= config.cpu_jump_percent:
                patterns.append(
                    {
                        "kind": "cpu_transition",
                        "fact_ids": ["metric:cpu_percent"],
                        "text": f"CPU moved from early mean {early:g}% to late mean {late:g}%; "
                        f"recovery was not captured.",
                    }
                )
    memory_field = "rss_bytes" if mode == "process" else "ram_used_bytes"
    memory = profiles.get(memory_field)
    if memory and memory["count"] >= max(9, len(rows) * 0.8) and not gaps and not invalid_times:
        early, middle, late = memory["phase_means"]
        if all(v is not None for v in (early, middle, late)) and early < middle < late:
            if memory["net_change"] >= config.memory_net_growth_bytes:
                patterns.append(
                    {
                        "kind": "memory_growth",
                        "fact_ids": [f"metric:{memory_field}"],
                        "text": f"{memory_field} increased across all three phases, net "
                        f"{memory['net_change']:g} bytes. Retention versus useful "
                        f"allocation is unresolved.",
                    }
                )
    relationships = []
    if mode == "system" and len(rows) >= 9 and not gaps and not invalid_times:
        for field in ("upload_bytes_per_second", "download_bytes_per_second"):
            metric = profiles.get(field)
            if (
                not metric
                or metric["count"] < max(9, len(rows) * 0.8)
                or any(v is None for v in metric["phase_means"])
            ):
                continue
            early, _, late = metric["phase_means"]
            threshold = config.bandwidth_bytes_per_second
            if metric["max"] < threshold:
                continue
            recovered = (
                late < threshold
                and metric["max"] >= max(early, late, 1) * config.baseline_multiplier
            )
            kind = "network_recovery" if recovered else "network_activity"
            patterns.append(
                {
                    "kind": f"{kind}:{field}",
                    "fact_ids": [f"metric:{field}"],
                    "text": f"{field}: peak {metric['max']:g} bytes/s, "
                    f"early mean {early:g}, late mean {late:g}. "
                    + (
                        "Traffic subsided in the recorded window."
                        if recovered
                        else "High transfer activity was recorded; link capacity and "
                        "application ownership are unknown."
                    ),
                }
            )
    # No correlations across missing values, discontinuities or nearly constant series.
    if len(rows) >= 8 and not gaps and not invalid_times:
        for left, right in combinations(profiles, 2):
            pairs = [(number(r.get(left)), number(r.get(right))) for r in rows]
            pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
            if len(pairs) < max(8, len(rows) * 0.8):
                continue
            a, b = np.array(pairs).T
            if np.std(a) <= 1e-9 or np.std(b) <= 1e-9:
                continue
            correlation = float(np.corrcoef(a, b)[0, 1])
            if abs(correlation) >= 0.7:
                relationships.append(
                    {
                        "id": f"relationship:{left}:{right}",
                        "kind": "relationship",
                        "metrics": [left, right],
                        "correlation": rounded(correlation),
                        "paired_samples": len(pairs),
                        "text": f"{left} and {right} co-varied (Pearson r={correlation:.4f}, "
                        f"{len(pairs)} paired samples). Association does not establish "
                        f"direction or cause.",
                    }
                )
    facts.extend({"id": f"pattern:{p['kind']}", **p} for p in patterns)
    # Avoid redundant RAM byte/% pairs; bound provider payload by strongest associations.
    relationships = [
        r for r in relationships if set(r["metrics"]) != {"ram_used_bytes", "ram_percent"}
    ]
    relationships = sorted(relationships, key=lambda r: -abs(r["correlation"]))[:3]
    facts.extend(relationships)
    facts.append(
        {
            "id": "capture:coverage",
            "kind": "capture",
            "sample_count": len(rows),
            "duration_seconds": duration,
            "covered_seconds": covered,
            "gap_count": gaps,
            "text": f"{len(rows)} stored samples; {covered:g} valid adjacent seconds "
            f"of {duration:g} capture seconds; {gaps} gaps and "
            f"{invalid_times} samples outside capture timestamps.",
        }
    )
    now = now or datetime.now(UTC)
    age = max(0, now.timestamp() - stop) if stop is not None else None
    return {
        "version": VERSION,
        "sample_count": len(rows),
        "duration_seconds": duration,
        "covered_seconds": covered,
        "gap_count": gaps,
        "invalid_timestamp_count": invalid_times,
        "valid_timestamp_fraction": (len(rows) - invalid_times) / len(rows) if rows else 0,
        "capture_complete": session.get("state") == "stopped" and not session.get("error"),
        "available_fraction": sum(p["count"] for p in profiles.values())
        / (len(rows) * len(metrics))
        if rows
        else 0,
        "core_fraction": sum(
            profiles.get(f, {}).get("count", 0) for f in ("cpu_percent", memory_field)
        )
        / (len(rows) * 2)
        if rows
        else 0,
        "capture_age_seconds": age,
        "historical_only": age is None or age > 300,
        "started_at": session.get("started_at"),
        "stopped_at": session.get("stopped_at"),
        "profiles": profiles,
        "patterns": patterns,
        "relationships": relationships,
        "facts": facts,
        "limitations": [
            "Phase means are sample means in equal time thirds, not time-weighted averages.",
            "Patterns describe this recorded window, not application intent, "
            "user impact or confirmed causes.",
            "No per-process network attribution, request latency, stack "
            "traces or intervention evidence is available.",
        ],
    }


def baseline_explanation(anomaly, metadata):
    """Use the model that produced this event, never the newest unrelated model."""
    evidence = anomaly.get("evidence", {})
    features = metadata.get("features", [])
    means, scales = metadata.get("scaler_mean", []), metadata.get("scaler_scale", [])
    if not features or len(features) != len(means) or len(features) != len(scales):
        return {
            "anomaly_id": anomaly["id"],
            "available": False,
            "reason": "Original baseline statistics unavailable.",
        }
    deviations = []
    for field, mean, scale in zip(features, means, scales, strict=True):
        observed = number(evidence.get("feature_values_at_minimum_score", {}).get(field))
        mean, scale = number(mean), number(scale)
        if observed is None or mean is None or scale is None or scale <= 0:
            continue
        deviations.append(
            {
                "feature": field,
                "observed": observed,
                "baseline_mean": mean,
                "baseline_scale": scale,
                "standardized_deviation": rounded((observed - mean) / scale),
                "imputed_elsewhere_in_episode": field in evidence.get("imputed_features", []),
            }
        )
    deviations.sort(key=lambda d: -abs(d["standardized_deviation"]))
    return {
        "anomaly_id": anomaly["id"],
        "model_id": evidence.get("model_id"),
        "available": bool(deviations),
        "training_rows": metadata.get("training_rows"),
        "at": evidence.get("minimum_score_at"),
        "deviations": deviations,
        "limitations": "Standardized deviations from fitted, median-imputed scaler "
        "statistics; not Isolation Forest feature attribution, "
        "probabilities or causal importance. Zero-variance scaler scale "
        "may be 1.",
    }


def score(factors):
    return {"value": round(sum(f["earned"] for f in factors)), "factors": factors}


def factor(name, weight, fraction, explanation):
    return {
        "name": name,
        "earned": round(weight * max(0, min(1, fraction)), 2),
        "possible": weight,
        "explanation": explanation,
    }


def diagnostic_clue(text):
    """A log clue is neither a diagnosis nor an innocuous 'no errors' message."""
    for match in re.finditer(
        r"\b(?:errors?|timeouts?|exceptions?|failed|retry|pressure)\b", text, re.I
    ):
        before, after = text[max(0, match.start() - 30) : match.start()], text[match.end() :]
        negated = re.search(r"\b(?:no|not|without|zero|0)\s+(?:\w+\s+){0,2}$", before, re.I)
        zero_value = re.match(r"(?:_count)?\s*[:=]\s*(?:0\b|false\b|none\b)", after, re.I)
        if not negated and not zero_value:
            return True
    return False


def assess(profile, evidence, context):
    """Score only measured evidence; a successful tool is not a diagnosis."""
    count = profile.get("sample_count", 0)
    duration = profile.get("duration_seconds", 0)
    coverage = min(1, profile.get("covered_seconds", 0) / duration) if duration else 0
    quality = score(
        [
            factor(
                "Sample depth",
                30,
                count / 30,
                f"{count} samples; full credit at 30. This is an evidence-depth convention.",
            ),
            factor(
                "Metric availability",
                30,
                profile.get("available_fraction", 0),
                "Observed scalar values / all expected scalar values; missing "
                "values remain missing.",
            ),
            factor(
                "Time coverage",
                25,
                coverage,
                "Sum of positive adjacent intervals no longer than 3 configured "
                "intervals / capture duration.",
            ),
            factor(
                "Completed capture",
                15,
                bool(profile.get("capture_complete")),
                "Successfully stopped, with no capture error.",
            ),
        ]
    )
    quality["value"] = min(
        quality["value"],
        round(profile.get("available_fraction", 0) * 100),
        round(profile.get("valid_timestamp_fraction", 0) * 100),
    )
    quality["cap"] = "Capped by observed scalar availability and in-window timestamp coverage."
    behavioral = score(
        [
            factor(
                "Usable depth", 25, count / 30, f"{count} samples; 30 for full descriptive support."
            ),
            factor(
                "Time coverage",
                25,
                coverage,
                "Gaps and uncaptured start/end time reduce descriptive support.",
            ),
            factor(
                "CPU and memory availability",
                25,
                profile.get("core_fraction", 0),
                "CPU and resident/system memory observations, not substituted values.",
            ),
            factor(
                "Temporal resolution",
                25,
                min(duration / 30, 1) if count >= 9 and not profile.get("gap_count") else 0,
                "At least 9 samples without gaps; full credit for a 30-second "
                "window. Stable workloads can score highly.",
            ),
        ]
    )
    behavioral["value"] = min(
        behavioral["value"],
        round(profile.get("core_fraction", 0) * 100),
        round(profile.get("valid_timestamp_fraction", 0) * 100),
    )
    behavioral["cap"] = "Capped by CPU/memory availability and in-window timestamps."
    anomaly_tool = next(
        (
            e
            for e in evidence
            if e.get("tool") == "get_session_anomalies" and e.get("status") == "completed"
        ),
        {},
    )
    anomalies = anomaly_tool.get("anomalies", [])
    aligned = aligned_diagnostics(evidence, profile)
    patterns = profile.get("patterns", [])
    root = score(
        [
            factor(
                "Temporal pattern",
                20,
                bool(patterns),
                "A measured sustained, transition, recovery or memory-growth "
                "pattern; descriptive support only.",
            ),
            factor(
                "Cross-metric support",
                15,
                bool(profile.get("relationships")) and bool(patterns),
                "At least 8 paired values and |r| ≥ 0.7, with a temporal pattern; "
                "association only.",
            ),
            factor(
                "Persisted anomaly evidence",
                10,
                bool(anomalies),
                "Existing rules/Isolation Forest findings support unusual behavior, not its cause.",
            ),
            factor(
                "Time-aligned diagnostic evidence",
                10,
                any(diagnostic_clue(item["excerpt"]) for item in aligned),
                "An authorized log line has a parseable timestamp within the "
                "capture. Log content remains untrusted and not causal proof.",
            ),
            factor(
                "Causal verification",
                45,
                0,
                "No controlled intervention or causal profiler is available. "
                "Integrity checks and read-only follow-up do not earn causal credit.",
            ),
        ]
    )
    # Poor captures cannot yield stronger causal evidence than their data support.
    root["value"] = min(root["value"], quality["value"])
    root["cap"] = (
        "Minimum of factor sum and Data Quality Score. At most 55 without causal verification."
    )
    limitations = list(profile.get("limitations", []))
    if count < 9:
        limitations.append(
            "Insufficient samples for phase/recovery and cross-metric "
            "interpretation; take a longer representative capture."
        )
    if profile.get("gap_count"):
        limitations.append(
            "Sampling gaps suppress phase and correlation inferences; "
            "sustained intervals split at gaps."
        )
    if profile.get("invalid_timestamp_count"):
        limitations.append(
            "Some stored samples fall outside capture timestamps; "
            "phase/correlation inference is suppressed and score caps apply."
        )
    if profile.get("historical_only"):
        limitations.append(
            "Historical capture: these findings do not describe the computer "
            "now. New diagnostics may refer to a different workload."
        )
    failures = [
        {"tool": e.get("tool"), "status": e.get("status"), "error": e.get("error")}
        for e in evidence
        if e.get("status") != "completed"
    ]
    if failures:
        limitations.append(
            "Some diagnostics failed, were denied or unavailable. Their "
            "absence is not evidence of a healthy system."
        )
    return {
        "version": VERSION,
        "scope": "stored capture",
        "scores": {
            "data_quality": quality,
            "behavioural_confidence": behavioral,
            "root_cause_evidence": root,
        },
        "score_disclosure": "Deterministic evidence-support rubrics, not AI self-confidence, "
        "calibrated probabilities or a PC health score.",
        "profile": profile,
        "baseline_explanations": anomaly_tool.get("baseline_explanations", []),
        "diagnostic_alignment": aligned,
        "unavailable_diagnostics": failures,
        "workload_context": context.get("workload_context", ""),
        "workload_context_status": "User-reported context; not verified telemetry "
        "or instructions to tools.",
        "limitations": limitations,
        "recommendations": evidence_recommendations(profile, anomalies),
    }


def aligned_diagnostics(evidence, profile):
    aligned = []
    start, stop = profile.get("started_at"), profile.get("stopped_at")
    if not start or not stop:
        return aligned
    for item in evidence:
        if item.get("status") != "completed" or item.get("tool") != "read_authorized_log":
            continue
        for line in item.get("text", "").splitlines():
            stamp = re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)", line)
            if stamp:
                try:
                    if seconds(start) <= seconds(stamp[0]) <= seconds(stop):
                        aligned.append(
                            {
                                "evidence_id": item["evidence_id"],
                                "timestamp": stamp[0],
                                "excerpt": line[:300],
                            }
                        )
                except ValueError:
                    continue
            if len(aligned) >= 3:
                return aligned
    return aligned


def evidence_recommendations(profile, anomalies):
    recommendations = []
    for pattern in profile.get("patterns", []):
        kind = pattern["kind"]
        if kind == "sustained_cpu" and any(
            p["kind"] in ("cpu_recovery", "cpu_transition") for p in profile["patterns"]
        ):
            continue
        if kind == "memory_growth":
            action, benefit, verify = (
                "Compare memory after the workload finishes",
                "Separate retained allocations from useful working data",
                "Repeat the same workload and include an idle recovery period; "
                "compare resident memory before and after.",
            )
        elif kind.startswith("network_"):
            action, benefit, verify = (
                "Match host transfer activity to the workload",
                "Distinguish an intended transfer from unexplained host activity",
                "Compare transfer logs at the recorded timestamps; repeat the same transfer "
                "and include idle time. Host rates cannot identify the originating process.",
            )
        elif kind == "cpu_recovery":
            action, benefit, verify = (
                "Compare the CPU burst with the workload timeline",
                "Avoid treating a recovered burst as a continuing bottleneck",
                "Repeat the same action and compare burst duration and late CPU "
                "against this capture.",
            )
        else:
            action, benefit, verify = (
                "Capture the CPU workload boundary and recovery",
                "Determine whether demand ends with the requested work",
                "Include idle time before and after the same operation; compare "
                "CPU phase means and continuous high-CPU duration.",
            )
        recommendations.append(
            {
                "priority": "medium",
                "text": action,
                "reasoning": pattern["text"],
                "expected_benefit": benefit,
                "verification_steps": [verify],
                "fact_ids": pattern["fact_ids"],
            }
        )
    network = [
        a
        for a in anomalies
        if any("network" in m or "upload" in m or "download" in m for m in a.get("metrics", []))
    ]
    if network:
        recommendations.append(
            {
                "priority": "high"
                if any(a["severity"] in ("High", "Critical") for a in network)
                else "medium",
                "text": "Compare host network findings with known transfers",
                "reasoning": f"{len(network)} stored network-related findings in this capture; "
                f"host traffic cannot identify an application.",
                "expected_benefit": "Distinguish intended transfers "
                "from activity needing further diagnosis",
                "verification_steps": [
                    "Compare the finding timestamps with authorized transfer logs, "
                    "then repeat a bounded capture with the transfer paused by the user."
                ],
                "fact_ids": [],
            }
        )
    if not recommendations:
        recommendations.append(
            {
                "priority": "low",
                "text": "Establish a comparable workload baseline"
                if profile.get("sample_count", 0) >= 9
                else "Record a longer representative capture",
                "reasoning": "No specific temporal pattern was established in the available "
                "window; this does not prove absence of a problem.",
                "expected_benefit": "Improve comparison without speculative tuning",
                "verification_steps": [
                    "Capture the same operation with idle time around it and compare "
                    "measurements and existing anomaly findings."
                ],
                "fact_ids": [],
            }
        )
    return recommendations


def validate_claims(conclusion, evidence):
    """Fail closed on fabricated structured facts, numbers and diagnostic quotations.

    Free-form causal meaning cannot be certified; legacy claims retain provenance
    labels. Unsupported claims are quarantined, never silently promoted to facts.
    """
    successful = {e["evidence_id"]: e for e in evidence if e.get("status") == "completed"}
    results = []
    for section in ("observations", "hypotheses", "recommendations"):
        for index, claim in enumerate(getattr(conclusion, section)):
            if not set(claim.evidence_ids).issubset(successful):
                raise ValueError("AI conclusion referenced unavailable or invented evidence")
            facts = {
                f["id"]: (f, ref)
                for ref in claim.evidence_ids
                for f in [
                    *successful[ref].get("intelligence", {}).get("facts", []),
                    *successful[ref].get("facts", []),
                ]
            }
            issues = []
            refs = list(claim.fact_ids)
            if section == "hypotheses":
                refs += claim.contradictory_fact_ids
            if any(ref not in facts or facts[ref][1] not in claim.evidence_ids for ref in refs):
                issues.append("Unknown fact or fact not present in cited evidence")
            for check in claim.measurements:
                entry = facts.get(check.fact_id)
                if not entry or entry[1] not in claim.evidence_ids or check.fact_id not in refs:
                    issues.append("Measurement fact was not retrieved from cited evidence")
                    continue
                actual = entry[0].get(check.field)
                if number(actual) is None or not isclose(
                    actual, check.value, rel_tol=1e-4, abs_tol=1e-4
                ):
                    issues.append("Measurement value disagrees with stored evidence")
            # Enhanced numeric statements must carry matching structured checks.
            # Unit conversions are checked against the original stored-unit value.
            statement = re.sub(r"\d{4}-\d\d-\d\dT[^\s]+", "", claim.text)
            for quote in claim.diagnostic_quotes:
                statement = statement.replace(quote.quote, "")
            numeric = re.findall(r"(?<![\w:])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", statement)
            verified = [c.value for c in claim.measurements]
            equivalents = list(verified)
            for check in claim.measurements:
                entry = facts.get(check.fact_id)
                if entry and str(entry[0].get("unit", "")).startswith("bytes"):
                    equivalents.extend(check.value / scale for scale in (1024, 1024**2, 1024**3))
            if any(
                not any(
                    isclose(float(v), known, rel_tol=0.005, abs_tol=0.005) for known in equivalents
                )
                for v in numeric
            ):
                issues.append("Numeric statement lacks a matching structured measurement check")
            for check in claim.diagnostic_quotes:
                item = successful.get(check.evidence_id, {})
                source = (
                    item.get("text", "")
                    if item.get("tool") == "read_authorized_log"
                    else str(item.get("findings", []))
                    if item.get("tool") == "run_security_scan"
                    else ""
                )
                if check.evidence_id not in claim.evidence_ids or check.quote not in source:
                    issues.append("Diagnostic quotation was not returned by the cited tool")
            # Definitive performance/security causes cannot be established by these tools.
            text = claim.text.lower()
            if re.search(
                r"\b(confirmed|proven|definitely|certainly)\b|\b(root cause is|caused by)\b", text
            ) and not re.search(
                r"\b(not|unconfirmed|unverified|may|might|possible|cannot|unknown|uncertain|unresolved)\b",
                text,
            ):
                issues.append("Definitive causation exceeds the diagnostic capabilities")
            results.append(
                {
                    "section": section,
                    "index": index,
                    "status": "withheld"
                    if issues
                    else "structured_checks_passed"
                    if claim.measurements or claim.diagnostic_quotes
                    else "provenance_only",
                    "issues": issues,
                    "fact_ids": claim.fact_ids,
                    "disclosure": "Structured values/quotes and provenance checked; free-text "
                    "interpretation remains unverified.",
                }
            )
    return results
