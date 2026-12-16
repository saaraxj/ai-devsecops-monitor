"""Trusted executable lookup and fixed diagnostics; never return raw stderr."""

import os
import re
import shutil
from pathlib import Path


def scanner_executable(configured, name):
    value = configured or shutil.which(name)
    if not value:
        return None
    value = str(value).strip()
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    path = Path(os.path.expandvars(os.path.expanduser(value)))
    # Never invoke a shell shim, command string or a CWD-relative executable.
    if not path.is_absolute() or path.suffix.lower() in {".cmd", ".bat", ".ps1"}:
        return None
    return str(path) if path.is_file() else None


def failure_kind(stderr):
    """Classify bounded untrusted text into an allowlisted code, not an excerpt."""
    value = stderr.lower()
    patterns = (
        (
            "tls",
            r"certificate.verify.failed|certificate_verify_failed|sslcertverificationerror|"
            r"unable to get local issuer",
        ),
        ("proxy", r"proxyerror|proxy error|proxy authentication|407 proxy"),
        (
            "network",
            r"connectionerror|connection refused|connection reset|name.*resolution|timed? ?out|"
            r"network is unreachable|failed to establish a new connection",
        ),
        ("encoding", r"unicodeencodeerror|unicodedecodeerror|charmap.*codec"),
        (
            "semgrep_core",
            r"(?:find|locate|missing|not found).*semgrep-core|"
            r"semgrep-core.*(?:not found|missing)|pysemgrep.*not found",
        ),
        (
            "platform",
            r"unsupported platform|not supported on windows|exec format error|not a valid win32",
        ),
        ("arguments", r"unrecognized arguments|no such option|unknown option|unexpected argument"),
        (
            "rules",
            r"invalidrule|invalid rule|invalid yaml|invalid configuration|invalidconfig|"
            r"rule parse error",
        ),
        (
            "python",
            r"modulenotfounderror|no module named|fatal error in launcher|fatal python error|"
            r"failed to load python",
        ),
        ("permission", r"permission denied|access is denied|permissionerror"),
        (
            "git",
            r"git.*(?:not found|not installed|cannot find)|(?:cannot find|failed to find).*git",
        ),
    )
    return next((code for code, pattern in patterns if re.search(pattern, value)), None)


def scanner_failure(scanner, result):
    """Actionable, secret-free messages used by M9 and the existing SAST adapter."""
    label = {"pip-audit": "pip-audit", "npm-audit": "npm audit"}.get(scanner, scanner)
    setup = {
        "pip-audit": "Install pip-audit>=2.9,<3 in a separate Python environment; set "
        "SECURITY_PIP_AUDIT_EXECUTABLE (desktop: "
        "security_pip_audit_executable) to its absolute pip-audit.exe path "
        "and restart.",
        "semgrep": "Install a Semgrep build containing a native semgrep-core for this "
        "OS/architecture; set AGENT_SEMGREP_EXECUTABLE (desktop: "
        "semgrep_executable) to the absolute semgrep.exe path and restart. A "
        "WSL/Linux executable cannot run inside the native Windows app; run "
        "the full CLI audit inside WSL instead.",
        "bandit": "Source installs need Bandit in the backend environment. Packaged "
        "installs use the bundled worker; verify/rebuild the Windows package "
        "if it fails.",
        "npm-audit": "Install Node.js with npm, restart AppMonitor to refresh PATH, and "
        "verify node.exe and npm's JavaScript CLI are present.",
    }[scanner]
    error, kind = result.get("error"), result.get("diagnostic")
    code = result.get("returncode")
    prefix = f"{label}: " + (f"exit {code}. " if isinstance(code, int) else "")
    if error in {"scanner_timeout", "audit_timeout"}:
        return (
            prefix + "Time budget exhausted. Check scanner startup/network access or raise"
            " AGENT_TOOL_TIMEOUT_SECONDS (maximum 60) and AGENT_TIMEOUT_SECONDS "
            "(maximum 600); coverage remains incomplete."
        )
    if error == "scanner_output_limit":
        return (
            prefix + "Combined scanner output exceeded 2 MiB. Audit a smaller explicitly "
            "authorized production directory; coverage remains incomplete."
        )
    if kind == "tls":
        return (
            prefix + "TLS certificate verification failed. Configure the trusted corporate"
            " CA using REQUESTS_CA_BUNDLE/SSL_CERT_FILE (npm: "
            "NODE_EXTRA_CA_CERTS). Do not disable certificate verification."
        )
    if kind in {"network", "proxy"}:
        return (
            prefix + "Advisory service connection/proxy failed. Check internet access to "
            "pypi.org (pip-audit) or registry.npmjs.org (npm), HTTPS_PROXY and "
            "the trusted CA configuration."
        )
    if kind == "encoding":
        return (
            prefix + "The scanner could not encode/decode its output. UTF-8 is forced by "
            "AppMonitor; verify the tool in its own environment and use a "
            "supported UTF-8 inventory."
        )
    if kind == "arguments":
        return (
            prefix + "The installed CLI rejected required audit flags. Check the tool "
            "version with --version and upgrade the isolated scanner environment."
            " " + setup
        )
    if kind == "rules":
        return (
            prefix + "Semgrep rejected the bundled local rules. Verify "
            "backend/app/agents/semgrep_rules.yml with the documented clean "
            "fixture scan and --config; reinstall/rebuild if the bundled file is missing."
        )
    if kind == "git":
        return (
            prefix + "The scanner requires git but cannot find it. Install Git for "
            "Windows, restart AppMonitor, and verify git --version in the scanner"
            " environment."
        )
    if kind in {"semgrep_core", "platform", "python", "runtime"}:
        return (
            prefix + "Scanner runtime/native engine could not start. Verify the isolated "
            "CLI and its native dependencies outside AppMonitor. " + setup
        )
    if kind == "permission" or error == "scanner_permission_denied":
        return (
            prefix + "Execution or temporary-file access was denied. Check "
            "antivirus/quarantine and user permissions; use a trusted local "
            "installation. " + setup
        )
    if error in {"scanner_launch_not_found", "unavailable"} or str(error).endswith(
        "_not_installed"
    ):
        return (
            prefix + "No usable trusted executable was found. Configure the executable "
            "only (no arguments or shell scripts). " + setup
        )
    if error == "no_supported_source_files":
        return (
            prefix + "No supported source files could be copied; review the coverage "
            "exclusions and selected directory."
        )
    if error == "invalid_scanner_output":
        return (
            prefix + "No valid expected UTF-8 JSON report was returned. Check --version "
            "and run the documented standalone fixture command; console text is "
            "not accepted as a clean scan. " + setup
        )
    return (
        prefix + "Scanner did not complete a valid audit. Run the documented "
        "standalone fixture command to inspect the tool locally. Raw stderr "
        "is withheld to protect credentials and project text. " + setup
    )
