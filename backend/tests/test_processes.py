from unittest.mock import Mock, PropertyMock

import psutil
import pytest


@pytest.mark.parametrize(
    "invalid_fields",
    [
        {"create_time": 0.0},
        {"create_time": -1.0},
        {"create_time": float("nan")},
        {"create_time": float("inf")},
        {"create_time": None},
        {"create_time": "unavailable"},
        {"name": ""},
        {"name": "   "},
        {"name": None},
        {"pid": 0},
    ],
)
def test_process_list_skips_incomplete_entries(client, monkeypatch, invalid_fields):
    valid = [
        {"pid": 30, "name": "zeta.exe", "create_time": 1700000000.5, "username": "user"},
        {"pid": 20, "name": "Alpha.exe", "create_time": 1700000001.5, "username": None},
        {"pid": 10, "name": "Alpha.exe", "create_time": 1700000002.5, "username": "user"},
    ]
    incomplete = {**valid[0], "pid": 40, **invalid_fields}
    iterator = Mock(
        return_value=[Mock(info=valid[0]), Mock(info=incomplete)]
        + [Mock(info=entry) for entry in valid[1:]]
    )
    monkeypatch.setattr("app.monitoring.processes.psutil.process_iter", iterator)

    response = client.get("/api/processes")

    assert response.status_code == 200
    assert response.json() == [valid[2], valid[1], valid[0]]
    iterator.assert_called_once_with(["pid", "name", "create_time", "username"], ad_value=None)


@pytest.mark.parametrize("failure", [psutil.AccessDenied(40), psutil.NoSuchProcess(40)])
def test_process_list_continues_after_metadata_failure(client, monkeypatch, failure):
    valid = {"pid": 30, "name": "app.exe", "create_time": 1700000000.5, "username": None}
    inaccessible = Mock()
    type(inaccessible).info = PropertyMock(side_effect=failure)
    monkeypatch.setattr(
        "app.monitoring.processes.psutil.process_iter",
        lambda *args, **kwargs: [inaccessible, Mock(info=valid)],
    )

    response = client.get("/api/processes")

    assert response.status_code == 200
    assert response.json() == [valid]


def test_process_list_skips_missing_required_metadata(client, monkeypatch):
    valid = {"pid": 30, "name": "app.exe", "create_time": 1700000000.5, "username": None}
    monkeypatch.setattr(
        "app.monitoring.processes.psutil.process_iter",
        lambda *args, **kwargs: [Mock(info={"pid": 40}), Mock(info=valid)],
    )

    response = client.get("/api/processes")

    assert response.status_code == 200
    assert response.json() == [valid]
