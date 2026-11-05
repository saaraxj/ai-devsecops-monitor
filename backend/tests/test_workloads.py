from types import SimpleNamespace

import pytest

from sample_apps import workloads


@pytest.mark.parametrize("scenario", ["normal", "cpu", "memory", "network", "disk"])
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
