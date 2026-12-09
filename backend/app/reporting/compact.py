"""One concise, adaptive report format. Detailed evidence stays in saved records.

No provider, detector, score calculation or free-text AI inference is invoked.
"""

import re
from copy import deepcopy

from app.reporting.consolidation import group_rows, ref_list
from app.reporting.presentation import (
    byte_value,
    label,
    metric_value,
    number,
    numeric,
    section,
    table,
)

TITLES = [
    "Intelligent Executive Summary",
    "AI Findings and Root Cause Analysis",
    "Prioritized Action Plan",
    "Performance Trends and Anomaly Timeline",
    "Consolidated ML and Rule-Based Findings",
    "Key Statistics and Diagnostic Limitations",
]


def readable(text):
    """Display generated numeric descriptions; never alter quoted AI prose."""

    def converted(match):
        value = float(match[1])
        return byte_value(value, bool(match[2]))

    text = re.sub(r"([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s+bytes(/s)?\b", converted, str(text))
    text = re.sub(r"([-+]?\d+(?:\.\d+)?[eE][-+]?\d+)", lambda m: numeric(float(m[0]), 2), text)
    return re.sub(r"(?<![\w.])[-+]?\d+\.\d{3,}(?![\w.])", lambda m: numeric(float(m[0]), 2), text)


def unique(values):
    return list(dict.fromkeys(str(value) for value in values if value))


def action_intent(text):
    """Conservative guards: similar words cannot erase direction, scope or quantities."""
    words = re.findall(r"[a-z]+", text.lower().replace("n't", " not"))
    modifiers = {
        "not",
        "no",
        "never",
        "avoid",
        "without",
        "stop",
        "start",
        "increase",
        "decrease",
        "reduce",
        "lower",
        "raise",
        "disable",
        "enable",
        "above",
        "below",
    }
    targets = {"cpu", "memory", "ram", "network", "disk", "threads", "io"}
    return (
        words[0] if words else "",
        frozenset(words) & modifiers,
        frozenset(words) & targets,
        tuple(re.findall(r"[-+]?\d+(?:\.\d+)?", text)),
    )


def short_fact(fact):
    field = fact.get("metric") or fact.get("feature")
    if field and number(fact.get("first")) and number(fact.get("last")):
        text = (
            label(field)
            + ": "
            + metric_value(field, fact["first"])
            + " → "
            + metric_value(field, fact["last"])
        )
        if number(fact.get("max")) and fact["max"] not in (fact["first"], fact["last"]):
            text += "; peak " + metric_value(field, fact["max"])
        return text
    if fact.get("kind") == "relationship":
        return (
            " / ".join(label(f) for f in fact.get("metrics", []))
            + ": r="
            + numeric(fact.get("correlation"), 2)
            + "; association, not causation"
        )
    if field and number(fact.get("observed")):
        return (
            label(field)
            + ": "
            + metric_value(field, fact["observed"])
            + " vs baseline "
            + metric_value(field, fact.get("baseline_mean"))
        )
    return readable(fact.get("text", "Saved evidence"))


