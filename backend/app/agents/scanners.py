import importlib.util
import json
import os
import shutil
import signal
import subprocess  # nosec B404
import sys
import tempfile
import threading
from pathlib import Path

from app.agents.files import checked_path, read_bounded

EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx"}
IGNORED = {".git", ".venv", "venv", "node_modules", "__pycache__", "data", "reports"}
MAX_OUTPUT = 2 * 1024**2


def stop_owned_process(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
        if taskkill.is_file():
            subprocess.run(
                [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )  # nosec B603
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def run_scanner(argv: list[str], timeout: float, *, network=False):
    with tempfile.TemporaryDirectory(prefix="appmonitor-scanner-home-") as directory:
        return _run_scanner(argv, timeout, Path(directory), network=network)


def _run_scanner(argv: list[str], timeout: float, directory: Path, *, network=False):
    # argv is built only from fixed scanner commands and a private snapshot.
    # taskkill/killpg below address scanner-owned children, never a target PID.
    # Scanner children do not inherit Gemini credentials or cloud identity headers.
    environment = {
        key: value
        for key, value in os.environ.items()
        if key
        in {
            "PATH",
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "TMPDIR",
            "LANG",
            "LC_ALL",
            "PYTHONIOENCODING",
        }
    }
    if network:
        # Dependency feeds require the operator's standard proxy/CA transport.
        # Do not forward SDK credentials, identity headers or project settings.
        transport = {
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "no_proxy",
            "SSL_CERT_FILE",
            "REQUESTS_CA_BUNDLE",
            "CURL_CA_BUNDLE",
            "NODE_EXTRA_CA_CERTS",
        }
        environment.update({k: v for k, v in os.environ.items() if k in transport})
    environment.update(
        SEMGREP_SEND_METRICS="off",
        SEMGREP_ENABLE_VERSION_CHECK="0",
        HOME=str(directory),
        USERPROFILE=str(directory),
        XDG_CACHE_HOME=str(directory / "cache"),
        SEMGREP_SETTINGS_FILE=str(directory / "settings.yml"),
        SEMGREP_LOG_FILE=str(directory / "semgrep.log"),
    )
    if getattr(sys, "frozen", False):
        # Let a frozen scanner child reuse its live parent's extraction directory.
        # Preserve only PyInstaller bootloader bookkeeping, never user/SDK secrets.
        environment.update({k: v for k, v in os.environ.items() if k.startswith("_PYI_")})
    process = subprocess.Popen(  # nosec B603
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
        env=environment,
        cwd=directory,
        start_new_session=os.name != "nt",
        creationflags=(
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if os.name == "nt"
        else 0,
    )
    chunks, size, overflow = [], 0, threading.Event()
    output_lock = threading.Lock()

    def consume(stream, retain):
        nonlocal size
        while chunk := stream.read(65536):
            with output_lock:
                size += len(chunk)
                exceeded = size > MAX_OUTPUT and not overflow.is_set()
                if exceeded:
                    overflow.set()
            if exceeded:
                stop_owned_process(process)
                break
            if retain and not overflow.is_set():
                chunks.append(chunk)

    # Semgrep emits progress/warnings on stderr even with --json. Do not mix it
    # into the machine-readable stdout or expose its unstructured diagnostics.
    readers = [
        threading.Thread(target=consume, args=(process.stdout, True), daemon=True),
        threading.Thread(target=consume, args=(process.stderr, False), daemon=True),
    ]
    for reader in readers:
        reader.start()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_owned_process(process)
        process.wait(timeout=5)
        return {"status": "error", "error": "scanner_timeout"}
    finally:
        for reader in readers:
            reader.join(timeout=2)
        process.stdout.close()
        process.stderr.close()
    if overflow.is_set():
        return {"status": "error", "error": "scanner_output_limit"}
    return {
        "status": "completed",
        "returncode": process.returncode,
        "output": b"".join(chunks).decode("utf-8", errors="replace"),
    }


def scanner_available(scanner, config):
    if scanner == "bandit":
        return importlib.util.find_spec("bandit") is not None
    executable = config.semgrep_executable or shutil.which("semgrep")
    return bool(executable and Path(executable).is_absolute() and Path(executable).is_file())


def snapshot(root: Path, destination: Path):
    root = checked_path(root)
    copied, total, visited, skipped, truncated = 0, 0, 0, 0, False
    if not root.is_dir():
        raise PermissionError("Scan target must be a configured directory")
    for directory, directories, files in os.walk(root, followlinks=False):
        directories[:] = [
            name
            for name in directories
            if name not in IGNORED
            and not Path(directory, name).is_symlink()
            and not getattr(Path(directory, name), "is_junction", lambda: False)()
        ]
        visited += 1
        if visited > 1000:
            truncated = True
            break
        for name in sorted(files):
            source = Path(directory, name)
            if source.suffix not in EXTENSIONS:
                continue
            try:
                content = read_bounded(source, root)
            except (OSError, ValueError):
                skipped += 1
                continue
            if copied >= 128 or total + len(content) > 1024**2:
                truncated = True
                break
            target = destination / source.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            copied += 1
            total += len(content)
        if truncated:
            break
    return {"files": copied, "bytes": total, "skipped": skipped, "truncated": truncated}


def scan_source(root: Path, scanner, config):
    if not scanner_available(scanner, config):
        return {"status": "unavailable", "error": f"{scanner}_not_installed"}
    with tempfile.TemporaryDirectory(prefix="appmonitor-scan-") as directory:
        target = Path(directory)
        coverage = snapshot(root, target)
        if not coverage["files"]:
            return {
                "status": "unavailable",
                "error": "no_supported_source_files",
                "coverage": coverage,
            }
        if scanner == "bandit":
            argv = [
                sys.executable,
                *(["--bandit-worker"] if getattr(sys, "frozen", False) else ["-m", "bandit"]),
                "-r",
                str(target),
                "-f",
                "json",
                "--ignore-nosec",
                "-q",
            ]
        else:
            argv = [
                str(config.semgrep_executable or shutil.which("semgrep")),
                "scan",
                "--config",
                str(Path(__file__).with_name("semgrep_rules.yml")),
                "--json",
                "--metrics=off",
                "--disable-version-check",
                "--no-git-ignore",
                "--timeout",
                "5",
                "--max-target-bytes",
                "65536",
                str(target),
            ]
        result = run_scanner(argv, config.tool_timeout_seconds)
        if result["status"] != "completed":
            return result
        if result["returncode"] not in ((0, 1) if scanner == "bandit" else (0,)):
            return {
                "status": "error",
                "error": "scanner_failed",
                "returncode": result["returncode"],
            }
        try:
            data = json.loads(result["output"])
            findings = []
            for item in data.get("results", [])[:100]:
                path = Path(item["filename"] if scanner == "bandit" else item["path"])
                relative = (
                    path.relative_to(target).as_posix()
                    if path.is_relative_to(target)
                    else path.name
                )
                if scanner == "bandit":
                    findings.append(
                        {
                            "rule": item["test_id"],
                            "severity": item["issue_severity"],
                            "file": relative,
                            "line": item["line_number"],
                            "description": item["issue_text"],
                        }
                    )
                else:
                    findings.append(
                        {
                            "rule": item["check_id"],
                            "severity": item["extra"]["severity"],
                            "file": relative,
                            "line": item["start"]["line"],
                            "description": item["extra"]["message"],
                        }
                    )
        except (ValueError, KeyError, TypeError):
            return {"status": "error", "error": "invalid_scanner_output"}
        return {
            "status": "completed",
            "scanner": scanner,
            "findings": findings,
            "finding_count": len(data.get("results", [])),
            "coverage": coverage,
            "scanner_errors": data.get("errors", [])[:10],
            "limitations": "Bounded static findings; not performance causation or full security.",
        }
