from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import psutil
import pytest
from sqlalchemy import func, select

from app.db.models import Base
from app.monitoring import home
from app.monitoring.home import HomeSnapshotService
from app.monitoring.system import NETWORK_FIELDS


@pytest.fixture
def measurements(monkeypatch):
    clock = SimpleNamespace(now=100.0)
    cpu_type = namedtuple("Cpu", "user system idle iowait guest")
    cpu = SimpleNamespace(value=cpu_type(100, 20, 200, 10, 5))
    net = SimpleNamespace(value=1000)
    monkeypatch.setattr(home, "time", SimpleNamespace(monotonic=lambda: clock.now))
    monkeypatch.setattr(psutil, "cpu_times", lambda: cpu.value)
    monkeypatch.setattr(
        psutil, "virtual_memory", lambda: SimpleNamespace(percent=50, used=500, total=1000)
    )
    monkeypatch.setattr(
        psutil,
        "net_io_counters",
        lambda **kwargs: {"eth0": SimpleNamespace(**dict.fromkeys(NETWORK_FIELDS, net.value))},
    )
    storage = Mock(
        return_value=[
            {
                "mountpoint": "/",
                "total_bytes": 100,
                "used_bytes": 40,
                "free_bytes": 60,
                "used_percent": 40,
            }
        ]
    )
    monkeypatch.setattr(home, "storage_info", storage)
    return clock, cpu, net, cpu_type, storage


def test_cached_snapshot_primes_rates_and_reuses_real_counter_semantics(measurements):
    clock, cpu, net, cpu_type, storage = measurements
    service = HomeSnapshotService()
    assert service.cached is None
    first = service.sample()
    assert first["cpu_percent"] is None
    assert first["download_bytes_per_second"] is None
    assert first["ram_percent"] == 50
    clock.now += 2
    assert service.sample() is first
    clock.now += 3
    cpu.value = cpu_type(110, 20, 210, 20, 15)
    net.value += 500
    next_sample = service.sample()
    # Guest is excluded; iowait is idle: 10 busy / 30 elapsed CPU time.
    assert next_sample["cpu_percent"] == pytest.approx(100 / 3)
    assert next_sample["download_bytes_per_second"] == 100
    assert next_sample["interval_seconds"] == 5
    assert storage.call_count == 1


def test_idle_gap_counter_reset_and_missing_sources_never_become_zero(measurements, monkeypatch):
    clock, cpu, net, cpu_type, _ = measurements
    service = HomeSnapshotService()
    service.sample()
    clock.now += 20
    cpu.value = cpu_type(200, 40, 400, 20, 10)
    net.value += 100
    gap = service.sample()
    assert gap["cpu_percent"] is None
    assert gap["upload_bytes_per_second"] is None
    clock.now += 5
    cpu.value = cpu_type(1, 1, 1, 1, 0)
    net.value = 0
    reset = service.sample()
    assert reset["cpu_percent"] is None
    assert reset["download_bytes_per_second"] is None
    clock.now += 5
    monkeypatch.setattr(psutil, "virtual_memory", Mock(side_effect=OSError))
    monkeypatch.setattr(psutil, "net_io_counters", Mock(side_effect=psutil.AccessDenied))
    unavailable = service.sample()
    assert unavailable["ram_percent"] is None
    assert unavailable["upload_bytes_per_second"] is None
    assert "RAM measurements unavailable" in unavailable["warnings"]


def test_zero_traffic_is_real_and_storage_is_cached_separately(measurements):
    clock, cpu, _, cpu_type, storage = measurements
    service = HomeSnapshotService()
    service.sample()
    clock.now += 5
    cpu.value = cpu_type(100, 20, 210, 10, 5)
    sample = service.sample()
    assert sample["cpu_percent"] == 0
    assert sample["upload_bytes_per_second"] == 0
    assert storage.call_count == 1
    clock.now += 30
    service.sample()
    assert storage.call_count == 2


def test_multiple_home_clients_share_one_collection(measurements):
    service = HomeSnapshotService()
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: service.sample(), range(10)))
    assert all(result is results[0] for result in results)
    assert measurements[-1].call_count == 1


def test_read_only_endpoint_creates_no_persistent_work(client):
    database = client.app.state.monitor.database
    with database.session() as db:
        before = {
            table.name: db.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }
    response = client.get("/api/home/snapshot")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["scope"] == "system-wide"
    assert body["cpu_percent"] is None
    assert body["active_process_sessions"] == []
    assert body["active_system_sessions"] == []
    assert body["ram_total_bytes"] > 0
    assert body["storage"]
    assert client.get("/api/home/snapshot").json()["timestamp"] == body["timestamp"]
    with database.session() as db:
        after = {
            table.name: db.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }
    assert before == after
    assert not client.app.state.monitor.tasks
    assert not client.app.state.system_monitor.tasks


def test_home_includes_real_active_sessions_without_changing_them(client, target):
    params, _ = target
    process = client.post("/api/sessions", json=params).json()
    system = client.post("/api/system/sessions", json={"sample_interval_seconds": 0.2}).json()
    body = client.get("/api/home/snapshot").json()
    assert body["active_process_sessions"][0]["id"] == process["id"]
    assert body["active_system_sessions"][0]["id"] == system["id"]
    assert client.get(f"/api/sessions/{process['id']}").json()["state"] == "running"
    assert client.get(f"/api/system/sessions/{system['id']}").json()["state"] == "running"
    assert client.post(f"/api/sessions/{process['id']}/stop").status_code == 200
    assert client.post(f"/api/system/sessions/{system['id']}/stop").status_code == 200


def test_home_retains_browser_origin_boundary(client):
    assert (
        client.get(
            "/api/home/snapshot", headers={"Origin": "https://untrusted.invalid"}
        ).status_code
        == 403
    )
