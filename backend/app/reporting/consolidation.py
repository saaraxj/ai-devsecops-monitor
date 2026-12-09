"""Presentation-only groups over saved events; no detector or score changes."""

from collections import OrderedDict

from app.reporting.presentation import ANOMALIES, duration, elapsed, evidence_rows, label, timestamp

SEVERITY = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def event_groups(data):
    groups = OrderedDict()
    for index, finding in enumerate(data.get("anomalies", {}).get("items", []), 1):
        key = (
            finding.get("method", "Not recorded"),
            finding.get("severity", "Not recorded"),
            finding.get("kind", "unknown"),
            tuple(sorted(set(finding.get("metrics") or []))),
        )
        group = groups.setdefault(
            key,
            {
                "method": key[0],
                "severity": key[1],
                "kind": key[2],
                "metrics": key[3],
                "members": [],
                "refs": [],
            },
        )
        group["members"].append(finding)
        group["refs"].append(f"A{index}")
    result = sorted(groups.values(), key=lambda g: SEVERITY.get(g["severity"], 4))
    for index, group in enumerate(result, 1):
        group["ref"] = f"G{index}"
        group["label"] = ANOMALIES.get(group["kind"], label(group["kind"]))
    return result


def ref_list(refs):
    """Compress consecutive references without hiding group membership."""
    values = sorted({int(r[1:]) for r in refs if r.startswith("A") and r[1:].isdigit()})
    runs = []
    for value in values:
        if runs and value == runs[-1][-1] + 1:
            runs[-1].append(value)
        else:
            runs.append([value])
    return ", ".join(f"A{r[0]}–A{r[-1]}" if len(r) > 1 else f"A{r[0]}" for r in runs)


def group_rows(data):
    rows = []
    for group in event_groups(data):
        members = group["members"]
        starts = sorted(f["timestamp"] for f in members if f.get("timestamp"))
        durations = [elapsed(f.get("timestamp"), f.get("ended_at")) for f in members]
        longest = max((d for d in durations if d is not None), default=None)
        window = (
            (timestamp(starts[0]) + " → " + timestamp(starts[-1])) if starts else "Time unavailable"
        )
        example = members[0]
        observed = [row for row in evidence_rows(example) if row[0] != "Readings in this event"]
        deduped = {}
        for key, value in observed:
            pieces = value.split(" → ")
            deduped.setdefault(key, pieces[0] if len(set(pieces)) == 1 else value)
        detail = "; ".join(f"{key}: {value}" for key, value in list(deduped.items())[:3])
        rows.append(
            [
                group["ref"]
                + " · "
                + group["label"]
                + "\n"
                + group["method"]
                + ("\nExample " + group["refs"][0] + ": " + detail if detail else ""),
                group["severity"],
                str(len(members)),
                window + "\nLongest event: " + duration(longest),
                ref_list(group["refs"]),
            ]
        )
    return rows
