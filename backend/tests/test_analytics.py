import time
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import inspect, update

from app.analytics.ml import FEATURES, ModelManager
from app.analytics.rules import RuleConfig, detect
from app.analytics.statistics import prepare, summarize
from app.db.database import Database
from app.db.models import (
    BaselineModel,
    MetricSample,
    MonitoringSession,
    SystemMetricSample,
    SystemSession,
)


def stamp(seconds=0):
    return (datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds)).isoformat()


def meta(count=10, offset=0):
    return {
        "id": "session",
        "started_at": stamp(offset),
        "stopped_at": stamp(offset + count),
        "sample_interval_seconds": 1,
        "counter_totals": {"network": {"bytes_sent": 42}},
        "counter_coverage": [],
    }


def rows(values, field="cpu_percent", times=None):
    return [
        {"id": i + 1, "timestamp": stamp(t), field: value}
        for i, (t, value) in enumerate(zip(times or range(len(values)), values, strict=True))
    ]


def wait(client, path, key="status"):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        response = client.get(path)
        assert response.status_code == 200, response.text
        result = response.json()
        state = result.get(key)
        if state is None and key == "training":
            time.sleep(0.02)
            continue
        status = state.get("status") if isinstance(state, dict) else state
        if status not in ("running", "not_analyzed"):
            return result
        time.sleep(0.02)
    pytest.fail(f"Job did not finish: {result}")


def seed(database, mode, session_id, count=80, offset=0, anomalous=False):
    rng = np.random.default_rng(10)
    session = meta(count, offset)
    with database.session.begin() as db:
        if mode == "process":
            db.add(
                MonitoringSession(
                    id=session_id,
                    pid=100,
                    process_name="fixture.exe",
                    process_create_time=1,
                    sample_interval_seconds=1,
                    started_at=session["started_at"],
                    stopped_at=session["stopped_at"],
                    state="stopped",
                )
            )
        else:
            db.add(
                SystemSession(
                    id=session_id,
                    sample_interval_seconds=1,
                    started_at=session["started_at"],
                    stopped_at=session["stopped_at"],
                    state="stopped",
                    baseline_counters={},
                    counter_totals={},
                    counter_coverage=[],
                )
            )
        db.flush()
        for i in range(count):
            cpu = float(5 + rng.normal(0, 0.3))
            abnormal = anomalous and i >= count - 10
            if mode == "process":
                db.add(
                    MetricSample(
                        session_id=session_id,
                        timestamp=stamp(offset + i),
                        cpu_percent=100 if abnormal else cpu,
                        rss_bytes=2**31 if abnormal else int(2**24 + rng.integers(0, 4096)),
                        threads=80 if abnormal else int(rng.integers(5, 7)),
                        process_status="running",
                    )
                )
            else:
                rate = float(100 + rng.uniform(0, 20))
                db.add(
                    SystemMetricSample(
                        session_id=session_id,
                        timestamp=stamp(offset + i),
                        elapsed_seconds=1,
                        cpu_percent=100 if abnormal else cpu,
                        ram_percent=95 if abnormal else float(40 + rng.normal(0, 0.1)),
                        ram_used_bytes=2**31,
                        per_core_percent=[],
                        upload_bytes_per_second=2**28 if abnormal else rate,
                        download_bytes_per_second=rate,
                        disk_read_bytes_per_second=rate,
                        disk_write_bytes_per_second=2**28 if abnormal else rate,
                        network_interfaces={},
                        disk_devices={},
                        storage=[],
                        session_deltas={},
                        warnings=[],
                    )
                )


