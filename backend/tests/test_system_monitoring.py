from collections import namedtuple
from types import SimpleNamespace

import psutil
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from app.db.database import Database
from app.db.models import (
    MetricSample,
    MonitoredProcess,
    MonitoringSession,
    SystemMetricSample,
    SystemSession,
    utc_now,
)
from app.main import create_app
from app.monitoring.system import CounterTracker, SystemCollector, storage_info, system_info


def counters(value, device="eth0"):
    return {device: {"bytes_sent": value, "bytes_recv": value * 2}}


def test_counter_rates_use_actual_elapsed_and_sum_interfaces():
    tracker = CounterTracker("Network", ("bytes_sent", "bytes_recv"))
    tracker.update(counters(100) | counters(10, "wifi"), 10)
    raw, delta, elapsed, warning = tracker.update(counters(150) | counters(30, "wifi"), 12.5)
    assert raw == {"bytes_sent": 180, "bytes_recv": 360}
    assert delta == {"bytes_sent": 70, "bytes_recv": 140}
    assert elapsed == 2.5 and warning is None
    assert delta["bytes_sent"] / elapsed == 28
    assert tracker.totals == delta


@pytest.mark.parametrize(
    "changed,now,reason",
    [
        (counters(50), 12, "reset or wrap"),
        (counters(150, "wifi"), 12, "devices changed"),
        (None, 12, "unavailable"),
        (counters(150), 10, "interval invalid"),
        (counters(150), 9, "interval invalid"),
    ],
)
def test_counter_discontinuities_do_not_create_false_rates(changed, now, reason):
    tracker = CounterTracker("Network", ("bytes_sent", "bytes_recv"))
    tracker.update(counters(100), 10)
    _, delta, elapsed, warning = tracker.update(changed, now)
    assert delta is None and elapsed is None and reason in warning
    assert tracker.totals["bytes_sent"] == 0
    assert tracker.coverage
    baseline = changed or counters(200)
    if changed is None:
        tracker.update(baseline, 13)
    advanced = {
        name: {key: value + 10 for key, value in row.items()} for name, row in baseline.items()
    }
    _, delta, _, _ = tracker.update(advanced, 15)
    assert delta["bytes_sent"] == 10
    assert tracker.totals["bytes_sent"] == 10


def test_missing_initial_counters_remain_null_and_quiet_counters_are_zero():
    tracker = CounterTracker("Disk", ("read_bytes",))
    tracker.update(None, 1)
    assert tracker.totals["read_bytes"] is None
    tracker.update({"disk": {"read_bytes": 0}}, 2)
    _, delta, elapsed, _ = tracker.update({"disk": {"read_bytes": 0}}, 3)
    assert delta == {"read_bytes": 0} and elapsed == 1
    assert tracker.totals["read_bytes"] == 0 and tracker.coverage


def test_collector_cpu_priming_memory_rates_and_optional_windows_busy_time(monkeypatch):
    cpu_type = namedtuple("Cpu", "user system idle iowait guest guest_nice")
    cpu = iter([[cpu_type(10, 5, 80, 5, 2, 1)], [cpu_type(20, 10, 90, 10, 5, 1)]])
    clock = iter([10.0, 12.5])
    monkeypatch.setattr(
        "app.monitoring.system.time", SimpleNamespace(monotonic=lambda: next(clock))
    )
    monkeypatch.setattr(psutil, "cpu_times", lambda **kwargs: next(cpu))
    monkeypatch.setattr(
        psutil,
        "virtual_memory",
        lambda: SimpleNamespace(total=10000, used=4000, available=6000, percent=40.0),
    )
    net = iter([100, 150])
    disk = iter([200, 250])
    monkeypatch.setattr(
        psutil,
        "net_io_counters",
        lambda **kwargs: {
            "eth0": SimpleNamespace(
                bytes_sent=next(net),
                bytes_recv=200,
                packets_sent=2,
                packets_recv=3,
                errin=0,
                errout=0,
                dropin=0,
                dropout=0,
            )
        },
    )
    monkeypatch.setattr(
        psutil,
        "disk_io_counters",
        lambda **kwargs: {
            "disk": SimpleNamespace(
                read_bytes=next(disk), write_bytes=300, read_count=1, write_count=2
            )
        },
    )
    monkeypatch.setattr("app.monitoring.system.storage_info", lambda warnings: [])
    collector = SystemCollector()
    assert collector.baseline["network"]["eth0"]["bytes_sent"] == 100
    sample = collector.sample()
    assert sample["cpu_percent"] == 50.0 and sample["per_core_percent"] == [50.0]
    assert sample["ram_available_bytes"] == 6000 and sample["ram_percent"] == 40
    assert sample["upload_bytes_per_second"] == 20.0
    assert sample["disk_read_bytes_per_second"] == 20.0
    assert sample["disk_busy_percent"] is None
    assert sample["session_deltas"]["network"]["bytes_sent"] == 50


