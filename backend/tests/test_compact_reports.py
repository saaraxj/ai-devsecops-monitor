"""Synthetic 76-second captures; real presentation/PDF/PNG rendering, no live AI."""

import copy
import io
import json
import os
from datetime import timedelta
from pathlib import Path

import pytest
from pypdf import PdfReader
from test_intelligence import START, evidence, fixture

from app.agents.intelligence import assess, baseline_explanation, capture_profile
from app.analytics.statistics import prepare, summarize
from app.reporting.compact import action_plan
from app.reporting.consolidation import event_groups, group_rows
from app.reporting.intelligent import transform as previous_presentation
from app.reporting.presentation import build_legacy_presentation, build_presentation
from app.reporting.render import RENDER_LOCK, charts, pdf_bytes


def capture(mode, count=12):
    session, rows = fixture("spike", mode, count=77)
    session["stopped_at"] = rows[-1]["timestamp"]  # Exactly 76 seconds.
    session["id"] = "fixture"
    if mode == "system":
        for row in rows:
            row.update(ram_total_bytes=1024**3, ram_available_bytes=924 * 1024**2)
    memory = "rss_bytes" if mode == "process" else "ram_used_bytes"
    findings = []
    for i in range(count):
        start = START + timedelta(seconds=20 + (i % 12) * 0.35)
        ml = i % 3 == 0
        findings.append(
            {
                "id": f"saved-event-{i}",
                "kind": "sustained_cpu" if not ml else "multivariate_outlier",
                "method": "Isolation Forest" if ml else "Rule-Based",
                "severity": "High",
                "timestamp": start.isoformat(),
                "ended_at": (start + timedelta(seconds=0.3)).isoformat(),
                "metrics": ["cpu_percent", memory] if ml else ["cpu_percent"],
                "evidence": {
                    **({"threshold": 85} if not ml else {}),
                    "observed": {"cpu_percent": [95, 95]},
                    "sample_count": 2,
                    "model_id": "original-baseline",
                    "feature_values_at_minimum_score": {"cpu_percent": 95, memory: 100 * 1024**2},
                },
            }
        )
    profile = capture_profile(rows, mode, session, now=START + timedelta(seconds=76))
    ev = evidence(profile, findings)
    ev[0].update(sample_count=len(rows), analysis_status="complete")
    ev[1]["total"] = len(findings)
    ev[1]["baseline_explanations"] = [
        baseline_explanation(
            a,
            {
                "features": ["cpu_percent", memory],
                "scaler_mean": [12, 100 * 1024**2],
                "scaler_scale": [2, 1024**2],
                "training_rows": 77,
            },
        )
        for a in findings
        if a["method"] == "Isolation Forest"
    ]
    intel = assess(profile, ev, {"mode": mode, "session_id": "fixture"})
    intel["hypothesis_ranking"] = [{"index": 0, "support_balance": 0}]
    conclusion = {
        "intelligence": intel,
        "observations": [
            {
                "text": "Recorded CPU activity included a brief burst followed by recovery.",
                "fact_ids": ["metric:cpu_percent"],
                "evidence_ids": ["tool:metrics"],
            }
        ],
        "hypotheses": [
            {
                "text": "The brief CPU burst may match a bounded workload; "
                "latency was not captured.",
                "fact_ids": ["metric:cpu_percent"],
                "contradictory_fact_ids": [f"metric:{memory}"],
                "evidence_ids": ["tool:metrics"],
                "uncertainties": ["Workload boundaries were not supplied."],
                "potential_impact": "Task latency was not measured.",
            }
        ],
        "recommendations": copy.deepcopy(intel["recommendations"]),
    }
    return {
        "mode": mode,
        "generated_at": (START + timedelta(seconds=80)).isoformat(),
        "session": session,
        "summary": summarize(prepare(rows, mode, 3), mode, session),
        "analysis": {
            "status": "complete",
            "config": {},
            "ml_status": {"ready": True, "inference": "complete"},
        },
        "anomalies": {"total": count, "items": findings, "limit": 500},
        "storage": [],
        "latest_metrics": rows[-1],
        "limitations": [],
        "investigation": {
            "id": "saved-investigation",
            "mode": mode,
            "session_id": "fixture",
            "status": "completed",
            "conclusion": conclusion,
            "tools": [
                {
                    "id": "metrics",
                    "name": "get_session_metrics",
                    "status": "completed",
                    "result": ev[0],
                },
                {
                    "id": "anomalies",
                    "name": "get_session_anomalies",
                    "status": "completed",
                    "result": ev[1],
                },
            ],
        },
    }