def test_time_aware_statistics_missing_short_and_moving_averages():
    data = prepare(rows([10, 20, None, 40], times=[0, 1, 2, 4]), "process", 3)
    result = summarize(data, "process", meta(5))
    stats = result["metrics"]["cpu_percent"]
    assert stats["mean"] == pytest.approx(70 / 3)
    assert stats["time_weighted_mean"] == 15 and stats["covered_seconds"] == 1
    assert stats["missing"] == 1 and stats["max"] == 40 and stats["peak_at"] == stamp(4)
    assert result["series"][1]["cpu_percent_moving_average"] == 15
    assert result["series"][2]["cpu_percent_moving_average"] is None
    assert result["series"][3]["cpu_percent_moving_average"] == 40
    empty = summarize([], "process", meta())
    assert empty["sample_count"] == 0 and empty["metrics"]["rss_bytes"]["mean"] is None
    short = summarize(prepare(rows([1]), "process", 3), "process", meta())
    assert short["metrics"]["cpu_percent"]["growth_per_second"] is None
    assert short["metrics"]["cpu_percent"]["net_change"] is None


def test_system_rates_are_weighted_by_measured_intervals_and_counters_not_averaged():
    data = rows([10, 30], "upload_bytes_per_second", [0, 2])
    data[0]["elapsed_seconds"], data[1]["elapsed_seconds"] = 1, 3
    result = summarize(prepare(data, "system", 3), "system", meta())
    assert result["metrics"]["upload_bytes_per_second"]["time_weighted_mean"] == 25
    assert result["counter_totals"]["network"]["bytes_sent"] == 42
    assert "network_bytes_sent" not in result["metrics"]


def test_process_io_resets_gaps_and_migration_null_semantics():
    data = prepare(rows([100, 140, 2, None, 80], "io_read_bytes"), "process", 3)
    result = summarize(data, "process", meta())
    assert result["counter_totals"]["io_read_bytes"] == 40
    assert data[1]["io_read_bytes_per_second"] == 40
    assert data[2]["io_read_bytes_per_second"] is None
    assert result["counter_totals"]["io_write_bytes"] is None


@pytest.mark.parametrize("mode", ["process", "system"])
def test_rule_cpu_sustained_spike_gap_and_episode_deduplication(mode):
    config = RuleConfig(cpu_sustained_seconds=3)
    data = prepare(rows([5, 5, 5] + [95] * 10), mode, 3)
    findings = detect(data, mode, 1, config)
    sustained = [item for item in findings if item["kind"] == "sustained_cpu"]
    spikes = [item for item in findings if item["kind"] == "cpu_spike"]
    assert len(sustained) == 1 and sustained[0]["severity"] == "Critical"
    assert len(spikes) == 1 and spikes[0]["evidence"]["baseline_at_start"] == 5
    assert findings == detect(data, mode, 1, config)
    gaps = prepare(rows([95, 95, 95], times=[0, 1, 20]), mode, 3)
    assert not detect(gaps, mode, 1, config)


@pytest.mark.parametrize("mode,field", [("process", "rss_bytes"), ("system", "ram_used_bytes")])
def test_memory_growth_uses_actual_time_and_does_not_claim_a_leak(mode, field):
    data = prepare(rows([0, 100, 200, 300], field), mode, 3)
    config = RuleConfig(
        memory_growth_bytes_per_second=50, memory_sustained_seconds=2, memory_net_growth_bytes=100
    )
    result = detect(data, mode, 1, config)
    assert {row["kind"] for row in result} == {"rapid_memory_growth", "sustained_memory_growth"}
    assert all("leak" in row["explanation"] for row in result)
    assert not detect(prepare(rows([None, None], field), mode, 3), mode, 1, config)


def test_mode_specific_rules_threads_errors_bandwidth_and_disk():
    data = rows([2, 20, 20, 20], "threads")
    for index, row in enumerate(data):
        row.update(
            upload_bytes_per_second=100,
            disk_write_bytes_per_second=200,
            session_deltas={"network": {"errin": index}},
        )
    data = prepare(data, "process", 3)
    config = RuleConfig(bandwidth_bytes_per_second=50, disk_bytes_per_second=100)
    assert {row["kind"] for row in detect(data, "process", 1, config)} == {"thread_change"}
    system = detect(data, "system", 1, config)
    assert {row["kind"] for row in system} == {"bandwidth_spike", "disk_activity", "network_errors"}
    assert all(row["method"] == "Rule-Based" and row["evidence"]["sample_count"] for row in system)