def test_windows_unavailable_sources_degrade_without_killing_collection(monkeypatch):
    def unavailable(*args, **kwargs):
        raise psutil.AccessDenied()

    for name in (
        "cpu_times",
        "virtual_memory",
        "net_io_counters",
        "disk_io_counters",
        "disk_partitions",
        "disk_usage",
        "net_if_stats",
    ):
        monkeypatch.setattr(psutil, name, unavailable)
    sample = SystemCollector().sample()
    assert sample["cpu_percent"] is None and sample["ram_used_bytes"] is None
    assert sample["network_bytes_sent"] is None and sample["disk_read_bytes"] is None
    assert sample["upload_bytes_per_second"] is None
    assert sample["session_deltas"]["network"]["bytes_sent"] is None
    assert len(sample["warnings"]) >= 5
    info = system_info()
    assert info["interfaces"] == [] and info["warnings"]


def test_storage_keeps_accessible_volumes_when_one_is_not_ready(monkeypatch):
    monkeypatch.setattr(
        psutil,
        "disk_partitions",
        lambda **kwargs: [
            SimpleNamespace(mountpoint="C:\\", fstype="NTFS", opts="rw"),
            SimpleNamespace(mountpoint="D:\\", fstype="NTFS", opts="rw"),
        ],
    )

    def usage(mount):
        if mount == "D:\\":
            raise PermissionError("Drive not ready")
        return SimpleNamespace(total=1000, used=400, free=600, percent=40)

    monkeypatch.setattr(psutil, "disk_usage", usage)
    warnings = []
    volumes = storage_info(warnings)
    assert volumes[0]["free_bytes"] == 600
    assert volumes[1]["free_bytes"] is None and warnings


def test_real_system_lifecycle_stream_persistence_and_process_isolation(client, settings):
    info = client.get("/api/system/info")
    assert info.status_code == 200 and info.json()["scope"] == "system-wide"
    session = client.post("/api/system/sessions", json={"sample_interval_seconds": 0.2}).json()
    sid = session["id"]
    assert session["mode"] == "system"
    assert client.post("/api/system/sessions", json={}).json()["id"] == sid
    assert client.get("/api/sessions").json()["total"] == 0
    with client.websocket_connect(f"/ws/system/sessions/{sid}") as ws:
        while (event := ws.receive_json())["type"] != "metric":
            pass
        sample = event["data"]
        assert sample["ram_total_bytes"] > 0 and sample["timestamp"].endswith("Z")
        assert sample["cpu_percent"] is None or 0 <= sample["cpu_percent"] <= 100
        assert sample["elapsed_seconds"] > 0
        stopped = client.post(f"/api/system/sessions/{sid}/stop").json()
        last_id = sample["id"]
        while True:
            event = ws.receive_json()
            if event["type"] == "session_status" and event["data"]["state"] == "stopped":
                break
            if event["type"] == "metric":
                last_id = event["data"]["id"]
    assert stopped["state"] == "stopped" and last_id > sample["id"]
    assert client.post(f"/api/system/sessions/{sid}/stop").json() == stopped
    assert client.get("/api/system/sessions?limit=1").json()["total"] == 1
    assert (
        client.get(f"/api/system/sessions/{sid}/metrics?after_id={last_id}").json()["items"] == []
    )
    database = Database(settings.database_url)
    with database.session() as db:
        stored = db.scalar(select(SystemMetricSample).where(SystemMetricSample.id == last_id))
        assert stored.session_deltas == stopped["counter_totals"]
    database.engine.dispose()
    with client.websocket_connect(f"/ws/system/sessions/{sid}?after_id={last_id}") as ws:
        assert ws.receive_json()["data"]["state"] == "stopped"


