from types import SimpleNamespace

import pytest

from sample_apps import workloads


@pytest.mark.parametrize(
    "scenario", ["normal", "cpu", "memory", "threads", "network", "disk", "errors"]
)
def test_demo_workloads_are_bounded_and_clean_owned_files(tmp_path, monkeypatch, scenario):
    temporary = workloads.tempfile.TemporaryDirectory
    monkeypatch.setattr(
        workloads.tempfile, "TemporaryDirectory", lambda **kwargs: temporary(dir=tmp_path, **kwargs)
    )
    workloads.run(SimpleNamespace(scenario=scenario, seconds=0.03, warmup=0, mib=1))
    assert list(tmp_path.iterdir()) == []


def test_demo_cli_rejects_unbounded_resource_requests():
    with pytest.raises(SystemExit):
        workloads.parser().parse_args(["cpu", "--seconds", "121"])
    with pytest.raises(SystemExit):
        workloads.parser().parse_args(["memory", "--mib", "1024"])


def test_thread_workload_joins_every_owned_worker(monkeypatch):
    import threading

    previous = {thread.ident for thread in threading.enumerate()}
    workloads.run(SimpleNamespace(scenario="threads", seconds=0.03, warmup=0, mib=1, threads=3))
    assert {thread.ident for thread in threading.enumerate()} == previous


def test_error_workload_records_labeled_handled_errors(capsys):
    import json

    workloads.run(SimpleNamespace(scenario="errors", seconds=0.03, warmup=0, mib=1))
    events = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    assert events and all(
        event["scenario"] == "errors" and event["level"] == "ERROR" for event in events
    )
    with pytest.raises(SystemExit):
        workloads.parser().parse_args(["threads", "--threads", "17"])
