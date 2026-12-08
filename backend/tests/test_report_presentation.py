import copy
import io
import re

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select
from test_reports import CONFIG, generate, seed

from app.db.models import Report
from app.main import create_app
from app.reporting.presentation import (
    MISSING,
    build_presentation,
    byte_value,
    diagnostic,
    duration,
    metric_value,
    timestamp,
)

TITLES = [
    "Intelligent Executive Summary",
    "AI Root Cause Analysis",
    "Performance & Event Timeline",
    "ML & Rule-Based Findings",
    "Prioritized Action Plan",
    "Diagnostic Coverage & Limitations",
    "Technical Appendix",
]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, "0 B"),
        (1024, "1.00 KiB"),
        (4096, "4.00 KiB"),
        (1024**2 * 12.5, "12.5 MiB"),
        (-(1024**3), "-1.00 GiB"),
        (None, MISSING),
        (float("nan"), MISSING),
        (True, MISSING),
    ],
)
def test_readable_binary_units_and_missing_values(value, expected):
    assert byte_value(value) == expected


def test_rates_precision_timezones_and_duration():
    assert byte_value(1024**2 * 2.5, rate=True) == "2.50 MiB/s"
    assert metric_value("cpu_percent", 125.56) == "125.6%"
    assert metric_value("threads", 12) == "12"
    assert metric_value("cpu_percent", None) == MISSING
    assert timestamp("2026-12-06T18:30:00+05:30") == "06 Dec 2026, 13:00:00 UTC"
    assert timestamp("2026-12-06T13:00:00.123456Z").endswith(".123 UTC")
    assert timestamp("2026-12-06T13:00:00") == MISSING
    assert timestamp("bad timestamp") == MISSING
    assert duration(65) == "1 min 5.0 s"
    assert duration(None) == MISSING


@pytest.mark.parametrize("mode", ["process", "system"])
def test_readable_document_and_pdf_preserve_raw_evidence_and_units(settings, mode):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, mode)
        report = generate(client, mode)
        response = client.get(f"/api/reports/{report['id']}/preview").json()
        doc = response["presentation"]
        assert doc == response["snapshot"]["presentation"]
        assert [part["title"] for part in doc["sections"]] == TITLES
        assert doc["schema_version"] == 3 and not response["legacy_layout"]
        before = copy.deepcopy(response["snapshot"])
        assert build_presentation(before) == doc and before == response["snapshot"]
        text = "\n".join(
            page.extract_text()
            for page in PdfReader(
                io.BytesIO(client.get(f"/api/reports/{report['id']}/pdf").content)
            ).pages
        )
        main, appendix = text.split("Technical Appendix", 1)
        assert all(title in text for title in TITLES)
        assert "cpu_percent" not in main and "cpu_percent" in appendix
        assert "90.0%" in main and "UTC" in main
        assert not re.search(r"[a-f0-9]{8}-[a-f0-9-]{27,}", main)
        assert '"cpu_percent"' not in main
        assert ("4.00 KiB" if mode == "process" else "3.91 KiB") in text
        graph = next(g for g in doc["sections"][2]["graphs"] if g["name"] == "cpu_percent")
        assert graph["title"] == "CPU usage" and "averaged 90.0%" in graph["caption"]
        assert "valid" in graph["caption"].lower()
        cards = doc["sections"][0]["cards"]
        assert cards[0]["reference"] == "M1" and cards[0]["value"] == "90.0%"
        assert ("one logical CPU" in cards[0]["detail"]) == (mode == "process")
        refs = {item["ref"]: item for item in doc["references"]}
        assert refs["S1"]["id"] == "capture" and refs["M1"]["id"] == "cpu_percent"
        with database.session() as db:
            source = db.scalar(select(Report).where(Report.id == report["id"]))
            assert source.snapshot["summary"]["metrics"]["cpu_percent"]["mean"] == 90


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("completed", "Completed"),
        ("unavailable", "Unavailable"),
        ("denied", "Denied"),
        ("error", "Failed"),
        ("failed", "Failed"),
    ],
)
def test_diagnostic_outcomes_use_actual_tool_result(status, expected):
    state, text = diagnostic(
        {
            "name": "inspect_process",
            "status": "completed",
            "result": {"status": status, "error": "process_permission_denied"},
        }
    )
    assert state == expected and text
    if status != "completed":
        assert "denied" in text.lower()


