"""Saved-evidence report tests. Synthetic scenarios, mocked Gemini reasoning.

Collectors, actual PDFs/PNGs/CSVs and integration workflows are tested separately.
Set M74_REPORT_ARTIFACTS to retain the PDFs for visual inspection.
"""

import asyncio
import copy
import csv
import io
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pypdf import PdfReader
from sqlalchemy import delete, select
from test_agents import wait
from test_intelligence import fixture
from test_reports import CONFIG, generate, seed

from app.agents.config import AgentConfig
from app.analytics.rules import RuleConfig
from app.db.models import (
    MetricSample,
    MonitoringSession,
    Report,
    ReportArtifact,
    SystemMetricSample,
    SystemSession,
)
from app.main import create_app
from app.reporting.intelligent import TITLES
from app.reporting.presentation import build_legacy_presentation, build_presentation
from app.reporting.render import RENDER_LOCK, charts, pdf_bytes


def scenario_seed(client, mode, scenario):
    database = seed(client, mode)
    session, records = fixture("simultaneous" if scenario == "anomalous" else "normal", mode)
    if mode == "system":
        for row in records:
            row["cpu_percent"] = min(98, row["cpu_percent"])
            row["ram_total_bytes"] = 1024**3
            row["ram_available_bytes"] = row["ram_total_bytes"] - row["ram_used_bytes"]
    metric = MetricSample if mode == "process" else SystemMetricSample
    session_model = MonitoringSession if mode == "process" else SystemSession
    with database.session.begin() as db:
        source = db.scalar(select(metric).where(metric.session_id == "capture"))
        template = {
            c.name: getattr(source, c.name) for c in metric.__table__.columns if c.name != "id"
        }
        db.execute(delete(metric).where(metric.session_id == "capture"))
        row = db.get(session_model, "capture")
        row.started_at, row.stopped_at = session["started_at"], session["stopped_at"]
        if scenario == "incomplete":
            records = records[:2]
            row.state, row.error = "error", "Capture interrupted"
        for record in records:
            values = {key: value for key, value in record.items() if key in template}
            db.add(metric(**{**template, **values}))
    client.app.state.analytics.analyze(mode, "capture", RuleConfig())
    return database