@pytest.mark.parametrize("mode", ["process", "system"])
@pytest.mark.parametrize("count", [0, 2, 12, 96])
def test_adaptive_pdf_length_counts_traceability_and_saved_evidence(mode, count):
    data = capture(mode, count)
    original = copy.deepcopy(data)
    doc = build_presentation(data)
    assert data == original
    assert len(doc["sections"]) == 6 and doc["sections"][2]["title"] == "Prioritized Action Plan"
    groups = event_groups(data)
    assert sum(len(g["members"]) for g in groups) == count
    assert {ref for g in groups for ref in g["refs"]} == {f"A{i + 1}" for i in range(count)}
    assert len(group_rows(data)) <= 2
    actions = doc["sections"][2]["tables"][0]["rows"]
    assert all(row[2].count("CPU peak") <= 1 for row in actions)
    scores = doc["sections"][0]["scores"]
    intel = data["investigation"]["conclusion"]["intelligence"]
    assert all(s["value"] == intel["scores"][s["key"]]["value"] for s in scores)
    ml = doc["sections"][4]["tables"][1]["rows"]
    assert len(ml) <= 2  # Same fitted baseline/feature consolidated across events.
    if count:
        assert "41.5" in str(ml)  # (95-12)/2 from saved original baseline statistics.
    with RENDER_LOCK:
        figures = charts(data)
        compact = pdf_bytes({**data, "presentation": doc}, figures)
    reader = PdfReader(io.BytesIO(compact))
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert all(section["title"] in text for section in doc["sections"])
    assert all(len(p.extract_text()) > 100 for p in reader.pages)
    assert "cpu_percent" not in text and "saved-event-" not in text
    assert "Saved intelligence fact index" not in text and "Rule configuration" not in text
    assert not __import__("re").search(r"\d\.\d+e[+-]\d+", text)
    assert len(reader.pages) <= 8
    if count == 12:
        old = previous_presentation(data, build_legacy_presentation(data))
        with RENDER_LOCK:
            previous = pdf_bytes({**data, "presentation": old}, figures)
        old_pages = len(PdfReader(io.BytesIO(previous)).pages)
        assert len(reader.pages) <= old_pages * 0.6
        output = os.getenv("M74_REPORT_ARTIFACTS")
        if output:
            path = Path(output)
            path.mkdir(parents=True, exist_ok=True)
            (path / f"{mode}-76s-12-before.pdf").write_bytes(previous)
            (path / f"{mode}-76s-12-after.pdf").write_bytes(compact)
            (path / f"{mode}-76s-12.json").write_text(json.dumps(data))
            (path / f"{mode}-76s-12-counts.json").write_text(
                json.dumps({"before": old_pages, "after": len(reader.pages)})
            )


def test_action_dedup_preserves_distinct_steps_benefits_and_evidence():
    data = capture("process")
    first = {
        "text": "Compare CPU measurements during a repeated controlled workload",
        "priority": "medium",
        "fact_ids": ["metric:cpu_percent"],
        "evidence_ids": ["tool:metrics"],
        "reasoning": "Measured CPU burst",
        "expected_benefit": "Check repeatability",
        "verification_steps": ["Repeat operation"],
    }
    second = {
        **first,
        "text": "Compare CPU measurements during a repeated workload",
        "priority": "high",
        "expected_benefit": "Locate operation boundaries",
        "verification_steps": ["Compare recorded peaks"],
    }
    unrelated = {
        **second,
        "fact_ids": ["metric:rss_bytes"],
        "text": "Compare memory measurements during a repeated workload",
    }
    conclusion = data["investigation"]["conclusion"]
    conclusion["recommendations"] = [first]
    conclusion["intelligence"]["recommendations"] = [second, unrelated]
    v3 = previous_presentation(data, build_legacy_presentation(data))
    actions = action_plan(data, v3)
    assert len(actions) == 2
    assert actions[0]["priority"] == "high"
    assert actions[0]["steps"] == ["Repeat operation", "Compare recorded peaks"]
    assert len(actions[0]["benefit"]) == 2
    assert actions[0]["reference"] and actions[1]["reference"]


