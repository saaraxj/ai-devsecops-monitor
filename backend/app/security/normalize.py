"""Preserve advisory values, including absent CVSS and absent patched versions."""

import hashlib
import math
import re
from urllib.parse import urlsplit

from app.security.policy import LEVELS


def text(value, limit=1500):
    return str(value or "")[:limit]


def severity(value, score=None):
    value = str(value or "").lower()
    value = {
        "moderate": "medium",
        "warning": "medium",
        "error": "high",
        "informational": "info",
    }.get(value, value)
    if value in LEVELS:
        return value
    if score is not None:
        return (
            "critical"
            if score >= 9
            else "high"
            if score >= 7
            else "medium"
            if score >= 4
            else "low"
            if score > 0
            else "info"
        )
    return "unknown"


def finding(scanner, identifier, description, **values):
    cvss = values.pop("cvss", None)
    cvss = cvss if isinstance(cvss, dict) else {}
    score = cvss.get("score", cvss.get("baseScore"))
    score = (
        float(score) if isinstance(score, (int, float)) and not isinstance(score, bool) else None
    )
    if score is not None and (not math.isfinite(score) or not 0 <= score <= 10):
        score = None
    url = text(values.pop("url", ""), 500)
    parsed = urlsplit(url)
    item = {
        "scanner": scanner,
        "vulnerability_id": text(identifier, 200),
        "description": text(description),
        "severity": severity(values.pop("severity", None), score),
        "cvss_score": score,
        "cvss_vector": text(cvss.get("vectorString", cvss.get("vector")), 200) or None,
        "cvss_source": "scanner advisory" if score is not None else None,
        "package": None,
        "installed_version": None,
        "patched_versions": [],
        "aliases": [],
        "file": None,
        "line": None,
        "url": url
        if parsed.scheme == "https" and parsed.hostname and not parsed.username
        else None,
        **values,
    }
    key = [scanner, item["vulnerability_id"], item["package"], item["file"]]
    # Conservative source comparison: moving the same rule to another line is not a fix.
    item["comparison_key"] = hashlib.sha256(repr(key).encode()).hexdigest()[:24]
    item["id"] = hashlib.sha256(repr([*key, item["line"]]).encode()).hexdigest()[:24]
    return item


def pip_findings(data, versions, manifest):
    if not isinstance(data, dict) or not isinstance(data.get("dependencies"), list):
        raise ValueError("Invalid pip-audit output")
    expected = {re.sub(r"[-_.]+", "-", name.lower()): version for name, version in versions.items()}
    findings, skipped, returned = [], [], set()
    for dependency in data["dependencies"]:
        name = text(dependency["name"], 200)
        normalized = re.sub(r"[-_.]+", "-", name.lower())
        if normalized not in expected or normalized in returned:
            raise ValueError("Unexpected or duplicate dependency in scanner output")
        returned.add(normalized)
        if dependency.get("skip_reason"):
            skipped.append(name)
        elif dependency.get("version") != expected[normalized]:
            raise ValueError("Scanner version does not match pinned inventory")
        for issue in dependency.get("vulns", []):
            if not issue.get("id"):
                raise ValueError("Missing advisory identifier")
            if any(not isinstance(issue.get(key, []), list) for key in ("fix_versions", "aliases")):
                raise ValueError("Invalid advisory version/alias metadata")
            findings.append(
                finding(
                    "pip-audit",
                    issue["id"],
                    issue.get("description", "Dependency advisory"),
                    package=name,
                    installed_version=text(dependency.get("version") or versions.get(name), 100),
                    patched_versions=[text(v, 100) for v in issue.get("fix_versions", [])[:20]],
                    aliases=[text(v, 200) for v in issue.get("aliases", [])[:20]],
                    severity=issue.get("severity"),
                    cvss=issue.get("cvss"),
                    file=manifest,
                )
            )
    if set(expected) != returned:
        raise ValueError("Incomplete dependency inventory in scanner output")
    return findings, skipped


def npm_findings(data, lock, manifest):
    if (
        not isinstance(data, dict)
        or data.get("auditReportVersion") != 2
        or not isinstance(data.get("vulnerabilities"), dict)
        or not isinstance(data.get("metadata"), dict)
        or data.get("error")
    ):
        raise ValueError("Invalid npm audit output")
    summary = data["metadata"].get("vulnerabilities")
    total = summary.get("total") if isinstance(summary, dict) else None
    if (
        not isinstance(total, int)
        or isinstance(total, bool)
        or total < 0
        or bool(total) != bool(data["vulnerabilities"])
    ):
        raise ValueError("Incomplete npm advisory summary")
    findings = []
    for name, record in data["vulnerabilities"].items():
        packages = lock.get("packages", {})
        versions = sorted(
            {
                str(packages.get(node, {}).get("version"))
                for node in record.get("nodes", [])
                if packages.get(node, {}).get("version")
            }
        )
        if not versions:
            raise ValueError("Advisory has no matching locked version")
        advisories = [v for v in record.get("via", []) if isinstance(v, dict)] or [
            {
                "source": "dependency-chain",
                "title": "Vulnerable dependency chain; inspect upstream advisory",
            }
        ]
        fix = record.get("fixAvailable")
        patched = (
            [text(fix["version"], 100)]
            if isinstance(fix, dict) and fix.get("name") == name and fix.get("version")
            else []
        )
        for issue in advisories:
            ids = re.findall(r"(?:GHSA-[\w-]+|CVE-\d{4}-\d+)", str(issue.get("url", "")))
            identifier = ids[0] if ids else f"npm:{name}:{issue.get('source', 'advisory')}"
            findings.append(
                finding(
                    "npm-audit",
                    identifier,
                    issue.get("title", "Dependency advisory"),
                    package=text(name, 200),
                    installed_version=", ".join(versions)[:300],
                    patched_versions=patched,
                    file=manifest,
                    severity=issue.get("severity", record.get("severity")),
                    cvss=issue.get("cvss"),
                    url=issue.get("url"),
                    affected_range=text(issue.get("range", record.get("range")), 300),
                )
            )
    return findings


def source_findings(scanner, records):
    return [
        finding(
            scanner,
            row["rule"].rsplit(".", 1)[-1] if scanner == "semgrep" else row["rule"],
            row["description"],
            severity=row["severity"],
            file=text(row["file"], 500),
            line=row["line"],
        )
        for row in records
    ]


def deterministic_advice(item):
    if item["package"]:
        versions = ", ".join(item["patched_versions"])
        return f"Review {item['package']} {item['installed_version']}. " + (
            f"Scanner-reported upgrade target(s): {versions}. "
            "Check compatibility, update manually and re-scan."
            if versions
            else (
                "No patched version was returned. Consult the advisory and "
                "dependency chain; do not assume latest is fixed."
            )
        )
    rule = item["vulnerability_id"].lower()
    if "eval" in rule or rule == "b307":
        return (
            "Replace untrusted eval with a constrained parser (for example "
            "json.loads), validate inputs and re-scan. Review behavior "
            "manually."
        )
    if "shell" in rule or rule in {"b602", "b605"}:
        return (
            "Use a fixed executable and argument array with shell=False; "
            "validate inputs instead of interpolating commands. Re-scan."
        )
    return (
        "Review the cited rule and source location, apply a minimal manual "
        "correction, add a regression test and re-scan."
    )
