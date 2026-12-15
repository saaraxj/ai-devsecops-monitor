import importlib.util
import json
import os
import signal
import subprocess  # nosec B404
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from app.agents.files import checked_path, read_bounded
from app.agents.scanner_support import failure_kind, scanner_executable, scanner_failure

EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx"}
IGNORED = {".git", ".venv", "venv", "node_modules", "__pycache__", "data", "reports"}
MAX_OUTPUT = 2 * 1024**2
DLL_DIRECTORY_LOCK = threading.Lock()


@contextmanager
def scanner_dll_directory(internal_worker):
    # PyInstaller's SetDllDirectory is inherited by external Windows processes.
    # Clear it only around CreateProcess, then restore it even if launch fails.
    # Serialize ALL scanner launches so a bundled Bandit worker cannot inherit
    # another scanner's temporarily cleared directory.
    with DLL_DIRECTORY_LOCK:
        if sys.platform != "win32" or not getattr(sys, "frozen", False) or internal_worker:
            yield
            return
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetDllDirectoryW.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p]
        kernel.SetDllDirectoryW.argtypes = [ctypes.c_wchar_p]
        previous = ctypes.create_unicode_buffer(32768)
        if kernel.GetDllDirectoryW(len(previous), previous) >= len(previous):
            raise OSError("DLL directory could not be saved")
        if not kernel.SetDllDirectoryW(None):
            raise OSError("DLL directory could not be cleared")
        try:
            yield
        finally:
            if not kernel.SetDllDirectoryW(previous.value or None):
                raise OSError("DLL directory could not be restored")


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
    try:
        with tempfile.TemporaryDirectory(prefix="appmonitor-scanner-home-") as directory:
            return _run_scanner(argv, timeout, Path(directory), network=network)
    except OSError as exc:
        code = getattr(exc, "winerror", None)
        return {
            "status": "error",
            "error": "scanner_launch_not_found"
            if isinstance(exc, FileNotFoundError)
            else "scanner_permission_denied"
            if isinstance(exc, PermissionError)
            else "scanner_launch_failed",
            "diagnostic": "platform"
            if code in {193, 216}
            else "runtime"
            if code in {126, 127, 1114}
            else None,
        }


