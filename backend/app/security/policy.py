"""Deterministic gate shared by dashboard and CI; unknown never means safe."""

LEVELS = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
SCANNERS = ("pip-audit", "npm-audit", "bandit", "semgrep")


def security_gate(findings, scanners, threshold="high"):
    if threshold not in LEVELS:
        raise ValueError("Unsupported severity threshold")
    blocking = sum(LEVELS.get(f["severity"], -1) >= LEVELS[threshold] for f in findings)
    unknown = sum(f["severity"] not in LEVELS for f in findings)
    incomplete = [
        s["scanner"]
        for s in scanners
        if s["status"] not in {"completed", "not_applicable"} or s.get("errors")
    ]
    names = [s["scanner"] for s in scanners]
    incomplete.extend(s for s in SCANNERS if s not in names)
    if len(names) != len(set(names)) or set(names) - set(SCANNERS):
        incomplete.append("invalid scanner inventory")
    applicable = any(s["status"] != "not_applicable" for s in scanners)
    return {
        "status": "failed"
        if blocking
        else "incomplete"
        if incomplete or unknown or not applicable
        else "passed",
        "threshold": threshold,
        "blocking_count": blocking,
        "unknown_severity_count": unknown,
        "incomplete_scanners": incomplete,
        "reason": None if applicable else "No supported audit targets",
    }


def collect_findings(results, limit=500):
    """Bound combined storage/rendering and retain blocking findings first."""
    findings = list({f["id"]: f for result in results for f in result["findings"]}.values())
    findings.sort(key=lambda f: -LEVELS.get(f["severity"], 2.5))
    if len(findings) > limit:
        for result in results:
            if result["status"] == "completed":
                result["status"] = "incomplete"
                result["errors"].append("Combined finding limit reached; results are partial")
    return findings[:limit]