def action_plan(data, v3):
    """Merge overlapping saved actions only with matching evidence and intent.

    Preserve all distinct reasoning, benefits and verification steps; do not use
    semantic similarity alone to conflate unrelated recommendations.
    """
    ai = data.get("investigation") or {}
    conclusion = ai.get("conclusion") or {}
    intelligence = conclusion.get("intelligence") or {}
    raw = [
        *((item, False) for item in conclusion.get("recommendations") or []),
        *((item, True) for item in intelligence.get("recommendations") or []),
    ]
    actions = []
    for item, deterministic in raw:
        text = str(item.get("text") or "")
        if not text:
            continue
        facts = set(item.get("fact_ids") or [])
        words = set(re.findall(r"[a-z]+", text.lower())) - {
            "the",
            "a",
            "with",
            "and",
            "to",
            "of",
            "for",
            "this",
            "same",
        }
        match = None
        for action in actions:
            same_text = " ".join(text.lower().split()) == action["normalized"]
            overlap = words & action["words"]
            if same_text or (
                facts
                and facts & action["facts"]
                and action_intent(text) == action_intent(action["text"])
                and len(overlap) >= 3
                and len(overlap) / max(1, len(words | action["words"])) >= 0.55
            ):
                match = action
                break
        if match is None:
            match = {
                "text": text,
                "normalized": " ".join(text.lower().split()),
                "words": words,
                "facts": facts,
                "reasoning": [],
                "benefit": [],
                "steps": [],
                "priority": "not recorded",
                "evidence_ids": set(),
            }
            actions.append(match)
        match["facts"].update(facts)
        match["evidence_ids"].update(item.get("evidence_ids") or [])
        for key, source in (("reasoning", "reasoning"), ("benefit", "expected_benefit")):
            if item.get(source):
                if str(item[source]) in match[key]:
                    continue
                value = readable(item[source]) if deterministic else str(item[source])
                match[key] = unique([*match[key], value])
        match["steps"] = unique([*match["steps"], *(item.get("verification_steps") or [])])
        priority = item.get("priority", "not recorded")
        rank = {"high": 0, "medium": 1, "low": 2}
        if rank.get(priority, 3) < rank.get(match["priority"], 3):
            match["priority"] = priority
    aliases = {r["id"]: r["ref"] for r in v3["references"]}
    aliases.update(
        {"tool:" + r["id"]: r["ref"] for r in v3["references"] if r["type"] == "Diagnostic record"}
    )
    actions.sort(key=lambda a: {"high": 0, "medium": 1, "low": 2}.get(a["priority"], 3))
    for i, action in enumerate(actions, 1):
        action["ref"] = f"R{i}"
        action["reference"] = ", ".join(
            unique(
                aliases.get(f) for f in [*sorted(action["facts"]), *sorted(action["evidence_ids"])]
            )
        ) or aliases.get(ai.get("id"), "Not cited")
    return actions