def test_old_v3_document_renders_without_migration_or_conversion():
    data = capture("system", 2)
    old = previous_presentation(data, build_legacy_presentation(data))
    data["presentation"] = old
    before = copy.deepcopy(data)
    with RENDER_LOCK:
        pdf = pdf_bytes(data, charts(data))
    assert "Technical Appendix" in "\n".join(
        p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages
    )
    assert data == before and old["schema_version"] == 3


def test_combined_rate_graph_includes_both_series_and_full_range(monkeypatch):
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    captured = []
    original = FigureCanvasAgg.print_png

    def inspect(canvas, *args, **kwargs):
        for axis in canvas.figure.axes:
            if len(axis.lines) == 2 and axis.get_ylabel() == "KiB/s":
                captured.append((axis.get_ylim(), [list(line.get_ydata()) for line in axis.lines]))
        return original(canvas, *args, **kwargs)

    monkeypatch.setattr(FigureCanvasAgg, "print_png", inspect)
    with RENDER_LOCK:
        charts(capture("system", 0))
    assert captured
    for limits, series in captured:
        assert max(max(s) for s in series) <= limits[1]
        assert limits[0] == 0


@pytest.mark.parametrize(
    "other",
    [
        "Do not compare CPU measurements during a repeated controlled workload",
        "Compare memory measurements during a repeated controlled workload",
        "Compare CPU measurements during a repeated controlled workload above 90%",
    ],
)
def test_similar_action_words_cannot_hide_negation_scope_or_numeric_conditions(other):
    data = capture("process")
    original = {
        "text": "Compare CPU measurements during a repeated controlled workload",
        "fact_ids": ["metric:cpu_percent"],
        "evidence_ids": ["tool:metrics"],
    }
    data["investigation"]["conclusion"]["recommendations"] = [original]
    data["investigation"]["conclusion"]["intelligence"]["recommendations"] = [
        {**original, "text": other}
    ]
    document = previous_presentation(data, build_legacy_presentation(data))
    actions = action_plan(data, document)
    assert len(actions) == 2
    assert {a["text"] for a in actions} == {original["text"], other}


def test_ai_reasoning_quotations_and_numeric_source_paths_remain_exact():
    data = capture("process", 0)
    quoted = 'Check "worker1e3.py" and logged value "0.123456" before forming a cause.'
    data["investigation"]["conclusion"]["recommendations"] = [
        {
            "text": "Inspect the cited source",
            "reasoning": quoted,
            "expected_benefit": "Locate evidence",
            "fact_ids": ["metric:cpu_percent"],
            "evidence_ids": ["tool:metrics"],
        }
    ]
    document = build_presentation(data)
    row = next(
        r
        for r in document["sections"][2]["tables"][0]["rows"]
        if r[1] == "Inspect the cited source"
    )
    assert quoted in row[2]


def test_short_combined_graphs_keep_subsecond_ticks(monkeypatch):
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    data = capture("system", 0)
    series = data["summary"]["series"][:3]
    for i, row in enumerate(series):
        row["timestamp"] = (START + timedelta(seconds=i * 0.2)).isoformat()
    data["summary"]["series"] = series
    data["session"]["stopped_at"] = series[-1]["timestamp"]
    original = FigureCanvasAgg.print_png
    labels = []

    def inspect(canvas, *args, **kwargs):
        result = original(canvas, *args, **kwargs)
        for axis in canvas.figure.axes:
            if axis.get_legend() is not None:
                labels.append([tick.get_text() for tick in axis.get_xticklabels()])
        return result

    monkeypatch.setattr(FigureCanvasAgg, "print_png", inspect)
    with RENDER_LOCK:
        charts(data)
    assert labels and all(len(set(ticks)) > 1 for ticks in labels)
    assert all(any("." in tick for tick in ticks) for ticks in labels)


def test_legacy_actions_without_source_ids_do_not_acquire_invented_references():
    data = capture("process", 0)
    data["investigation"].pop("id")
    data["investigation"]["conclusion"] = {
        "recommendations": [{"text": "Review the captured workload", "priority": "low"}]
    }
    doc = build_presentation(data)
    assert doc["sections"][2]["tables"][0]["rows"][0][-1] == "Not cited"
    assert not any(ref["ref"] == "I1" for ref in doc["references"])
