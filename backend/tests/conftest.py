import subprocess
import sys

import psutil
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(autouse=True)
def no_live_gemini(monkeypatch):
    # Unit/regression tests must not use a developer's real provider credential.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.fixture
def settings(tmp_path):
    return Settings(f"sqlite:///{(tmp_path / 'test.db').as_posix()}", ("http://localhost:5173",))


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def target():
    # A real, bounded target: no synthetic telemetry enters the collector.
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])  # nosec B603
    try:
        yield (
            {
                "pid": child.pid,
                "process_create_time": psutil.Process(child.pid).create_time(),
                "sample_interval_seconds": 0.2,
            },
            child,
        )
    finally:
        if child.poll() is None:
            child.terminate()
        child.wait(timeout=5)