def _run_scanner(argv: list[str], timeout: float, directory: Path, *, network=False):
    # argv is built only from fixed scanner commands and a private snapshot.
    # taskkill/killpg below address scanner-owned children, never a target PID.
    # Scanner children do not inherit Gemini credentials or cloud identity headers.
    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper()
        in {
            "PATH",
            "SYSTEMROOT",
            "SYSTEMDRIVE",
            "WINDIR",
            "PATHEXT",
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
        PYTHONIOENCODING="utf-8",
        PYTHONUTF8="1",
        APPDATA=str(directory / "roaming"),
        LOCALAPPDATA=str(directory / "local"),
    )
    for name in ("roaming", "local"):
        (directory / name).mkdir()
    # An absolute configured CLI may not be on Explorer's inherited PATH.
    # Its sibling pysemgrep/native helper launchers still need to be discoverable.
    executable_directory = str(Path(argv[0]).parent)
    environment["PATH"] = os.pathsep.join([executable_directory, environment.get("PATH", "")])
    internal_worker = getattr(sys, "frozen", False) and argv[:2] == [
        sys.executable,
        "--bandit-worker",
    ]
    if internal_worker:
        # Let a frozen scanner child reuse its live parent's extraction directory.
        # Preserve only PyInstaller bootloader bookkeeping, never user/SDK secrets.
        environment.update({k: v for k, v in os.environ.items() if k.startswith("_PYI_")})
    elif getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        bundle = Path(sys._MEIPASS)
        environment["PATH"] = os.pathsep.join(
            value
            for value in environment["PATH"].split(os.pathsep)
            if value and not Path(value.strip('"')).is_relative_to(bundle)
        )
    process = None
    try:
        with scanner_dll_directory(internal_worker):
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
    except OSError:
        if process is not None:
            stop_owned_process(process)
            process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
        raise
    chunks, stderr_chunks, size, overflow = [], [], 0, threading.Event()
    output_lock = threading.Lock()

    def consume(stream, retained, limit):
        nonlocal size
        kept = 0
        while chunk := stream.read(65536):
            with output_lock:
                size += len(chunk)
                exceeded = size > MAX_OUTPUT and not overflow.is_set()
                if exceeded:
                    overflow.set()
            if exceeded:
                stop_owned_process(process)
                break
            if not overflow.is_set() and kept < limit:
                retained.append(chunk[: limit - kept])
                kept += len(chunk)

    # Semgrep emits progress/warnings on stderr even with --json. Do not mix it
    # into the machine-readable stdout or expose its unstructured diagnostics.
    readers = [
        threading.Thread(target=consume, args=(process.stdout, chunks, MAX_OUTPUT), daemon=True),
        threading.Thread(target=consume, args=(process.stderr, stderr_chunks, 65536), daemon=True),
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
    diagnostic = failure_kind(b"".join(stderr_chunks).decode("utf-8", errors="replace"))
    if (process.returncode & 0xFFFFFFFF) in {0xC0000135, 0xC0000142, 0xC000007B}:
        diagnostic = "runtime"
    return {
        "status": "completed",
        "returncode": process.returncode,
        "output": b"".join(chunks).decode("utf-8-sig", errors="replace"),
        "diagnostic": diagnostic,
    }


def scanner_available(scanner, config):
    if scanner == "bandit":
        return importlib.util.find_spec("bandit") is not None
    return bool(scanner_executable(config.semgrep_executable, "semgrep"))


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
            # The authorized snapshot already defines scope. Without an explicit
            # private ignore file, Semgrep's built-in defaults silently skip
            # copied tests/fixtures even when those directories were selected.
            (target / ".semgrepignore").write_text(
                "# Scan the bounded snapshot.\n", encoding="utf-8"
            )
            argv = [
                str(scanner_executable(config.semgrep_executable, "semgrep")),
                "scan",
                "--config",
                str(Path(__file__).with_name("semgrep_rules.yml")),
                "--project-root",
                str(target),
                "--json",
                "--metrics=off",
                "--oss-only",
                "--jobs",
                "1",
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
            return {**result, "message": scanner_failure(scanner, result)}
        if result["returncode"] not in ((0, 1) if scanner == "bandit" else (0,)):
            return {
                "status": "error",
                "error": "scanner_failed",
                "returncode": result["returncode"],
                "diagnostic": result.get("diagnostic"),
                "message": scanner_failure(scanner, result),
            }
        try:
            data = json.loads(result["output"].lstrip("\ufeff"))
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise ValueError("Missing source scanner inventory")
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
        except (ValueError, KeyError, TypeError, AttributeError):
            result = {**result, "error": "invalid_scanner_output"}
            return {
                "status": "error",
                "error": "invalid_scanner_output",
                "message": scanner_failure(scanner, result),
            }
        scanner_errors = (
            ["Scanner reported parse/target errors; coverage is incomplete"]
            if data.get("errors")
            else []
        )
        if scanner == "semgrep":
            scanned = (
                data.get("paths", {}).get("scanned")
                if isinstance(data.get("paths"), dict)
                else None
            )
            if (
                not isinstance(scanned, list)
                or not all(isinstance(name, str) for name in scanned)
                or len(set(scanned)) < coverage["files"]
            ):
                scanner_errors.append(
                    "Semgrep did not confirm all copied source targets; inspect ignore/language "
                    "support and the standalone JSON paths inventory"
                )
        return {
            "status": "completed",
            "scanner": scanner,
            "findings": findings,
            "finding_count": len(data.get("results", [])),
            "coverage": coverage,
            "scanner_errors": scanner_errors,
            "limitations": "Bounded static findings; not performance causation or full security.",
        }
