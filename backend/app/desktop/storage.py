import json
import os
import tempfile
import threading
from pathlib import Path


def atomic_write(path: Path, content: bytes):
    """Replace only a complete file; state survives a failed write or power loss."""
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def read_json(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


PREFERENCES = {
    "appmonitor.theme": {"light", "dark", "system"},
    "appmonitor.motion": {"system", "reduced"},
    "appmonitor.sidebar": {"collapsed", "expanded"},
    "appmonitor.displayName": None,
}


def valid_preference(key, value):
    return (
        key in PREFERENCES
        and isinstance(value, str)
        and len(value) <= 40
        and (PREFERENCES[key] is None or value in PREFERENCES[key])
    )


class PreferenceStore:
    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()

    def get(self):
        with self.lock:
            return {k: v for k, v in read_json(self.path).items() if valid_preference(k, v)}

    def set(self, key, value):
        if not valid_preference(key, value):
            raise ValueError("Unsupported desktop preference")
        with self.lock:
            values = read_json(self.path)
            values = {k: v for k, v in values.items() if valid_preference(k, v)}
            values[key] = value
            atomic_write(self.path, json.dumps(values).encode("utf-8"))