@pytest.mark.parametrize("mode", ["process", "system"])
def test_ai_claim_references_confidence_diagnostics_and_no_formatting_provider_call(settings, mode):
    from pydantic import SecretStr
    from test_agents import ProposalProvider, wait

    from app.agents.config import AgentConfig

    with TestClient(
        create_app(
            settings, AgentConfig(api_key=SecretStr("secret-for-test")), ProposalProvider, CONFIG
        )
    ) as client:
        seed(client, mode)
        investigation = client.post(
            "/api/investigations", json={"mode": mode, "session_id": "capture"}
        ).json()
        pending = wait(client, investigation["id"])
        assert pending["status"] == "awaiting_approval"
        report = generate(client, mode, use_ai=False)
        response = client.get(f"/api/reports/{report['id']}/preview").json()
        doc = response["presentation"]
        before = client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"]
        for _ in range(2):
            client.get(f"/api/reports/{report['id']}/pdf")
            client.get(f"/api/reports/{report['id']}/preview")
        assert (
            client.get(f"/api/investigations?mode={mode}&session_id=capture").json()["total"]
            == before
            == 1
        )
        assert (
            client.get(f"/api/investigations/{investigation['id']}").json()["approval"]["decision"]
            is None
        )
        claims = doc["sections"][1]["items"]
        refs = {entry["ref"]: entry["id"] for entry in doc["references"]}
        assert claims[0]["reference"] in refs
        assert "unverified" in claims[0]["detail"].lower()
        assert any(item["kind"] == "ai_hypothesis" for item in claims)
        assert (
            next(t for t in doc["sections"][5]["tables"] if t["title"] == "Diagnostic outcomes")[
                "rows"
            ][0][2]
            == "Completed"
        )


def test_legacy_preview_is_read_only_and_download_hash_is_unchanged(settings):
    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        database = seed(client, "process")
        report = generate(client, "process")
        original = client.get(f"/api/reports/{report['id']}/pdf").content
        with database.session.begin() as db:
            saved = db.get(Report, report["id"])
            # Represents a pre-refinement immutable report snapshot.
            legacy = dict(saved.snapshot)
            legacy.pop("presentation")
            saved.snapshot = legacy
        response = client.get(f"/api/reports/{report['id']}/preview").json()
        assert response["legacy_layout"] and response["presentation"]["schema_version"] == 3
        with database.session() as db:
            assert "presentation" not in db.get(Report, report["id"]).snapshot
        assert client.get(f"/api/reports/{report['id']}/pdf").content == original


def test_absent_metrics_outliers_and_storage_are_not_invented():
    data = {
        "mode": "system",
        "generated_at": "2026-01-01T00:00:03Z",
        "session": {"id": "empty", "sample_interval_seconds": 1},
        "summary": {"sample_count": 0, "metrics": {}, "series": []},
        "anomalies": {"items": [], "total": 0},
        "analysis": {"ml_status": {}},
        "investigation": {"status": "unavailable"},
        "storage": [],
        "limitations": [],
    }
    doc = build_presentation(data)
    assert not doc["sections"][2]["graphs"] and not doc["sections"][3]["items"]
    assert all(card["value"] == MISSING for card in doc["sections"][0]["cards"])
    assert "No samples" in " ".join(doc["sections"][0]["paragraphs"])
    assert not doc["sections"][1]["items"]
    assert any("No trained" in text for text in doc["sections"][5]["paragraphs"])


@pytest.mark.parametrize("mode", ["process", "system"])
def test_detector_severity_duration_and_measured_evidence_are_preserved(settings, mode):
    from app.analytics.rules import RuleConfig

    with TestClient(create_app(settings, report_config=CONFIG)) as client:
        seed(client, mode)
        client.app.state.analytics.analyze(mode, "capture", RuleConfig(cpu_sustained_seconds=0.2))
        report = generate(client, mode)
        response = client.get(f"/api/reports/{report['id']}/preview").json()
        source = response["snapshot"]["anomalies"]["items"][0]
        finding = response["presentation"]["sections"][3]["items"][0]
        assert finding["title"] == "Sustained high CPU usage"
        assert finding["badge"] == source["severity"] == "Critical"
        assert "2.00 s" in finding["detail"] and "Rule-Based" in finding["detail"]
        assert "90.0%" in str(finding["evidence"]) and "85.0%" in str(finding["evidence"])
        assert finding["reference"] == "A1"
        assert "expected workload" in finding["significance"]


def test_ml_feature_evidence_uses_its_recorded_values_and_units():
    from app.reporting.presentation import evidence_rows

    values = evidence_rows(
        {
            "metrics": ["cpu_percent", "rss_bytes"],
            "evidence": {
                "feature_values_at_minimum_score": {"cpu_percent": 90, "rss_bytes": 4096},
            },
        }
    )
    assert values == [["CPU usage", "90.0%"], ["Application memory (RSS)", "4.00 KiB"]]
