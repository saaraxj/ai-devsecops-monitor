import time
from unittest.mock import Mock

import psutil
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect

from app.db.database import Database
from app.db.models import MetricSample, MonitoringSession, utc_now
from app.main import create_app
from app.monitoring.processes import open_process, read_sample


def start(client, target):
    response = client.post("/api/sessions", json=target[0])
    assert response.status_code == 200, response.text
    return response.json()


def wait_for_state(client, session_id, state):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        session = client.get(f"/api/sessions/{session_id}").json()
        if session["state"] == state:
            return session
        time.sleep(0.02)
    pytest.fail(f"Session did not reach {state}: {session}")


def test_health_process_list_and_origins(client, target):
    assert client.get("/api/health").json()["status"] == "ok"
    rows = client.get("/api/processes").json()
    assert any(row["pid"] == target[0]["pid"] for row in rows)
    assert all(row["create_time"] > 0 and row["name"] for row in rows)
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert (
        client.post(
            "/api/sessions", json=target[0], headers={"Origin": "https://untrusted.invalid"}
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "body",
    [
        {"pid": 0},
        {"pid": -1},
        {"pid": 2**100},
        {"pid": 1, "sample_interval_seconds": 0.01},
        {"pid": 1, "sample_interval_seconds": 61},
        {"pid": 1, "http_probe_url": "http://x"},
    ],
)
def test_invalid_start(client, body):
    assert client.post("/api/sessions", json=body).status_code == 422


def test_missing_and_stale_pid(client, target):
    assert client.post("/api/sessions", json={"pid": 2147483647}).status_code == 404
    body = {**target[0], "process_create_time": target[0]["process_create_time"] - 1}
    assert client.post("/api/sessions", json=body).status_code == 409


def test_missing_sessions_and_bad_pagination(client):
    assert client.get("/api/sessions/missing").status_code == 404
    assert client.post("/api/sessions/missing/stop").status_code == 404
    assert client.get("/api/sessions/missing/metrics").status_code == 404
    assert client.get("/api/sessions?limit=1001").status_code == 422
    assert client.get("/api/sessions?offset=-1").status_code == 422


def test_real_collection_websocket_stop_and_persistence(client, target, settings):
    session = start(client, target)
    sid = session["id"]
    assert start(client, target)["id"] == sid
    with client.websocket_connect(f"/ws/sessions/{sid}") as ws:
        sample = None
        saw_running = False
        while sample is None or not saw_running:
            event = ws.receive_json()
            if event["type"] == "session_status":
                assert event["data"]["state"] == "running"
                saw_running = True
            elif event["type"] == "metric" and sample is None:
                sample = event["data"]
        assert sample["rss_bytes"] > 0
        assert sample["threads"] >= 1
        assert sample["cpu_percent"] >= 0
        assert sample["timestamp"].endswith("Z")
        stopped = client.post(f"/api/sessions/{sid}/stop").json()
        assert stopped["state"] == "stopped"
        # Final status follows all committed metric messages.
        while True:
            event = ws.receive_json()
            if event["type"] == "session_status":
                assert event["data"]["state"] == "stopped"
                break
    assert client.post(f"/api/sessions/{sid}/stop").json() == stopped
    page = client.get(f"/api/sessions/{sid}/metrics?limit=1").json()
    assert page["items"][0] == sample
    assert page["next_after_id"] == sample["id"]
    assert client.get(f"/api/sessions/{sid}/metrics?after_id={sample['id']}").status_code == 200
    assert client.get("/api/sessions?limit=1").json()["total"] == 1
    database = Database(settings.database_url)
    try:
        with database.session() as db:
            assert db.get(MonitoringSession, sid).state == "stopped"
            assert (
                db.scalar(select(MetricSample).where(MetricSample.session_id == sid)).rss_bytes > 0
            )
    finally:
        database.engine.dispose()
    before = client.get(f"/api/sessions/{sid}/metrics").json()
    time.sleep(0.25)
    assert client.get(f"/api/sessions/{sid}/metrics").json() == before


def test_target_exit(client, target):
    session = start(client, target)
    target[1].terminate()
    target[1].wait(timeout=5)
    ended = wait_for_state(client, session["id"], "terminated")
    assert ended["stopped_at"] and ended["error"]


def test_permission_denied_at_start(client, target, monkeypatch):
    def deny(*args):
        raise psutil.AccessDenied(target[0]["pid"])

    monkeypatch.setattr("app.monitoring.service.open_process", deny)
    assert client.post("/api/sessions", json=target[0]).status_code == 403


def test_permission_lost_during_collection(client, target, monkeypatch):
    def deny(*args):
        raise psutil.AccessDenied(target[0]["pid"])

    monkeypatch.setattr("app.monitoring.service.read_sample", deny)
    session = start(client, target)
    ended = wait_for_state(client, session["id"], "error")
    assert "Permission denied" in ended["error"]
    assert client.get(f"/api/sessions/{session['id']}/metrics").json()["items"] == []


def test_cpu_priming_and_pid_reuse(monkeypatch):
    process = Mock()
    process.create_time.return_value = 10.0
    process.status.return_value = "running"
    monkeypatch.setattr("app.monitoring.processes.psutil.Process", lambda pid: process)
    assert open_process(123, 10.0) is process
    process.cpu_percent.assert_called_once_with(interval=None)
    process.create_time.return_value = 11.0
    with pytest.raises(psutil.NoSuchProcess):
        read_sample(process, 10.0)


def test_ws_replay_cursor_and_invalid_session(client, target):
    session = start(client, target)
    with client.websocket_connect(f"/ws/sessions/{session['id']}") as ws:
        while (event := ws.receive_json())["type"] != "metric":
            pass
    client.post(f"/api/sessions/{session['id']}/stop")
    cursor = event["data"]["id"]
    with client.websocket_connect(f"/ws/sessions/{session['id']}?after_id={cursor}") as ws:
        while (event := ws.receive_json())["type"] == "metric":
            assert event["data"]["id"] > cursor
        assert event["type"] == "session_status" and event["data"]["state"] == "stopped"
    with client.websocket_connect("/ws/sessions/missing") as ws:
        assert ws.receive_json()["type"] == "error"
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(
            f"/ws/sessions/{session['id']}",
            headers={"Origin": "https://untrusted.invalid"},
        ),
    ):
        pass


def test_shutdown_stops_sessions_and_restart_preserves_history(settings, target):
    with TestClient(create_app(settings)) as client:
        session = start(client, target)
    with TestClient(create_app(settings)) as client:
        row = client.get(f"/api/sessions/{session['id']}").json()
        assert row["state"] == "stopped"
        assert row["stopped_at"]


def test_unclean_restart_marks_interrupted(settings):
    database = Database(settings.database_url)
    database.initialize()
    with database.session.begin() as db:
        db.add(
            MonitoringSession(
                id="orphan",
                pid=123,
                process_name="old-target",
                process_create_time=1,
                sample_interval_seconds=1,
                started_at=utc_now(),
                state="running",
            )
        )
    database.engine.dispose()
    with TestClient(create_app(settings)) as client:
        row = client.get("/api/sessions/orphan").json()
        assert row["state"] == "interrupted"
        assert "restarted" in row["error"]