def test_system_validation_and_unknown_sessions(client):
    assert client.post("/api/system/sessions", json={"pid": 1}).status_code == 422
    assert (
        client.post("/api/system/sessions", json={"sample_interval_seconds": 0}).status_code == 422
    )
    for path in ("/api/system/sessions/missing", "/api/system/sessions/missing/metrics"):
        assert client.get(path).status_code == 404
    assert client.post("/api/system/sessions/missing/stop").status_code == 404


def test_system_immediate_stop_captures_final_sample_and_restart_history(settings):
    with TestClient(create_app(settings)) as client:
        sid = client.post("/api/system/sessions", json={}).json()["id"]
        assert client.get(f"/api/system/sessions/{sid}/metrics").json()["items"] == []
        client.post(f"/api/system/sessions/{sid}/stop")
        assert len(client.get(f"/api/system/sessions/{sid}/metrics").json()["items"]) == 1
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/system/sessions/{sid}").json()["state"] == "stopped"


def test_additive_initialization_preserves_milestone_one_data(settings):
    database = Database(settings.database_url)
    # Simulate a pre-M2 database: create only the three original tables.
    for table in (MonitoredProcess.__table__, MonitoringSession.__table__, MetricSample.__table__):
        table.create(database.engine)

    def schema_columns():
        return [
            {**column, "type": str(column["type"])}
            for column in inspect(database.engine).get_columns("sessions")
        ]

    columns = schema_columns()
    with database.session.begin() as db:
        db.add(
            MonitoringSession(
                id="legacy",
                pid=10,
                process_name="old.exe",
                process_create_time=1,
                started_at="2026-01-01T00:00:00Z",
                stopped_at="2026-01-01T00:00:01Z",
                state="stopped",
                sample_interval_seconds=1,
            )
        )
        db.flush()
        db.add(
            MetricSample(
                session_id="legacy",
                timestamp="2026-01-01T00:00:01Z",
                cpu_percent=5,
                rss_bytes=4096,
                threads=1,
                process_status="running",
            )
        )
    database.initialize()
    database.initialize()
    assert schema_columns() == columns
    with database.session() as db:
        assert db.get(MonitoringSession, "legacy").process_name == "old.exe"
        assert db.scalar(select(MetricSample)).rss_bytes == 4096
    assert "system_sessions" in inspect(database.engine).get_table_names()
    database.engine.dispose()


def test_partial_system_collection_persists_warnings_and_continues(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise NotImplementedError("Windows counter unsupported")

    monkeypatch.setattr(psutil, "net_io_counters", unavailable)
    monkeypatch.setattr(psutil, "disk_io_counters", unavailable)
    sid = client.post("/api/system/sessions", json={}).json()["id"]
    stopped = client.post(f"/api/system/sessions/{sid}/stop").json()
    assert stopped["state"] == "stopped" and stopped["counter_coverage"]
    sample = client.get(f"/api/system/sessions/{sid}/metrics").json()["items"][0]
    assert sample["ram_total_bytes"] > 0
    assert sample["network_bytes_sent"] is None and sample["disk_read_bytes"] is None
    assert "Network counters unavailable" in sample["warnings"]
    assert sample["session_deltas"]["network"]["bytes_sent"] is None


def test_system_unclean_recovery_and_graceful_shutdown(settings):
    database = Database(settings.database_url)
    database.initialize()
    with database.session.begin() as db:
        db.add(
            SystemSession(
                id="orphan-system",
                sample_interval_seconds=1,
                started_at=utc_now(),
                state="running",
                baseline_counters={},
                counter_totals={},
                counter_coverage=[],
            )
        )
    database.engine.dispose()
    with TestClient(create_app(settings)) as client:
        orphan = client.get("/api/system/sessions/orphan-system").json()
        assert orphan["state"] == "interrupted" and orphan["error"]
        sid = client.post("/api/system/sessions", json={}).json()["id"]
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/system/sessions/{sid}").json()["state"] == "stopped"
        assert client.get(f"/api/system/sessions/{sid}/metrics").json()["items"]