@pytest.mark.parametrize("mode", ["process", "system"])
@pytest.mark.parametrize("scenario", ["normal", "anomalous", "incomplete", "failed"])
def test_intelligent_report_matches_saved_scores_findings_and_downloads(
    settings, mode, scenario, monkeypatch
):
    constructions = []

    class SavedProvider:
        def __init__(self, config, registry):
            constructions.append(True)

        async def select(self, state):
            if scenario == "failed":
                raise RuntimeError("Simulated provider outage")
            if scenario == "incomplete":
                await asyncio.sleep(30)
            return {"calls": [], "summary": "Test-only provider uses actual stored measurements"}

        async def conclude(self, state):
            source = state["evidence"][0]
            peak = source["intelligence"]["profiles"]["cpu_percent"]["max"]
            ref = source["evidence_id"]
            memory = "metric:rss_bytes" if mode == "process" else "metric:ram_used_bytes"
            recommendation = state["intelligence"]["recommendations"][0]
            return {
                "observations": [
                    {
                        "text": f"Recorded CPU peak was {peak:g}%.",
                        "evidence_ids": [ref],
                        "fact_ids": ["metric:cpu_percent"],
                        "measurements": [
                            {"fact_id": "metric:cpu_percent", "field": "max", "value": peak}
                        ],
                    }
                ],
                "hypotheses": [
                    {
                        "text": "CPU demand may reflect the selected workload.",
                        "evidence_ids": [ref],
                        "fact_ids": ["metric:cpu_percent"],
                        "contradictory_fact_ids": [memory],
                        "confidence": "low",
                        "uncertainties": ["Task latency was not captured."],
                    },
                    {
                        "text": "Concurrent resource demand may explain the observed activity.",
                        "evidence_ids": [ref],
                        "fact_ids": ["metric:cpu_percent", memory],
                        "confidence": "low",
                        "uncertainties": ["A causal intervention was not performed."],
                    },
                ],
                "recommendations": [{**recommendation, "evidence_ids": [ref]}],
            }

    config = AgentConfig(api_key=SecretStr("report-unit-test-only"))
    reporting = CONFIG.model_copy(update={"investigation_wait_seconds": 0})
    with TestClient(create_app(settings, config, SavedProvider, reporting)) as client:
        scenario_seed(client, mode, scenario)
        started = client.post(
            "/api/investigations",
            json={
                "mode": mode,
                "session_id": "capture",
                "workload_context": "Test capture; user-reported workload",
            },
        ).json()
        if scenario != "incomplete":
            saved = wait(client, started["id"])
            assert saved["status"] == ("failed" if scenario == "failed" else "completed"), saved
        else:
            saved = client.get(f"/api/investigations/{started['id']}").json()
        # Formatting must not enter any scoring or provider code, even for regeneration.
        monkeypatch.setattr(
            "app.agents.intelligence.assess",
            lambda *a, **k: pytest.fail("Report recalculated a score"),
        )
        monkeypatch.setattr(
            "app.agents.service.assess", lambda *a, **k: pytest.fail("Report recalculated a score")
        )
        report = generate(client, mode)
        preview = client.get(f"/api/reports/{report['id']}/preview").json()
        document = preview["presentation"]
        assert document["schema_version"] == 3
        assert [section["title"] for section in document["sections"]] == TITLES
        assert preview["snapshot"]["investigation"]["id"] == saved["id"]
        scores = document["sections"][0]["scores"]
        if scenario in ("normal", "anomalous"):
            intelligence = saved["conclusion"]["intelligence"]
            for entry in scores:
                assert entry["value"] == intelligence["scores"][entry["key"]]["value"]
                assert entry["factors"] == intelligence["scores"][entry["key"]]["factors"]
            if scenario == "normal":
                assert scores[-1]["value"] == 0  # Zero is available, never confused with null.
            hypotheses = [
                item for item in document["sections"][1]["items"] if item["kind"] == "ai_hypothesis"
            ]
            assert hypotheses[0]["text"].startswith("Concurrent resource demand")
            assert hypotheses[1]["contradictory"]
            assert "Task latency" in str(hypotheses[1]["uncertainties"])
            actions = document["sections"][4]["items"]
            assert actions[0]["text"] == saved["conclusion"]["recommendations"][0]["text"]
            assert (
                actions[0]["verification_steps"]
                == saved["conclusion"]["recommendations"][0]["verification_steps"]
            )
            assert len(actions) == len({item["text"].lower() for item in actions})
        else:
            assert all(s["value"] is None and not s["factors"] for s in scores)
            assert "Validated, evidence-linked interpretations are available" not in str(
                document["sections"][0]
            )
            assert "No saved AI root cause findings" in str(document["sections"][0])
        pdf = client.get(f"/api/reports/{report['id']}/pdf").content
        reader = PdfReader(io.BytesIO(pdf))
        text = "\n".join(page.extract_text() for page in reader.pages)
        assert all(title in text for title in TITLES)
        assert "saved" in text.lower() and "not a" in text.lower()
        for entry in scores:
            if entry["cap"]:
                assert " ".join(entry["cap"].split()) in " ".join(text.split())
        assert all("Page " in page.extract_text() for page in reader.pages)
        assert len(reader.pages) < 30
        for page in reader.pages:
            assert len(page.extract_text().strip()) > 80  # No blank/orphan-only pages.
        export = client.get(f"/api/reports/{report['id']}/csv").content.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(export)))
        assert len(rows) == (2 if scenario == "incomplete" else 60)
        assert (
            float(rows[0]["cpu_percent"]) == 10
            if scenario == "anomalous"
            else float(rows[0]["cpu_percent"]) == 12
        )
        for artifact in report["artifacts"]:
            if artifact["kind"] == "figure":
                assert client.get(
                    f"/api/reports/{report['id']}/figures/{artifact['name']}"
                ).content.startswith(b"\x89PNG")
        output = os.environ.get("M74_REPORT_ARTIFACTS")
        if output:
            path = Path(output)
            path.mkdir(parents=True, exist_ok=True)
            (path / f"{mode}-{scenario}.pdf").write_bytes(pdf)
            (path / f"{mode}-{scenario}.json").write_text(
                json.dumps(preview, ensure_ascii=False), encoding="utf-8"
            )
        generate(client, mode, regenerate=True, use_ai=True)
        assert client.get(f"/api/reports/{report['id']}/pdf").content == pdf
        assert len(constructions) == 1


@pytest.mark.parametrize("mode", ["process", "system"])
def test_report_never_starts_gemini_with_no_saved_investigation(settings, mode):
    calls = []

    class Forbidden:
        def __init__(self, *args):
            calls.append(True)
            raise AssertionError("A report must not create a provider")

    with TestClient(
        create_app(settings, AgentConfig(api_key=SecretStr("test-only")), Forbidden, CONFIG)
    ) as client:
        seed(client, mode)
        for flag in (True, False):
            report = generate(client, mode, regenerate=not flag, use_ai=flag)
            assert report["investigation_id"] is None
            assert not report["use_ai"]
            assert (
                client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"]
                == 0
            )
        assert not calls
        assert not client.get("/api/reports/status").json()["new_ai_investigations"]


