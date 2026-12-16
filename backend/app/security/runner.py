"""Read-only scanners operate on private bounded snapshots, never project cwd."""

import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from app.agents.files import checked_path, read_bounded
from app.agents.scanner_support import scanner_executable, scanner_failure
from app.agents.scanners import EXTENSIONS, IGNORED, run_scanner, scan_source, scanner_available
from app.security.normalize import npm_findings, pip_findings, source_findings
from app.security.policy import LEVELS, SCANNERS

MAX_FINDINGS = 500
IGNORED = IGNORED | {
    "dist",
    "build",
    ".build-venv",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".aws",
    ".codex",
    ".agents",
    "coverage",
    "htmlcov",
    "test-results",
    "playwright-report",
    ".cache",
    ".ruff_cache",
    ".next",
    ".nuxt",
    ".svelte-kit",
}
TEST_DIRECTORIES = {
    "tests",
    "test",
    "__tests__",
    "fixtures",
    "e2e",
    "security-e2e",
    "agent-e2e",
    "integration-e2e",
}


def manifest_kind(name):
    if name in {"package.json", "package-lock.json", "npm-shrinkwrap.json"}:
        return "npm"
    if (name.startswith("requirements") and name.endswith((".txt", ".lock"))) or name in {
        "pyproject.toml",
        "poetry.lock",
        "uv.lock",
    }:
        return "python"
    return None


def snapshot_project(root, destination):
    root = checked_path(root)
    if not root.is_dir():
        raise PermissionError("Authorized target must be a directory")
    fixture_scope = root.name.lower() in TEST_DIRECTORIES or any(
        parent.name.lower() == "fixtures" for parent in root.parents
    )
    files, manifests, skipped, exclusions, total, visited = [], [], [], [], 0, 0

    def excluded(path):
        if len(exclusions) < 40:
            exclusions.append(path.relative_to(root).as_posix())

    def report():
        return {
            "files": files,
            "manifests": manifests,
            "bytes": total,
            "skipped": skipped,
            "scope_exclusions": exclusions,
        }

    for directory, directories, names in os.walk(
        root, followlinks=False, onerror=lambda _: skipped.append("unreadable directory")
    ):
        visited += 1
        if visited > 1000:
            skipped.append("directory limit")
            break
        safe_directories = []
        for name in sorted(directories):
            path = Path(directory, name)
            if name.lower() in IGNORED or (not fixture_scope and name.lower() in TEST_DIRECTORIES):
                excluded(path)
                continue
            if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
                skipped.append("linked directory excluded")
            elif (path / "pyvenv.cfg").is_file():
                excluded(path)
            else:
                safe_directories.append(name)
        directories[:] = safe_directories
        for name in sorted(names):
            path = Path(directory, name)
            if not fixture_scope and re.search(r"\.(?:test|spec)\.[^.]+$", name, re.IGNORECASE):
                excluded(path)
                continue
            kind = manifest_kind(name)
            if path.suffix not in EXTENSIONS and not kind:
                continue
            relative = path.relative_to(root).as_posix()
            try:
                content = read_bounded(path, root, limit=2 * 1024**2 if kind else 65536)
            except (OSError, ValueError):
                skipped.append(relative)
                continue
            if len(files) + len(manifests) >= 512 or total + len(content) > 8 * 1024**2:
                skipped.append("snapshot limit")
                return report()
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            total += len(content)
            (manifests if kind else files).append(relative)
    return report()


def npm_command():
    npm = shutil.which("npm")
    if not npm:
        return None
    if os.name == "nt":
        # Never feed a .cmd shim or an untrusted command string to cmd.exe.
        node = shutil.which("node")
        script = Path(npm).parent / "node_modules/npm/bin/npm-cli.js"
        return [node, str(script)] if node and script.is_file() else None
    return [npm]


def available(config):
    pip = scanner_executable(config.security_pip_audit_executable, "pip-audit")
    return {
        "pip-audit": bool(pip),
        "npm-audit": bool(npm_command()),
        "bandit": scanner_available("bandit", config),
        "semgrep": scanner_available("semgrep", config),
    }


