"""Presentation adapter for saved M7.3 evidence. No AI or scoring imports.

V3 composes the existing measured/statistical report with saved intelligence.
All score values/factors, interpretations, recommendations and ranks are copied,
not inferred again. Legacy PDF bytes and stored presentation documents are kept.
"""

import json
from copy import deepcopy

from app.reporting.presentation import (
    LABELS,
    MISSING,
    duration,
    label,
    metric_value,
    number,
    numeric,
    outcome,
    section,
    table,
    timestamp,
)

SCORES = {
    "data_quality": "Data Quality Score",
    "behavioural_confidence": "Behavioural Interpretation Confidence",
    "root_cause_evidence": "Root Cause Evidence Score",
}
PRIORITY = {"high": 0, "medium": 1, "low": 2}
TITLES = [
    "Intelligent Executive Summary",
    "AI Root Cause Analysis",
    "Performance & Event Timeline",
    "ML & Rule-Based Findings",
    "Prioritized Action Plan",
    "Diagnostic Coverage & Limitations",
    "Technical Appendix",
]


def transform(data, legacy):
    ai = data.get("investigation") or {}
    conclusion = ai.get("conclusion") or {}
    intelligence = conclusion.get("intelligence") or {}
    bound_id = ai.get("session_id") or ai.get("process_session_id") or ai.get("system_session_id")
    mismatched = bool(intelligence) and (
        ai.get("mode") != data["mode"] or bound_id != data["session"].get("id")
    )
    if mismatched:
        intelligence = {}
    if mismatched:
        conclusion = {}
    profile = intelligence.get("profile") or {}
    old = {part["number"]: part for part in legacy["sections"]}
    references = legacy["references"]
    aliases = {r["id"]: r["ref"] for r in references}
    for tool in ai.get("tools") or []:
        if tool.get("id") in aliases:
            aliases["tool:" + tool["id"]] = aliases[tool["id"]]

    def ref(identifier, kind="Saved intelligence fact"):
        if not identifier:
            return ""
        if identifier not in aliases:
            short = "F" + str(1 + sum(r["ref"].startswith("F") for r in references))
            references.append(
                {
                    "ref": short,
                    "id": identifier,
                    "type": kind,
                    "description": "Saved investigation evidence; not recomputed",
                }
            )
            aliases[identifier] = short
        return aliases[identifier]

    def human(text, metrics=False):
        text = str(text)
        if metrics:
            for key in sorted(LABELS, key=len, reverse=True):
                text = text.replace(key, label(key))
        for identifier in sorted(aliases, key=len, reverse=True):
            if len(identifier) >= 32 and identifier.count("-") == 4:
                text = text.replace(identifier, "[" + aliases[identifier] + "]")
        return text

    registry = {}
    for fact in [*(profile.get("facts") or []), *(intelligence.get("evidence_facts") or [])]:
        if isinstance(fact, dict) and fact.get("id") and fact.get("text"):
            registry.setdefault(fact["id"], fact)
            ref(fact["id"])

    scores = []
    for key, title in SCORES.items():
        saved = (intelligence.get("scores") or {}).get(key) or {}
        value = saved.get("value")
        valid = number(value) and 0 <= value <= 100
        scores.append(
            {
                "key": key,
                "label": title,
                "value": value if valid else None,
                "factors": deepcopy(saved.get("factors") or []) if valid else [],
                "cap": str(saved.get("cap") or "") if valid else "",
                "reference": aliases.get(ai.get("id"), ""),
                "detail": "Saved evidence support, not a probability."
                if valid
                else "Not available in this saved investigation; never estimated by the report.",
            }
        )
    disclosure = intelligence.get("score_disclosure") or (
        "Confidence scores are unavailable. Older, missing or unfinished investigations "
        "are not assigned substitute scores. Formatting never calls "
        "Gemini or recalculates confidence."
    )
    validation = {
        (c.get("section"), c.get("index")): c for c in intelligence.get("claim_validation") or []
    }

    def claim_item(claim, index, kind):
        refs = [
            aliases.get(identifier) or ref(identifier, "Referenced evidence")
            for identifier in claim.get("evidence_ids", [])
        ]
        support = [
            {"reference": ref(fid), "text": human(registry[fid]["text"], metrics=True)}
            for fid in dict.fromkeys(claim.get("fact_ids") or [])
            if fid in registry
        ]
        contrary = [
            {"reference": ref(fid), "text": human(registry[fid]["text"], metrics=True)}
            for fid in dict.fromkeys(claim.get("contradictory_fact_ids") or [])
            if fid in registry
        ]
        check = validation.get((kind, index), {})
        return {
            "title": "AI observation" if kind == "observations" else "Unverified hypothesis",
            "kind": "ai_observation" if kind == "observations" else "ai_hypothesis",
            "text": human(claim.get("text", "")),
            "reference": ", ".join(filter(None, refs)),
            "supporting": support,
            "contradictory": contrary,
            "uncertainties": list(claim.get("uncertainties") or []),
            "impact": str(
                claim.get("potential_impact")
                or "Potential impact is not established by the saved evidence."
            ),
            "detail": "Structured values or quotations checked; interpretation remains unverified."
            if check.get("status") == "structured_checks_passed"
            else "Evidence provenance only; free-text interpretation is unverified."
            + (
                f" Legacy model opinion: {claim['confidence']}; not a calculated score."
                if not intelligence and claim.get("confidence")
                else ""
            ),
        }

    observations = [
        claim_item(c, i, "observations") for i, c in enumerate(conclusion.get("observations") or [])
    ]
    raw_hypotheses = conclusion.get("hypotheses") or []
    order = []
    for rank in intelligence.get("hypothesis_ranking") or []:
        index = rank.get("index")
        if isinstance(index, int) and 0 <= index < len(raw_hypotheses) and index not in order:
            order.append(index)
    ranked = bool(order)
    order.extend(i for i in range(len(raw_hypotheses)) if i not in order)
    hypotheses = []
    for position, index in enumerate(order, 1):
        item = claim_item(raw_hypotheses[index], index, "hypotheses")
        item["title"] = (
            f"Rank {position}" if ranked else f"Saved hypothesis {position}"
        ) + " · unverified"
        hypotheses.append(item)

    actions, seen = [], set()
    sources = [
        (conclusion.get("recommendations") or [], "Saved AI recommendation"),
        (intelligence.get("recommendations") or [], "Saved evidence-led next step"),
    ]
    for values, source in sources:
        for item in values:
            text = str(item.get("text") or "")
            key = " ".join(text.lower().split())
            if not key or key in seen:
                continue
            seen.add(key)
            priority = item.get("priority") if item.get("priority") in PRIORITY else "not recorded"
            actions.append(
                {
                    "title": source,
                    "kind": "recommendation",
                    "text": human(text),
                    "priority": priority,
                    "badge": priority + " priority",
                    "reasoning": human(item.get("reasoning") or "Reasoning not recorded."),
                    "expected_benefit": human(
                        item.get("expected_benefit") or "Expected benefit not recorded."
                    ),
                    "verification_steps": [
                        human(step) for step in item.get("verification_steps") or []
                    ],
                    "reference": ", ".join(
                        filter(
                            None,
                            [
                                aliases.get(e) or ref(e, "Referenced evidence")
                                for e in [
                                    *(item.get("evidence_ids") or []),
                                    *(item.get("fact_ids") or []),
                                ]
                            ],
                        )
                    ),
                }
            )
    actions.sort(key=lambda action: PRIORITY.get(action["priority"], 3))

    executive = [old[1]["paragraphs"][0]]
    executive.extend(
        p
        for p in old[1]["paragraphs"]
        if p.startswith(("No samples", "No stored anomaly", "CPU or memory"))
        or "stored anomaly findings were recorded" in p
    )
    if mismatched:
        executive.append(
            "Saved intelligence belongs to a different capture/mode; scores "
            "and enhanced facts are not reused."
        )
    if intelligence.get("workload_context"):
        executive.append(
            "User-reported workload (unverified): " + str(intelligence["workload_context"])
        )
    executive.append(
        "No additional Gemini requests, scoring or diagnostic actions are "
        "performed to produce this report."
    )
    executive.append(
        "Saved AI investigation: "
        + outcome(ai.get("status"))
        + ". "
        + (
            "Saved interpretations follow; hypotheses remain unverified."
            if observations or hypotheses
            else "No saved AI root cause findings are available."
        )
    )
    executive.append(str(disclosure))
    root_score = next(s for s in scores if s["key"] == "root_cause_evidence")
    root_intro = [
        old[6]["paragraphs"][0],
        str(
            ai.get("reason")
            or (
                "Saved interpretations follow; hypotheses remain unverified."
                if observations or hypotheses
                else "No saved AI root cause findings are available."
            )
        ),
        "Root Cause Evidence Score (whole capture): "
        + (
            f"{root_score['value']:g}/100. "
            if root_score["value"] is not None
            else "Not available. "
        )
        + "This is not a per-hypothesis probability.",
        str(
            intelligence.get("ranking_method")
            or "No saved programmatic ranking; original hypothesis order is retained."
        ),
    ]
    comparison = table(
        "Root cause comparison",
        ["Rank", "Saved hypothesis", "Support", "Contradictions", "Remaining uncertainty"],
        [
            [
                str(i) if ranked else "—",
                item["text"][:180] + ("…" if len(item["text"]) > 180 else ""),
                ", ".join(s["reference"] for s in item["supporting"]) or "Not cited",
                ", ".join(s["reference"] for s in item["contradictory"]) or "Not cited",
                "; ".join(item["uncertainties"])[:180] or "Review saved evidence limits",
            ]
            for i, item in enumerate(hypotheses, 1)
        ],
    )

    pattern_items = [
        {
            "title": "Saved temporal pattern",
            "kind": "measured",
            "text": human(p["text"], metrics=True),
            "reference": ", ".join(ref(f) for f in p.get("fact_ids", [])),
        }
        for p in profile.get("patterns") or []
    ]
    relationships = table(
        "Saved cross-metric relationships",
        ["Measurements", "Observed association"],
        [
            [
                " / ".join(label(f) for f in r.get("metrics", [])),
                human(r["text"], metrics=True) + " [" + ref(r["id"]) + "]",
            ]
            for r in profile.get("relationships") or []
        ],
    )
    graphs = [
        {
            "name": "event_timeline",
            "title": "Capture & anomaly timeline",
            "reference": "S1",
            "scope": "Recorded capture window · UTC",
            "caption": "Requested window, stored sample times and included anomaly durations. "
            "At most 12 event lanes, prioritized by saved severity then shown chronologically; "
            "point events have no invented duration. Time thirds, when shown, "
            "are descriptive, not verified workload identity.",
        },
        *old[4]["graphs"],
    ]
    if not data["summary"].get("series") and not data.get("anomalies", {}).get("items"):
        graphs = []
    for graph in graphs[1:]:
        graph["caption"] += (
            " Shaded bands mark saved anomaly durations; dashed lines mark event starts."
        )
    counts = {}
    for finding in data.get("anomalies", {}).get("items", []):
        method = finding.get("method") or "Not recorded"
        counts[method] = counts.get(method, 0) + 1
    detector_rows = [
        [
            method,
            str(count),
            "Saved thresholds"
            if method == "Rule-Based"
            else "Original training baseline; statistical outliers, not causes"
            if method == "Isolation Forest"
            else "Saved detector output",
        ]
        for method, count in counts.items()
    ]
    baseline_tables = []
    for item in intelligence.get("baseline_explanations") or []:
        if not item.get("available"):
            baseline_tables.append(
                table(
                    "Original baseline unavailable",
                    ["Event", "Coverage"],
                    [
                        [
                            ref(item.get("anomaly_id"), "Saved investigation anomaly"),
                            str(item.get("reason") or MISSING),
                        ]
                    ],
                )
            )
            continue
        baseline_tables.append(
            table(
                "Original baseline feature deviations · "
                + ref(item.get("anomaly_id"), "Saved investigation anomaly"),
                ["Feature", "Observed", "Fitted mean", "Fitted scale", "Deviation"],
                [
                    [
                        label(d["feature"])
                        + (" *" if d.get("imputed_elsewhere_in_episode") else ""),
                        metric_value(d["feature"], d.get("observed")),
                        metric_value(d["feature"], d.get("baseline_mean")),
                        metric_value(d["feature"], d.get("baseline_scale")),
                        numeric(d.get("standardized_deviation"), 4),
                    ]
                    for d in item.get("deviations", [])
                ],
            )
        )
        baseline_tables[-1]["note"] = (
            timestamp(item.get("at"))
            + " · "
            + numeric(item.get("training_rows"), 0)
            + " fitted training rows. * Imputed elsewhere in the episode; "
            "the displayed observed value is not substituted. " + str(item.get("limitations") or "")
        )
    limitations = list(
        dict.fromkeys(
            [
                *old[9]["paragraphs"],
                *[str(s) for s in intelligence.get("limitations") or []],
                "Scores, hypotheses and baseline comparisons reflect the "
                "investigation's saved evidence. Later analytics reruns may "
                "differ; the original snapshots are preserved.",
            ]
        )
    )
    if mismatched:
        limitations.append(
            "Capture binding mismatch: enhanced intelligence was excluded. "
            "Review investigation provenance."
        )
    coverage_tables = [*old[7]["tables"], *old[9]["tables"]]
    if profile:
        coverage_tables.insert(
            0,
            table(
                "Saved investigation measurement coverage",
                ["Factor", "Recorded value"],
                [
                    ["Stored samples", numeric(profile.get("sample_count"), 0)],
                    [
                        "Covered / capture time",
                        duration(profile.get("covered_seconds"))
                        + " / "
                        + duration(profile.get("duration_seconds")),
                    ],
                    ["Gaps", numeric(profile.get("gap_count"), 0)],
                    ["Out-of-window samples", numeric(profile.get("invalid_timestamp_count"), 0)],
                    ["Investigation capture end", timestamp(profile.get("stopped_at"))],
                ],
            ),
        )
    appendix = old[10]
    appendix_tables = [*old[2]["tables"], *old[3]["tables"], *appendix["tables"]]
    appendix_tables.append(
        table(
            "Saved score methodology and factors",
            ["Score / factor", "Earned / possible", "Saved explanation"],
            [
                [
                    score["label"] + " / " + str(f.get("name", "")),
                    f"{f.get('earned', MISSING)} / {f.get('possible', MISSING)}",
                    str(f.get("explanation", "")),
                ]
                for score in scores
                for f in score["factors"]
            ],
        )
    )
    appendix_tables.append(
        table(
            "Saved score caps",
            ["Score", "Saved cap explanation"],
            [[s["label"], s["cap"]] for s in scores if s["cap"]],
        )
    )
    appendix_tables.append(
        table(
            "Saved intelligence fact index",
            ["Ref", "Identifier", "Original saved fact"],
            [[ref(fid), fid, str(fact["text"])] for fid, fact in registry.items()],
        )
    )
    appendix_tables.append(
        table(
            "Rule configuration",
            ["Parameter", "Saved value"],
            [
                [key, str(value)]
                for key, value in (data.get("analysis", {}).get("config") or {}).items()
            ],
        )
    )
    appendix_tables.append(
        table(
            "Diagnostic audit",
            ["Ref", "Started / ended", "Validated input / result status"],
            [
                [
                    aliases.get(t.get("id"), ""),
                    timestamp(t.get("started_at")) + " / " + timestamp(t.get("ended_at")),
                    json.dumps(t.get("arguments") or {}, ensure_ascii=False)
                    + " · "
                    + outcome(t.get("status")),
                ]
                for t in ai.get("tools") or []
            ],
        )
    )
    withheld = intelligence.get("withheld_claims") or []
    appendix_tables.append(
        table(
            "Withheld claims · audit only, excluded from findings",
            ["Section", "Original claim", "Failed check"],
            [
                [
                    str(c.get("section", "")),
                    str(c.get("text", "")),
                    "; ".join(c.get("issues") or []),
                ]
                for c in withheld
            ],
        )
    )
    for entry in appendix_tables:
        if entry["title"] == "Evidence reference index":
            entry["rows"] = [[r["ref"], r["type"], str(r["id"])] for r in references]
    appendix_tables.append(
        table(
            "Original baseline provenance",
            ["Event", "Original model", "Saved context"],
            [
                [
                    ref(item.get("anomaly_id"), "Saved investigation anomaly"),
                    str(item.get("model_id") or MISSING),
                    timestamp(item.get("at"))
                    + " · "
                    + numeric(item.get("training_rows"), 0)
                    + " training rows · "
                    + str(item.get("limitations") or item.get("reason") or ""),
                ]
                for item in intelligence.get("baseline_explanations") or []
            ],
        )
    )
    for entry in appendix_tables:
        if entry["title"] == "Evidence reference index":
            entry["rows"] = [[r["ref"], r["type"], str(r["id"])] for r in references]
    primary = {"cpu_percent", "rss_bytes" if data["mode"] == "process" else "ram_used_bytes"}
    if data["mode"] == "system":
        primary.update(("upload_bytes_per_second", "download_bytes_per_second"))
    for finding in data.get("anomalies", {}).get("items", []):
        primary.update(finding.get("metrics") or [])
    for relationship in profile.get("relationships") or []:
        primary.update(relationship.get("metrics") or [])
    secondary_graphs = [
        g for g in graphs if g["name"] != "event_timeline" and g["name"] not in primary
    ]
    graphs = [g for g in graphs if g["name"] == "event_timeline" or g["name"] in primary]
    summary_items = []
    for item, title in [(item, "Key saved AI observation") for item in observations[:1]] + [
        (item, "Top recommendation") for item in actions[:1]
    ]:
        summary_items.append(
            {
                "title": title,
                "text": item["text"][:240] + ("…" if len(item["text"]) > 240 else ""),
                "reference": item["reference"],
                "priority": item.get("priority"),
                "badge": item.get("badge"),
                "detail": "See the corresponding detailed section for evidence and verification.",
            }
        )
    sections = [
        section(
            1,
            TITLES[0],
            paragraphs=executive,
            cards=old[3]["cards"][:3],
            scores=scores,
            items=summary_items,
        ),
        section(
            2,
            TITLES[1],
            paragraphs=root_intro,
            tables=[comparison],
            items=hypotheses + observations,
        ),
        section(
            3,
            TITLES[2],
            paragraphs=[
                "Graphs show original capture measurements only. Duration bands "
                "show saved detector events, not confirmed incidents. Missing "
                "values are never replaced by zero.",
                "Saved phase means and relationships are descriptive evidence; no "
                "workload transition or causal link is inferred by formatting. "
                "Additional measured graphs are preserved in the Technical Appendix.",
            ],
            graphs=graphs,
            tables=[relationships],
            items=pattern_items,
        ),
        section(
            4,
            TITLES[3],
            paragraphs=[
                *old[5]["paragraphs"],
                "Original fitted baseline deviations are not feature importance "
                "or causal contributions. Imputed/unavailable values remain "
                "disclosed in saved evidence.",
            ],
            tables=[
                table(
                    "Detector comparison · included events",
                    ["Detector", "Count", "Basis"],
                    detector_rows,
                ),
                *baseline_tables,
            ],
            items=old[5]["items"],
        ),
        section(
            5,
            TITLES[4],
            paragraphs=[
                "Only saved recommendations are listed. Priority belongs to the "
                "saved source; reports do not execute or approve actions."
            ]
            + (
                []
                if actions
                else [
                    "No saved action plan is available. Investigate explicitly and "
                    "regenerate to include its recommendations; no generic plan is substituted."
                ]
            ),
            items=actions,
        ),
        section(
            6,
            TITLES[5],
            paragraphs=[str(disclosure), *limitations],
            tables=coverage_tables,
            items=old[7]["items"],
        ),
        section(
            7,
            TITLES[6],
            paragraphs=[
                paragraph.replace(
                    "UUIDs and internal metric names are intentionally confined to this appendix.",
                    "Original identifiers and full metric names are indexed here; AI "
                    "quotations are preserved in the body.",
                )
                for paragraph in appendix["paragraphs"]
            ]
            + [
                "Score methodology version: " + str(intelligence.get("version") or MISSING),
                "Full redacted source records and detector/model metadata remain "
                "available in the expandable dashboard evidence. CSV retains the "
                "original measurements.",
            ],
            tables=appendix_tables,
            graphs=secondary_graphs,
            items=appendix["items"],
        ),
    ]
    return {
        **legacy,
        "schema_version": 3,
        "title": "Intelligent Performance Report",
        "references": references,
        "sections": sections,
    }