def test_saved_v2_document_and_pdf_are_immutable_and_legacy_fallback_is_read_only(settings):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, "process")
        report = generate(client, "process")
        preview = client.get(f"/api/reports/{report['id']}/preview").json()
        data = copy.deepcopy(preview["snapshot"])
        data["presentation"] = build_legacy_presentation(data)
        assert data["presentation"]["schema_version"] == 2
        with RENDER_LOCK:
            original = pdf_bytes(data, charts(data))
        import hashlib

        with database.session.begin() as db:
            db.get(Report, report["id"]).snapshot = data
            artifact = db.scalar(
                select(ReportArtifact).where(
                    ReportArtifact.report_id == report["id"], ReportArtifact.kind == "pdf"
                )
            )
            artifact.content, artifact.sha256 = original, hashlib.sha256(original).hexdigest()
        got = client.get(f"/api/reports/{report['id']}/preview").json()
        assert got["presentation"] == data["presentation"] and not got["legacy_layout"]
        assert client.get(f"/api/reports/{report['id']}/pdf").content == original
        assert len(got["presentation"]["sections"]) == 10
        before = copy.deepcopy(data)
        modern = build_presentation(data)
        assert modern["schema_version"] == 3 and data == before


@pytest.mark.parametrize("mode", ["process", "system"])
def test_original_saved_ml_baseline_comparison_survives_model_changes(settings, mode, monkeypatch):
    from datetime import timedelta

    from test_agents import FinalOnly
    from test_intelligence import START

    from app.agents.service import fields
    from app.db.models import BaselineModel

    with TestClient(
        create_app(settings, AgentConfig(api_key=SecretStr("test-only")), FinalOnly, CONFIG)
    ) as client:
        database = scenario_seed(client, mode, "anomalous")
        session_type = MonitoringSession if mode == "process" else SystemSession
        metric = MetricSample if mode == "process" else SystemMetricSample
        _, normal = fixture("normal", mode)
        import numpy as np

        random = np.random.default_rng(42)
        for row in normal:
            row["cpu_percent"] = float(random.uniform(18, 24))
            memory = int(random.uniform(78, 82) * 1024**2)
            row.update(
                rss_bytes=memory,
                ram_used_bytes=memory,
                ram_percent=memory / 1024**3 * 100,
                threads=int(random.integers(4, 8)),
            )
            for field, center in (
                ("upload_bytes_per_second", 1024),
                ("download_bytes_per_second", 2048),
                ("disk_read_bytes_per_second", 1024),
                ("disk_write_bytes_per_second", 2048),
            ):
                row[field] = float(random.uniform(center * 0.8, center * 1.2))
        with database.session.begin() as db:
            meta = fields(db.get(session_type, "capture"))
            meta.update(
                id="baseline",
                started_at=(START - timedelta(seconds=200)).isoformat(),
                stopped_at=(START - timedelta(seconds=140)).isoformat(),
            )
            db.add(session_type(**meta))
            db.flush()
            template = fields(db.scalar(select(metric).where(metric.session_id == "capture")))
            template.pop("id")
            for index, source in enumerate(normal):
                values = {k: v for k, v in source.items() if k in template}
                values.update(
                    session_id="baseline",
                    timestamp=(START - timedelta(seconds=200 - index)).isoformat(),
                )
                db.add(metric(**{**template, **values}))
        if mode == "system":
            with database.session.begin() as db:
                for sample in db.scalars(
                    select(SystemMetricSample).where(SystemMetricSample.session_id == "capture")
                ):
                    for field in (
                        "upload_bytes_per_second",
                        "download_bytes_per_second",
                        "disk_read_bytes_per_second",
                        "disk_write_bytes_per_second",
                    ):
                        setattr(sample, field, 100 * 1024**2 + sample.id * 1024)
        manager = client.app.state.analytics.models
        model_id = manager.train(mode, ["baseline"])
        client.app.state.analytics.analyze(mode, "capture", RuleConfig())
        started = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        investigation = wait(client, started["id"])
        baseline = investigation["conclusion"]["intelligence"]["baseline_explanations"]
        assert baseline and baseline[0]["model_id"] == model_id
        expected = copy.deepcopy(baseline)
        with database.session.begin() as db:
            row = db.get(BaselineModel, model_id)
            row.metadata_json = {
                **row.metadata_json,
                "scaler_mean": [999999] * len(row.metadata_json["features"]),
            }
        monkeypatch.setattr(manager, "infer", lambda *a: pytest.fail("Report reran ML inference"))
        report = generate(client, mode)
        preview = client.get(f"/api/reports/{report['id']}/preview").json()
        assert (
            preview["snapshot"]["investigation"]["conclusion"]["intelligence"][
                "baseline_explanations"
            ]
            == expected
        )
        tables = preview["presentation"]["sections"][3]["tables"]
        assert any(t["title"].startswith("Original baseline feature deviations") for t in tables)
        assert "999999" not in str(tables)
        output = os.environ.get("M74_REPORT_ARTIFACTS")
        if output:
            Path(output, f"{mode}-ml-baseline.pdf").write_bytes(
                client.get(f"/api/reports/{report['id']}/pdf").content
            )