def pinned_inventory(content):
    versions = {}
    try:
        decoded = content.decode(
            "utf-16" if content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        )
    except UnicodeError:
        raise ValueError("Python inventory must be UTF-8 or BOM-marked UTF-16") from None
    for line in decoded.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([A-Za-z0-9][A-Za-z0-9.!+_-]*)", line)
        if not match:
            raise ValueError(
                "Python audit needs a flat name==version inventory; includes, "
                "ranges, URLs and options are not executed. Supply a separate "
                "requirements-audit.lock exported from the already resolved environment "
                "with python -m pip freeze; do not overwrite source requirements."
            )
        name, version = match.groups()
        equivalent = next(
            (
                key
                for key in versions
                if re.sub(r"[-_.]+", "-", key.lower()) == re.sub(r"[-_.]+", "-", name.lower())
            ),
            None,
        )
        if equivalent and versions[equivalent] != version:
            raise ValueError("Conflicting pinned versions")
        versions[equivalent or name] = version
    if not versions or len(versions) > 1000:
        raise ValueError("Empty or oversized Python inventory")
    return versions


class AuditRunner:
    def __init__(self, target, coverage, config, python_lock=None):
        self.target, self.coverage, self.config = target, coverage, config
        self.python_lock = python_lock
        self.deadline = time.monotonic() + config.investigation_timeout_seconds
        self.availability = available(config)
        py = any(Path(f).suffix == ".py" for f in coverage["files"])
        self.applicable = {
            "pip-audit": bool(
                python_lock
                or any(manifest_kind(Path(f).name) == "python" for f in coverage["manifests"])
            ),
            "npm-audit": any(manifest_kind(Path(f).name) == "npm" for f in coverage["manifests"]),
            "bandit": py,
            "semgrep": bool(coverage["files"]),
        }

    def run(self, scanner):
        record = {"scanner": scanner, "status": "not_applicable", "findings": [], "errors": []}
        if scanner not in SCANNERS:
            raise ValueError("Unsupported scanner")
        if not self.applicable[scanner]:
            return record
        if not self.availability[scanner]:
            return {
                **record,
                "status": "unavailable",
                "errors": [scanner_failure(scanner, {"error": "unavailable"})],
            }
        if time.monotonic() >= self.deadline:
            return {
                **record,
                "status": "incomplete",
                "errors": [scanner_failure(scanner, {"error": "audit_timeout"})],
            }
        record["status"] = "completed"
        try:
            if scanner in {"bandit", "semgrep"}:
                remaining = min(self.config.tool_timeout_seconds, self.deadline - time.monotonic())
                if remaining <= 0:
                    raise ValueError("Audit time budget exhausted")
                result = scan_source(
                    self.target,
                    scanner,
                    self.config.model_copy(update={"tool_timeout_seconds": remaining}),
                )
                record["findings"] = source_findings(scanner, result.get("findings", []))
                if result["status"] != "completed":
                    record.update(
                        status=result["status"], errors=[scanner_failure(scanner, result)]
                    )
                coverage = result.get("coverage", {})
                if (
                    coverage.get("truncated")
                    or coverage.get("skipped")
                    or result.get("scanner_errors")
                    or result.get("finding_count", 0) > len(record["findings"])
                ):
                    record.update(
                        status="incomplete",
                        errors=(
                            result.get("scanner_errors")
                            or ["Source scanner reported partial coverage/errors or finding limit"]
                        ),
                    )
            else:
                self.dependencies(scanner, record)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            # Never persist raw scanner output, stderr, credentials or command lines.
            record.update(
                status="incomplete",
                errors=[
                    str(exc)
                    if isinstance(exc, ValueError)
                    else "Scanner output or input could not be validated"
                ],
            )
        if self.coverage["skipped"] and record["status"] == "completed":
            record.update(
                status="incomplete",
                errors=["Some supported project files were excluded or unreadable"],
            )
        if len(record["findings"]) > MAX_FINDINGS:
            record["findings"].sort(key=lambda f: -LEVELS.get(f["severity"], 2.5))
            record["findings"] = record["findings"][:MAX_FINDINGS]
            record.update(status="incomplete", errors=["Finding limit reached"])
        return record

    def invoke(self, argv):
        scanner = "npm-audit" if "audit" in argv else "pip-audit"
        remaining = min(self.config.tool_timeout_seconds, self.deadline - time.monotonic())
        if remaining <= 0:
            raise ValueError(scanner_failure(scanner, {"error": "audit_timeout"}))
        result = run_scanner(argv, remaining, network=True)
        if result["status"] != "completed":
            raise ValueError(scanner_failure(scanner, result))
        if result["returncode"] not in (0, 1):
            raise ValueError(scanner_failure(scanner, result))
        try:
            return json.loads(result["output"].lstrip("\ufeff"))
        except ValueError:
            raise ValueError(
                scanner_failure(scanner, {**result, "error": "invalid_scanner_output"})
            ) from None

    def dependencies(self, scanner, record):
        if scanner == "pip-audit":
            targets = [
                p for p in self.coverage["manifests"] if manifest_kind(Path(p).name) == "python"
            ]
            if self.python_lock:
                targets = [self.python_lock]
            # Prefer an explicit flat lock over an unresolved requirements file.
            targets = [p for p in targets if Path(p).name.startswith("requirements")]
            if not self.python_lock:
                manifest_dirs = {
                    str(Path(p).parent)
                    for p in self.coverage["manifests"]
                    if manifest_kind(Path(p).name) == "python"
                }
                if manifest_dirs - {str(Path(p).parent) for p in targets}:
                    raise ValueError("A Python project has no supported pinned inventory")
            preferred = {str(Path(p).parent) for p in targets if p.endswith(".lock")}
            targets = [
                p for p in targets if p.endswith(".lock") or str(Path(p).parent) not in preferred
            ]
            if not targets:
                raise ValueError(
                    "No supported pinned requirements inventory; Python project "
                    "resolution is intentionally disabled"
                )
        else:
            targets = [
                p
                for p in self.coverage["manifests"]
                if Path(p).name in {"package-lock.json", "npm-shrinkwrap.json"}
            ]
            manifest_dirs = {
                str(Path(p).parent)
                for p in self.coverage["manifests"]
                if Path(p).name == "package.json"
            }
            if manifest_dirs - {str(Path(p).parent) for p in targets}:
                raise ValueError(
                    "An npm project has no package lock; no installation or lock "
                    "generation was attempted"
                )
        if not targets or len(targets) > 4:
            raise ValueError("Missing inventory or dependency manifest limit exceeded")
        for relative in targets:
            path = self.target / relative
            if scanner == "pip-audit":
                versions = pinned_inventory(read_bounded(path, self.target, limit=2 * 1024**2))
                command = scanner_executable(self.config.security_pip_audit_executable, "pip-audit")
                with tempfile.TemporaryDirectory(prefix="appmonitor-pip-cache-") as cache:
                    # PowerShell 5.1 exports UTF-16. Hand pip-audit only our validated
                    # flat ASCII pins, never includes/options or the original file.
                    inventory = Path(cache, "requirements.txt")
                    # Binary UTF-8 output keeps LF endings and excludes a BOM on every OS.
                    inventory.write_bytes(
                        "".join(f"{name}=={v}\n" for name, v in versions.items()).encode("utf-8")
                    )
                    data = self.invoke(
                        [
                            str(command),
                            "--disable-pip",
                            "--no-deps",
                            "--progress-spinner",
                            "off",
                            "--timeout",
                            str(max(1, min(10, int(self.deadline - time.monotonic())))),
                            "--cache-dir",
                            cache,
                            "-r",
                            str(inventory),
                            "--format",
                            "json",
                        ]
                    )
                found, skipped = pip_findings(data, versions, relative)
                record["findings"].extend(found)
                if skipped:
                    record.update(
                        status="incomplete", errors=["Some pinned packages could not be audited"]
                    )
            else:
                lock = json.loads(read_bounded(path, self.target, limit=2 * 1024**2))
                if lock.get("lockfileVersion") not in (2, 3) or not isinstance(
                    lock.get("packages"), dict
                ):
                    raise ValueError("npm audit requires lockfile version 2 or 3")
                if len(lock["packages"]) > 10000 or any(
                    v.get("link") for v in lock["packages"].values()
                ):
                    raise ValueError("Oversized or linked/workspace lockfiles are not supported")
                manifest = path.with_name("package.json")
                package = json.loads(read_bounded(manifest, self.target))
                if package.get("workspaces"):
                    raise ValueError("Workspace audits are not supported by this bounded adapter")
                with tempfile.TemporaryDirectory(prefix="appmonitor-npm-config-") as home:
                    user_config = Path(home, "user.npmrc")
                    global_config = Path(home, "global.npmrc")
                    user_config.touch()
                    global_config.touch()
                    data = self.invoke(
                        [
                            *npm_command(),
                            "--prefix",
                            str(path.parent),
                            "audit",
                            "--package-lock-only",
                            "--ignore-scripts",
                            "--json",
                            "--no-fund",
                            "--no-update-notifier",
                            "--registry=https://registry.npmjs.org",
                            "--userconfig",
                            str(user_config),
                            "--globalconfig",
                            str(global_config),
                            "--cache",
                            str(Path(home, "cache")),
                        ]
                    )
                record["findings"].extend(npm_findings(data, lock, relative))