@pytest.mark.parametrize(
    "mode,prefix", [("process", "/api/sessions"), ("system", "/api/system/sessions")]
)
def test_analysis_api_persistence_rerun_config_and_namespace(client, settings, mode, prefix):
    database = Database(settings.database_url)
    seed(database, mode, "abnormal", offset=3600, anomalous=True)
    response = client.post(f"{prefix}/abnormal/analyze", json={"cpu_sustained_seconds": 2})
    assert response.status_code == 200
    result = wait(client, f"{prefix}/abnormal/analytics")
    assert result["status"] == "complete", result
    assert result["summary"]["sample_count"] == 80
    assert result["ml_status"]["ready"] is False
    before = client.get(f"{prefix}/abnormal/anomalies").json()
    assert before["total"] > 0
    client.post(f"{prefix}/abnormal/analyze", json={"cpu_sustained_seconds": 2})
    assert wait(client, f"{prefix}/abnormal/analytics")["status"] == "complete"
    assert client.get(f"{prefix}/abnormal/anomalies").json() == before
    assert client.get(f"{prefix}/abnormal/anomalies?limit=1").json()["total"] == before["total"]
    assert (
        client.post(f"{prefix}/abnormal/analyze", json={"cpu_high_percent": -1}).status_code == 422
    )
    other = "/api/system/sessions" if mode == "process" else "/api/sessions"
    assert client.get(f"{other}/abnormal/analytics").status_code == 404
    database.engine.dispose()


@pytest.mark.parametrize("mode", ["process", "system"])
def test_ml_training_persistence_inference_and_leakage(settings, mode):
    database = Database(settings.database_url)
    database.initialize()
    seed(database, mode, "baseline")
    seed(database, mode, "evaluation", offset=3600, anomalous=True)
    manager = ModelManager(database)
    assert manager.status(mode)["ready"] is False
    model_id = manager.train(mode, ["baseline"])
    status = manager.status(mode)
    assert status["model_id"] == model_id and status["metadata"]["training_rows"] == 80
    assert status["metadata"]["feature_space"] == FEATURES[mode]
    assert manager.status("system" if mode == "process" else "process")["ready"] is False
    from app.analytics.data import load_session

    session, records = load_session(database, mode, "evaluation")
    fresh = ModelManager(database)  # Cold load from safe persisted artifact, no retraining.
    findings, inference = fresh.infer(mode, session, prepare(records, mode, 3))
    assert inference["inference"] == "complete" and findings
    assert all(row["ml_score"] < 0 and row["method"] == "Isolation Forest" for row in findings)
    baseline, source = load_session(database, mode, "baseline")
    assert (
        fresh.infer(mode, baseline, prepare(source, mode, 3))[1]["inference"]
        == "excluded_baseline_overlap"
    )
    session["started_at"] = baseline["started_at"]
    assert (
        fresh.infer(mode, session, prepare(records, mode, 3))[1]["inference"]
        == "excluded_baseline_overlap"
    )
    database.engine.dispose()


def test_training_jobs_insufficient_baselines_and_explicit_confirmation(client, settings):
    database = Database(settings.database_url)
    seed(database, "process", "tiny", count=2)
    assert (
        client.post(
            "/api/analytics/models/process/train", json={"session_ids": ["tiny"]}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/analytics/models/unknown/train",
            json={"session_ids": ["tiny"], "confirm_normal": True},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/analytics/models/process/train",
            json={"session_ids": ["tiny"], "confirm_normal": True},
        ).status_code
        == 200
    )
    status = wait(client, "/api/analytics/models/process", "training")
    assert status["ready"] is False and status["training"]["status"] == "error"
    assert "50" in status["training"]["error"]
    seed(database, "process", "normal")
    client.post(
        "/api/analytics/models/process/train",
        json={"session_ids": ["normal"], "confirm_normal": True},
    )
    status = wait(client, "/api/analytics/models/process", "training")
    assert status["training"]["status"] == "complete" and status["ready"]
    database.engine.dispose()