def test_downsampled_graphs_do_not_bridge_hidden_missing_values_or_real_gaps(monkeypatch):
    from datetime import timedelta

    import numpy as np
    from matplotlib.axes import Axes
    from test_intelligence import START

    points = []
    original_plot = Axes.plot

    def plotted(self, *args, **kwargs):
        if len(args) > 1:
            points.append(args[1])
        return original_plot(self, *args, **kwargs)

    monkeypatch.setattr(Axes, "plot", plotted)
    records = [
        {
            "id": i,
            "timestamp": (START + timedelta(seconds=i if i < 5 else i + 20)).isoformat(),
            "cpu_percent": None if i == 2 else i,
        }
        for i in range(10)
    ]
    data = {
        "mode": "system",
        "session": {
            "sample_interval_seconds": 1,
            "started_at": records[0]["timestamp"],
            "stopped_at": records[-1]["timestamp"],
        },
        "summary": {
            "series_downsampled": True,
            "metrics": {"cpu_percent": {"count": 9, "max": 9}},
            "series": [records[i] for i in (0, 4, 9)],
        },
        "anomalies": {"items": []},
    }
    with RENDER_LOCK:
        charts(data, records)
    assert sum(np.isnan(v) for v in points[0]) == 2


def test_missing_invalid_or_wrong_scope_scores_are_never_substituted(settings):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, "process")
        report = generate(client, "process")
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
    for value in (None, 101, -1, True, float("nan")):
        data["investigation"] = {
            "mode": "process",
            "session_id": "capture",
            "status": "completed",
            "conclusion": {
                "intelligence": {"scores": {"data_quality": {"value": value, "factors": []}}}
            },
        }
        doc = build_presentation(data)
        assert doc["sections"][0]["scores"][0]["value"] is None
    data["investigation"]["conclusion"]["intelligence"]["scores"]["data_quality"]["value"] = 90
    data["investigation"]["mode"] = "system"
    doc = build_presentation(data)
    assert doc["sections"][0]["scores"][0]["value"] is None
    assert "different capture" in str(doc["sections"][0]["paragraphs"])


def test_long_evidence_and_recommendations_paginate_without_losing_text(settings):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, "process")
        report = generate(client, "process")
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
    long_text = ("Saved unverified explanation αβ with supporting capture evidence. " * 30)[:1900]
    long_step = (
        "Verify with repeatable operation boundaries and compare recorded resource usage. " * 18
    )
    data["investigation"] = {
        "mode": "process",
        "session_id": "capture",
        "status": "completed",
        "conclusion": {
            "hypotheses": [
                {
                    "text": long_text,
                    "evidence_ids": ["legacy-evidence"],
                    "confidence": "low",
                    "uncertainties": ["Important final uncertainty marker"],
                }
            ],
            "recommendations": [
                {
                    "text": "Investigate the selected operation",
                    "evidence_ids": ["legacy-evidence"],
                    "reasoning": long_text,
                    "expected_benefit": "Resolve the uncertainty",
                    "verification_steps": [long_step, "Final verification marker"],
                }
            ],
        },
    }
    data["presentation"] = build_presentation(data)
    with RENDER_LOCK:
        pdf = pdf_bytes(data, charts(data))
    pages = PdfReader(io.BytesIO(pdf)).pages
    text = "\n".join(p.extract_text() for p in pages)
    assert "Important final uncertainty marker" in text and "Final verification marker" in text
    assert all("Page " in p.extract_text() for p in pages)
    assert "legacy-evidence" in text


def test_ai_quotations_and_source_paths_are_not_rewritten_as_metric_labels(settings):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, "process")
        report = generate(client, "process")
        data = client.get(f"/api/reports/{report['id']}/preview").json()["snapshot"]
    quote = "The authorized log says cpu_percent.py handled the operation; cause unverified."
    data["investigation"] = {
        "status": "completed",
        "conclusion": {"observations": [{"text": quote, "evidence_ids": ["saved-log"]}]},
    }
    doc = build_presentation(data)
    observed = next(
        item for item in doc["sections"][1]["items"] if item["kind"] == "ai_observation"
    )
    assert observed["text"] == quote
