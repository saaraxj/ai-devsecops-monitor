import csv
import io
import json

from sqlalchemy import func, select

from app.agents.service import fields
from app.analytics.data import load_session
from app.analytics.statistics import prepare, summarize
from app.db.models import Anomaly, SessionAnalysis, utc_now

MAX_ANOMALIES = 500
MAX_CSV_BYTES = 32 * 1024**2


def snapshot(database, mode, session_id, investigation, redactor):
    session, records = load_session(database, mode, session_id)
    with database.session() as db:
        analysis = db.get(SessionAnalysis, f"{mode}:{session_id}")
        analysis_data = (
            fields(analysis)
            if analysis
            else {
                "status": "not_analyzed",
                "error": None,
                "ml_status": {},
                "config": {},
            }
        )
        findings = db.scalars(
            select(Anomaly)
            .where(Anomaly.analysis_key == f"{mode}:{session_id}")
            .order_by(Anomaly.timestamp, Anomaly.id)
            .limit(MAX_ANOMALIES)
        ).all()
        total = db.scalar(
            select(func.count())
            .select_from(Anomaly)
            .where(Anomaly.analysis_key == f"{mode}:{session_id}")
        )
        anomalies = [fields(item) for item in findings]
    summary = analysis_data.pop("summary", {})
    limitations = [
        "Measurements describe the backend host and only the recorded capture interval.",
        "AI interpretations and hypotheses are not confirmed causes or proof of remediation.",
        "Live diagnostic/follow-up readings may be later than Stop; charts/statistics use only "
        "the original capture measurements.",
    ]
    if analysis_data["status"] != "complete" or not summary:
        summary = summarize(
            prepare(records, mode, session["sample_interval_seconds"] * 3), mode, session
        )
        limitations.append(
            "Analytics is incomplete/failed; report statistics were computed from stored samples. "
            "Existing findings, if present, may precede the latest analysis attempt."
        )
    limitations.extend(summary.get("caveats", []))
    if not records:
        limitations.append("No samples were collected; no measurements or graphs are fabricated.")
    if total > MAX_ANOMALIES:
        limitations.append(
            f"Showing {MAX_ANOMALIES} of {total} anomalies; use M3 pagination for all."
        )
    if summary.get("series_downsampled"):
        limitations.append(
            "Graphs use at most 1000 points; statistics and CSV use all stored samples."
        )
    if mode == "process":
        limitations.append(
            "Process CPU is percent of one logical CPU and can exceed 100%. "
            "No per-process network attribution or function-level timings are available."
        )
    else:
        limitations.append(
            "Network and disk counters are system aggregates; adapters/layered devices can "
            "double-count I/O. Counter totals cover known intervals and can be partial."
        )
    if investigation["status"] != "completed":
        limitations.append(
            investigation.get("reason")
            or f"AI investigation status at generation: {investigation['status']}."
        )
    session.pop("baseline_counters", None)
    latest = records[-1] if records else {}
    scalar_latest = {
        key: value
        for key, value in latest.items()
        if key not in {"id", "session_id"} and not isinstance(value, (dict, list))
    }
    storage = latest.get("storage", [])
    if len(storage) > 32:
        limitations.append(f"Storage table shows 32 of {len(storage)} last-observed volumes.")
    result = {
        "mode": mode,
        "generated_at": utc_now(),
        "session": session,
        "summary": summary,
        "analysis": analysis_data,
        "anomalies": {"items": anomalies, "total": total, "limit": MAX_ANOMALIES},
        "investigation": investigation,
        "latest_metrics": scalar_latest,
        "storage": storage[:32],
        "limitations": list(dict.fromkeys(limitations)),
    }
    return redactor.clean(result), redactor.clean(records)


def csv_bytes(records):
    if not records:
        return b"id,session_id,timestamp\r\n"
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    columns = list(records[0])
    writer.writerow(columns)
    size = 3  # Include UTF-8 BOM in the artifact size limit.
    chunks = []

    def flush():
        nonlocal size
        value = stream.getvalue().encode("utf-8")
        size += len(value)
        if size > MAX_CSV_BYTES:
            raise ValueError("CSV size limit exceeded")
        chunks.append(value)
        stream.seek(0)
        stream.truncate(0)

    for index, row in enumerate(records):
        cells = []
        for key in columns:
            value = row.get(key)
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            if isinstance(value, str) and value.lstrip().startswith(
                ("=", "+", "-", "@", "\t", "\r")
            ):
                value = "'" + value
            cells.append("" if value is None else value)
        writer.writerow(cells)
        if index % 100 == 0:
            flush()
    flush()
    return b"\xef\xbb\xbf" + b"".join(chunks)
