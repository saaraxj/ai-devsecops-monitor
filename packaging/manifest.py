"""Non-secret build provenance beside the generated executable, never committed."""

import hashlib
import json
import platform
import runpy
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

executable = Path(sys.argv[1])
manifest = {
    "app_version": runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "backend/app/__init__.py")
    )["__version__"],
    "platform": platform.platform(),
    "python": platform.python_version(),
    "node": subprocess.check_output(["node", "--version"], text=True).strip(),
    "sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
    "source": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "source_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"])),
    "frontend_lock_sha256": hashlib.sha256(
        Path("frontend/package-lock.json").read_bytes()
    ).hexdigest(),
    "packages": sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions()),
}
executable.with_suffix(".build.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