def transform(data, v3):
    ai = data.get("investigation") or {}
    conclusion = ai.get("conclusion") or {}
    intelligence = conclusion.get("intelligence") or {}
    bound = ai.get("session_id") or ai.get("process_session_id") or ai.get("system_session_id")
    if intelligence and (ai.get("mode") != data["mode"] or bound != data["session"].get("id")):
        intelligence, conclusion = {}, {}
    profile = intelligence.get("profile") or {}
    parts = {p["title"]: p for p in v3["sections"]}
    old = v3["sections"]
    metrics = data["summary"].get("metrics") or {}
    aliases = {r["id"]: r["ref"] for r in v3["references"]}
    registry = {
        f["id"]: f
        for f in [*(profile.get("facts") or []), *(intelligence.get("evidence_facts") or [])]
        if f.get("id")
    }
    actions = action_plan({**data, "investigation": {**ai, "conclusion": conclusion}}, v3)
    action_rows = [
        [
            a["ref"] + " · " + a["priority"],
            a["text"],
            "Reason: "
            + ("; ".join(a["reasoning"]) or "Not recorded")
            + "\nBenefit: "
            + ("; ".join(a["benefit"]) or "Not recorded"),
            "\n".join(a["steps"]) or "Not recorded",
            a["reference"],
        ]
        for a in actions
    ]
    root = parts["AI Root Cause Analysis"]
    hypotheses = [item for item in root["items"] if item.get("kind") == "ai_hypothesis"]
    # Preserve saved rank order; display the leading hypotheses, not a new ranking.
    selected = hypotheses[:3]
    root_rows, used = [], set()
    for item in selected:
        support = [e["reference"] for e in item.get("supporting", [])]
        contrary = [e["reference"] for e in item.get("contradictory", [])]
        used.update(support + contrary)
        verify = [
            a["ref"] for a in actions if any(aliases.get(fid) in support for fid in a["facts"])
        ]
        root_rows.append(
            [
                item["title"] + "\n" + item["text"],
                "Supports: "
                + (", ".join(support) or item["reference"] or "Not cited")
                + "\nContradicts: "
                + (", ".join(contrary) or "Not cited"),
                "; ".join(item.get("uncertainties") or []) or "Uncertainty not recorded",
                (
                    item.get("impact")
                    if item.get("impact")
                    and not item["impact"].startswith("Potential impact is not established")
                    else "Impact not measured"
                )
                + "\nVerify: "
                + (", ".join(verify) or "Steps not saved"),
            ]
        )
    observations = [item for item in root["items"] if item.get("kind") == "ai_observation"]
    supported = [o for o in observations if o.get("supporting")]
    observation_text = unique(
        item["text"] + (" [" + item["reference"] + "]" if item["reference"] else "")
        for item in (supported or observations)[:2]
    )
    for item in observations:
        if item in (supported or observations)[:2]:
            used.update(e["reference"] for e in item.get("supporting", []))
    for action in actions:
        used.update(aliases.get(fid) for fid in action["facts"])
    pattern_text = []
    for pattern in (profile.get("patterns") or [])[:3]:
        refs = [aliases[f] for f in pattern.get("fact_ids", []) if f in aliases]
        used.update(refs)
        text = readable(pattern.get("text", ""))
        for field in sorted(metrics, key=len, reverse=True):
            text = text.replace(field, label(field))
        pattern_text.append(
            "Measured pattern: " + text + (" [" + ", ".join(refs) + "]" if refs else "")
        )
    evidence_rows = [
        [aliases[fid], short_fact(fact)]
        for fid, fact in registry.items()
        if aliases.get(fid) in used
    ]
    baseline_groups = {}
    for comparison in intelligence.get("baseline_explanations") or []:
        if not comparison.get("available"):
            continue
        for deviation in (comparison.get("deviations") or [])[:3]:
            field = deviation["feature"]
            key = (field, deviation.get("baseline_mean"), deviation.get("baseline_scale"))
            entry = baseline_groups.setdefault(key, {"observed": [], "deviations": [], "refs": []})
            if number(deviation.get("observed")):
                entry["observed"].append(deviation["observed"])
            if number(deviation.get("standardized_deviation")):
                entry["deviations"].append(deviation["standardized_deviation"])
            entry["refs"].append(aliases.get(comparison.get("anomaly_id"), "Not cited"))
    ml = []
    for (field, mean, _scale), entry in baseline_groups.items():

        def value_range(values, formatter):
            if not values:
                return "Not available"
            low, high = min(values), max(values)
            return formatter(low) + (" → " + formatter(high) if low != high else "")

        ml.append(
            [
                label(field),
                value_range(entry["observed"], lambda v, field=field: metric_value(field, v)),
                metric_value(field, mean),
                value_range(entry["deviations"], lambda v: numeric(v, 2)),
                ref_list(entry["refs"]) or ", ".join(unique(entry["refs"])),
            ]
        )
    stats = []
    for field, value in metrics.items():
        stats.append(
            [
                label(field) + (" [" + aliases[field] + "]" if field in aliases else ""),
                metric_value(field, value.get("mean")),
                metric_value(field, value.get("max")),
                metric_value(field, value.get("p95")),
                str(value.get("count", 0)) + " / " + str(data["summary"].get("sample_count", 0)),
            ]
        )
    coverage = next(
        (t for t in old[5]["tables"] if t["title"] == "Diagnostic outcomes"),
        table("Diagnostic outcomes", [], []),
    )
    coverage_rows = [[row[0] + " · " + row[1], row[2], row[3]] for row in coverage["rows"]]
    scores = deepcopy(old[0]["scores"])
    methodology = [
        [
            s["label"],
            "Not available"
            if s["value"] is None
            else "; ".join(f"{f['name']}: {f['earned']}/{f['possible']}" for f in s["factors"])
            + (". " + s["cap"] if s["cap"] else ""),
        ]
        for s in scores
    ]
    limitations = [
        "Measurements cover the recorded backend capture only. AI "
        "hypotheses and correlations are not confirmed causes or measured "
        "service impact.",
        "No new Gemini request, score calculation or action is performed "
        "by reporting. Full source records, omitted hypotheses and "
        "technical metadata remain in the dashboard; CSV retains measured values.",
    ]
    for note in data.get("limitations") or []:
        if any(
            word in note.lower()
            for word in (
                "incomplete",
                "failed",
                "no samples",
                "unavailable",
                "partial",
                "showing",
                "downsample",
            )
        ):
            limitations.append(note)
    limitations.extend(intelligence.get("limitations") or [])
    limitations.extend(old[5]["paragraphs"])
    # Keep actionable capture-specific limits; avoid repeating permanent scope boilerplate.
    limitations = unique(
        note
        for note in limitations
        if not str(note).startswith(
            (
                "Phase means are",
                "Patterns describe",
                "No per-process network",
                "Deterministic evidence-support",
                "Verification checks data availability",
                "Average means",
                "AI findings reflect",
                "No health score",
            )
        )
    )
    limitations.append(
        "Diagnostics verify data availability, not a cause or remediation. "
        "Means and percentiles exclude missing readings; saved AI evidence "
        "may predate later analysis."
    )
    withheld = intelligence.get("withheld_claims") or []
    if withheld:
        issues = unique(issue for c in withheld for issue in c.get("issues", []))
        limitations.append(
            f"{len(withheld)} AI claims were withheld by evidence validation: "
            + "; ".join(issues)
            + ". Original claims and checks are in the dashboard audit."
        )
    baseline_note = (
        "Baseline scales away compares each observation with its fitted mean and scale; "
        "positive is above, negative below. These deviations describe differences, not "
        "causes or feature importance. Unavailable statistics are never reconstructed."
    )
    graphs = [
        {
            "name": "event_timeline",
            "title": "Anomaly timeline",
            "reference": "S1",
            "scope": "Recorded window · UTC",
            "caption": "Grouped event lanes show actual intervals and counts; gaps "
            "between events are not sustained activity. G references map to "
            "the consolidated findings. Up to 12 groups are shown, in saved severity order.",
        }
    ]
    if metrics.get("cpu_percent", {}).get("count") or metrics.get(
        "rss_bytes" if data["mode"] == "process" else "ram_used_bytes", {}
    ).get("count"):
        graphs.append(
            {
                "name": "resource_summary",
                "title": "CPU and memory",
                "reference": "S1",
                "scope": "Original capture measurements",
                "caption": "Aligned resource trends; missing readings and real sampling gaps "
                "remain breaks. Related metrics use separate labelled axes, not "
                "normalized values.",
            }
        )
    rate_sets = (
        [("network_rates", ["upload_bytes_per_second", "download_bytes_per_second"])]
        if data["mode"] == "system"
        else [("process_io_rates", ["io_read_bytes_per_second", "io_write_bytes_per_second"])]
    )
    rate_sets.append(("disk_rates", ["disk_read_bytes_per_second", "disk_write_bytes_per_second"]))
    for name, fields in rate_sets:
        if any(metrics.get(f, {}).get("count") and metrics[f].get("max", 0) > 0 for f in fields):
            if name == "disk_rates" and not any(
                any(f in a.get("metrics", []) for f in fields)
                for a in data.get("anomalies", {}).get("items", [])
            ):
                continue
            graphs.append(
                {
                    "name": name,
                    "title": "Network transfer rates"
                    if name == "network_rates"
                    else "Disk rates"
                    if name == "disk_rates"
                    else "Application I/O rates",
                    "reference": "S1",
                    "scope": "System aggregates"
                    if data["mode"] == "system"
                    else "Selected process",
                    "caption": "Related rates share units and time, with a labelled legend. "
                    "Individual metric PNGs remain downloadable.",
                }
            )
    if not data["summary"].get("series"):
        graphs = []
    summary = [
        p
        for p in old[0]["paragraphs"]
        if not p.startswith(
            (
                "No additional Gemini",
                "Confidence scores are unavailable",
                "Deterministic evidence-support",
            )
        )
    ]
    summary.append(
        "Scores describe saved evidence support, not probabilities. "
        "Unavailable is not zero. Recommendations and hypotheses are "
        "unverified until their saved verification steps are completed."
    )
    top = [
        {
            "title": "Priority " + a["priority"] + " · " + a["ref"],
            "text": a["text"],
            "reference": a["reference"],
        }
        for a in actions[:2]
    ]
    relationship_text = unique(
        readable(r.get("text", "")) for r in profile.get("relationships") or []
    )[:2]
    # Short reference key, not UUID/hash/fact dumps. Complete index stays in records.
    refs = [
        [r["ref"], r["description"]]
        for r in v3["references"]
        if r["ref"].startswith(("S", "D", "I", "E"))
    ]
    sections = [
        section(1, TITLES[0], paragraphs=summary, cards=old[0]["cards"], scores=scores, items=top),
        section(
            2,
            TITLES[1],
            paragraphs=pattern_text
            + observation_text
            + (
                [
                    "No saved AI hypotheses are available; measurements below do not "
                    "establish a cause."
                ]
                if not hypotheses
                else []
            )
            + [
                f"Showing {len(selected)} of {len(hypotheses)} saved hypotheses in "
                f"their original rank order. Missing contradiction evidence does "
                f"not confirm a cause."
            ],
            tables=[
                table(
                    "Saved hypotheses",
                    ["Hypothesis / saved rank", "Evidence", "Uncertainty", "Impact / verification"],
                    root_rows,
                ),
                table(
                    "Evidence at a glance",
                    ["Ref", "Recorded support or counter-evidence"],
                    evidence_rows,
                ),
            ],
            items=[],
        ),
        section(
            3,
            TITLES[2],
            paragraphs=[
                "Priorities and steps come from saved recommendations. Matching "
                "actions combine their distinct reasons, benefits and checks; no "
                "action executes from this report."
            ]
            + (
                []
                if actions
                else [
                    "No session-specific recommendations were saved. "
                    "Review available evidence or start an investigation explicitly."
                ]
            ),
            tables=[
                table(
                    "Prioritized actions",
                    [
                        "Action / priority",
                        "Recommendation",
                        "Reasoning / benefit",
                        "Verification",
                        "Evidence",
                    ],
                    action_rows,
                )
            ]
            if actions
            else [],
            items=[],
        ),
        section(4, TITLES[3], paragraphs=relationship_text, graphs=graphs),
        section(
            5,
            TITLES[4],
            paragraphs=[
                f"{data.get('anomalies', {}).get('total', 0)} saved anomalies; "
                f"{len(data.get('anomalies', {}).get('items', []))} included. "
                f"Group counts sum to included events; events sharing a detector, "
                f"severity, kind and metric set are consolidated.",
                baseline_note,
            ],
            tables=[
                table(
                    "Consolidated findings",
                    [
                        "Group / finding / detector",
                        "Severity",
                        "Count",
                        "Event starts / longest duration",
                        "Evidence",
                    ],
                    group_rows(data),
                ),
                table(
                    "Leading baseline deviations",
                    ["Feature", "Observed", "Baseline mean", "Baseline scales away", "Events"],
                    ml,
                ),
            ],
        ),
        section(
            6,
            TITLES[5],
            paragraphs=limitations
            + ["Saved scoring methodology: " + str(intelligence.get("version") or "Not available")],
            tables=[
                table(
                    "Essential statistics",
                    ["Metric", "Mean", "Peak", "P95", "Available samples"],
                    stats,
                ),
                table(
                    "Diagnostic coverage", ["Source", "Outcome", "Recorded coverage"], coverage_rows
                ),
                table(
                    "Confidence methodology summary", ["Saved score", "Factors / cap"], methodology
                ),
                table("Evidence reference key", ["Ref", "Source"], refs),
            ],
        ),
    ]
    return {**v3, "schema_version": 4, "sections": sections}
