"""Keep immutable bundle resources separate from persistent per-user state."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def frontend_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "frontend"
    return Path(__file__).resolve().parents[3] / "frontend" / "dist"


@dataclass(frozen=True)
class UserPaths:
    root: Path

    @classmethod
    def default(cls):
        if os.name == "nt":
            base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        return cls(base / "AppMonitorAI")

    @property
    def database_url(self):
        return f"sqlite:///{(self.root / 'data' / 'appmonitor.db').as_posix()}"

    def initialize(self):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name in ("data", "logs", "cache", "cache/matplotlib", "cache/joblib"):
            (self.root / name).mkdir(parents=True, exist_ok=True, mode=0o700)
        # Set before importing Matplotlib/sklearn; never write into _MEIPASS or CWD.
        os.environ["MPLCONFIGDIR"] = str(self.root / "cache" / "matplotlib")
        os.environ["JOBLIB_TEMP_FOLDER"] = str(self.root / "cache" / "joblib")