def test_automatic_analysis_after_real_process_and_system_stop(client, target):
    process = client.post("/api/sessions", json=target[0]).json()
    client.post(f"/api/sessions/{process['id']}/stop")
    assert wait(client, f"/api/sessions/{process['id']}/analytics")["status"] == "complete"
    system = client.post("/api/system/sessions", json={}).json()
    client.post(f"/api/system/sessions/{system['id']}/stop")
    assert wait(client, f"/api/system/sessions/{system['id']}/analytics")["status"] == "complete"


def test_legacy_io_migration_is_repeatable_and_preserves_rows(settings):
    database = Database(settings.database_url)
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE metric_samples (id INTEGER PRIMARY KEY, session_id TEXT, "
            "timestamp TEXT, cpu_percent FLOAT, rss_bytes INTEGER, threads INTEGER, "
            "process_status TEXT)"
        )
        connection.exec_driver_sql(
            "INSERT INTO metric_samples VALUES "
            "(1, 'old', '2026-01-01T00:00:00Z', 5, 4096, 1, 'running')"
        )
    database.initialize()
    database.initialize()
    columns = {item["name"] for item in inspect(database.engine).get_columns("metric_samples")}
    assert "io_read_bytes" in columns
    with database.session() as db:
        row = db.get(MetricSample, 1)
        assert row.rss_bytes == 4096 and row.io_read_bytes is None
    database.engine.dispose()


@pytest.mark.parametrize(
    "mode,prefix", [("process", "/api/sessions"), ("system", "/api/system/sessions")]
)
def test_trained_model_scores_are_persisted_alongside_rules(client, settings, mode, prefix):
    database = Database(settings.database_url)
    seed(database, mode, "healthy-source")
    seed(database, mode, "held-out", offset=3600, anomalous=True)
    response = client.post(
        f"/api/analytics/models/{mode}/train",
        json={
            "session_ids": ["healthy-source"],
            "confirm_normal": True,
        },
    )
    assert response.status_code == 200
    trained = wait(client, f"/api/analytics/models/{mode}", "training")
    assert trained["training"]["status"] == "complete"
    client.post(f"{prefix}/held-out/analyze", json={})
    report = wait(client, f"{prefix}/held-out/analytics")
    assert report["ml_status"]["inference"] == "complete"
    findings = client.get(f"{prefix}/held-out/anomalies").json()["items"]
    assert {row["method"] for row in findings} == {"Rule-Based", "Isolation Forest"}
    assert all(row["ml_score"] < 0 for row in findings if row["method"] == "Isolation Forest")
    database.engine.dispose()


def test_missing_feature_pipeline_and_corrupted_artifact_fall_back(settings):
    database = Database(settings.database_url)
    database.initialize()
    seed(database, "system", "normal")
    with database.session.begin() as db:
        db.execute(
            update(SystemMetricSample).values(
                disk_read_bytes_per_second=None, disk_write_bytes_per_second=None
            )
        )
    manager = ModelManager(database)
    model_id = manager.train("system", ["normal"])
    assert "disk_read_bytes_per_second" not in manager.status("system")["metadata"]["features"]
    with database.session.begin() as db:
        db.get(BaselineModel, model_id).payload = b"corrupt artifact"
    assert manager.status("system")["ready"] is False
    database.engine.dispose()


@pytest.mark.parametrize("mode", ["process", "system"])
def test_known_high_severity_baselines_are_rejected(settings, mode):
    database = Database(settings.database_url)
    database.initialize()
    seed(database, mode, "abnormal-baseline", anomalous=True)
    with pytest.raises(ValueError, match="high-severity"):
        ModelManager(database).train(mode, ["abnormal-baseline"])
    database.engine.dispose()
