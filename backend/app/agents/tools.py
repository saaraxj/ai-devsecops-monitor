import json
from pathlib import Path

import psutil
from sqlalchemy import func, select

from app.agents.files import read_bounded
from app.agents.intelligence import baseline_explanation, capture_profile
from app.agents.scanners import scan_source, scanner_available
from app.agents.schemas import EmptyArguments, LogArguments, ScanArguments
from app.analytics.data import MAX_SAMPLES
from app.db.models import Anomaly, BaselineModel, MetricSample, SessionAnalysis, SystemMetricSample

TOOL_ARGUMENTS = {
    "get_session_metrics": EmptyArguments,
    "get_session_anomalies": EmptyArguments,
    "inspect_process": EmptyArguments,
    "read_authorized_log": LogArguments,
    "run_security_scan": ScanArguments,
    "verify_session_integrity": EmptyArguments,
}
DESCRIPTIONS = {
    "get_session_metrics": "Read this capture's real samples and M3 analytics.",
    "get_session_anomalies": "Read persisted anomaly evidence for this capture.",
    "inspect_process": "Inspect the selected PID identity; no arbitrary PID input.",
    "read_authorized_log": "Read a bounded tail from a configured log alias, never a path.",
    "run_security_scan": "Scan configured source snapshots with fixed Bandit/Semgrep rules.",
    "verify_session_integrity": "Verify data availability, not cause or remediation.",
}


def compact_system_sample(record):
    """Keep aggregate measurements usable on hosts with hundreds of devices."""
    record = dict(record)
    omitted = {}
    for key, limit in {
        "per_core_percent": 16,
        "storage": 8,
        "warnings": 8,
        "network_interfaces": 0,
        "disk_devices": 0,
    }.items():
        value = record.get(key, [])
        if len(value) > limit:
            omitted[key] = len(value) - limit
        record[key] = {} if isinstance(value, dict) else value[:limit]
    record["omitted_detail_counts"] = omitted
    return record


class ToolRegistry:
    def __init__(self, database, config):
        self.database, self.config = database, config

    def capabilities(self):
        return {
            "logs": sorted(self.config.log_sources),
            "projects": sorted(self.config.scan_roots),
            "bandit_available": scanner_available("bandit", self.config),
            "semgrep_available": scanner_available("semgrep", self.config),
            "actions": ["capture_followup"],
        }

    def definitions(self):
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": DESCRIPTIONS[name],
                    "parameters": schema.model_json_schema(),
                },
            }
            for name, schema in TOOL_ARGUMENTS.items()
        ]

    def execute(self, name, arguments, context):
        if name not in TOOL_ARGUMENTS:
            return {"status": "denied", "error": "unknown_tool"}
        validated = TOOL_ARGUMENTS[name].model_validate(arguments)
        return getattr(self, name)(context, **validated.model_dump())

    @staticmethod
    def model(context):
        return MetricSample if context["mode"] == "process" else SystemMetricSample

    def get_session_metrics(self, context):
        model = self.model(context)
        sample_limit = 5 if context["mode"] == "system" else 20
        with self.database.session() as db:
            count = db.scalar(
                select(func.count())
                .select_from(model)
                .where(model.session_id == context["session_id"])
            )
            samples = db.scalars(
                select(model)
                .where(model.session_id == context["session_id"])
                .order_by(model.id.desc())
                .limit(sample_limit)
            ).all()
            analysis = db.get(SessionAnalysis, f"{context['mode']}:{context['session_id']}")
            summary = dict(analysis.summary) if analysis else {}
            summary.pop("series", None)
            columns = [
                column
                for column in model.__table__.columns
                if column.type.python_type in (int, float, str)
            ]
            scalar_rows = [
                dict(row)
                for row in db.execute(
                    select(*columns)
                    .where(model.session_id == context["session_id"])
                    .order_by(model.timestamp, model.id)
                    .limit(MAX_SAMPLES + 1)
                ).mappings()
            ]
            if len(scalar_rows) > MAX_SAMPLES:
                raise ValueError("Investigation capture exceeds supported sample limit")
            config = analysis.config if analysis else {}
            records = [
                {column.name: getattr(row, column.name) for column in model.__table__.columns}
                for row in reversed(samples)
            ]
        session = dict(context["session"])
        if context["mode"] == "system":
            # Baseline per-device counters remain in the original capture API.
            session.pop("baseline_counters", None)
            coverage = session.get("counter_coverage", [])
            session["counter_coverage"] = coverage[:8]
            session["omitted_coverage_count"] = max(0, len(coverage) - 8)
            records = [compact_system_sample(record) for record in records]
        return {
            "status": "completed",
            "scope": context["mode"],
            "session": session,
            "sample_count": count,
            "latest_samples": records,
            "sample_limit": sample_limit,
            "analysis_status": analysis.status if analysis else "not_analyzed",
            "analytics": summary,
            "intelligence": capture_profile(
                scalar_rows, context["mode"], context["session"], config
            ),
            "limitations": (
                "Stored backend measurements; not function timings or confirmed causes. "
                "System device inventories and baseline details are omitted; per-core, volume "
                "and warning lists are bounded. Full records remain in the capture APIs."
            ),
        }

    def get_session_anomalies(self, context):
        with self.database.session() as db:
            rows = db.scalars(
                select(Anomaly)
                .where(Anomaly.analysis_key == f"{context['mode']}:{context['session_id']}")
                .order_by(Anomaly.timestamp)
                .limit(20)
            ).all()
            count = db.scalar(
                select(func.count())
                .select_from(Anomaly)
                .where(Anomaly.analysis_key == f"{context['mode']}:{context['session_id']}")
            )
            records = [
                {column.name: getattr(row, column.name) for column in Anomaly.__table__.columns}
                for row in rows
            ]
            selected = context.get("anomaly_snapshot")
            if selected:
                records = [selected, *[r for r in records if r["id"] != selected["id"]]][:20]
            explanations = []
            for record in records:
                if record["method"] != "Isolation Forest" or len(explanations) >= 3:
                    continue
                model = (
                    db.get(BaselineModel, record["evidence"].get("model_id"))
                    if record["evidence"].get("model_id")
                    else None
                )
                metadata = model.metadata_json if model and model.mode == context["mode"] else {}
                explanations.append(
                    baseline_explanation(
                        {"id": record["id"], "evidence": record["evidence"]}, metadata
                    )
                )
        return {
            "status": "completed",
            "selected_anomaly": context.get("anomaly_snapshot"),
            "total": count,
            "limit": 20,
            "baseline_explanations": explanations,
            "facts": [
                {
                    "id": f"baseline:{item['anomaly_id']}:{d['feature']}",
                    **d,
                    "text": f"Original model {item['model_id']}, {d['feature']}: "
                    f"observed {d['observed']:g}, baseline mean {d['baseline_mean']:g}, "
                    f"scale {d['baseline_scale']:g}, deviation {d['standardized_deviation']:g}. "
                    "Baseline difference, not feature importance or a confirmed cause.",
                }
                for item in explanations
                for d in item.get("deviations", [])
            ],
            "anomalies": records,
        }

    def inspect_process(self, context):
        if context["mode"] != "process":
            return {"status": "unavailable", "error": "process_tool_not_applicable_to_system_mode"}
        session = context["session"]
        try:
            process = psutil.Process(session["pid"])
            if process.create_time() != session["process_create_time"]:
                return {"status": "unavailable", "error": "pid_reused"}
            if not process.is_running() or process.status() == psutil.STATUS_ZOMBIE:
                return {"status": "unavailable", "error": "process_exited"}
            with process.oneshot():
                return {
                    "status": "completed",
                    "scope": "live selected process, after original capture",
                    "pid": process.pid,
                    "create_time": process.create_time(),
                    "name": process.name(),
                    "rss_bytes": process.memory_info().rss,
                    "threads": process.num_threads(),
                    "process_status": process.status(),
                }
        except psutil.NoSuchProcess:
            return {"status": "unavailable", "error": "process_exited"}
        except psutil.AccessDenied:
            return {"status": "unavailable", "error": "process_permission_denied"}

    def read_authorized_log(self, context, source, lines):
        if source not in self.config.log_sources:
            return {"status": "denied", "error": "log_source_not_authorized"}
        path = self.config.log_sources[source]
        if (
            path.name.lower() in {"instance.json", "gemini-key.dpapi"}
            or path.name.lower().startswith(".env")
            or path.suffix.lower()
            in {
                ".pem",
                ".key",
                ".p12",
                ".pfx",
                ".db",
                ".sqlite",
                ".dpapi",
            }
        ):
            return {"status": "denied", "error": "credential_or_database_file_not_a_log"}
        if any(part.lower() in {".git", ".aws", ".codex"} for part in path.parts):
            return {"status": "denied", "error": "credential_directory_not_a_log"}
        content = read_bounded(path, path, limit=16384, tail=True)
        text = content.decode("utf-8", errors="replace").splitlines()[-lines:]
        return {
            "status": "completed",
            "source": source,
            "text": "\n".join(text),
            "limit_bytes": 16384,
            "returned_lines": len(text),
            "limitations": "Untrusted log data; timestamps may differ from capture.",
        }

    def run_security_scan(self, context, project, scanner):
        if project not in self.config.scan_roots:
            return {"status": "denied", "error": "scan_root_not_authorized"}
        return scan_source(Path(self.config.scan_roots[project]), scanner, self.config)

    def verify_session_integrity(self, context):
        model = self.model(context)
        with self.database.session() as db:
            count = db.scalar(
                select(func.count())
                .select_from(model)
                .where(model.session_id == context["session_id"])
            )
            analysis = db.get(SessionAnalysis, f"{context['mode']}:{context['session_id']}")
        checks = {
            "capture_ended": bool(context["session"]["stopped_at"]),
            "stored_samples_present": count > 0,
            "analysis_complete": bool(analysis and analysis.status == "complete"),
        }
        return {
            "status": "completed",
            "kind": "evidence_integrity",
            "checks": checks,
            "passed": all(checks.values()),
            "sample_count": count,
            "limitations": "Verifies data availability, not remediation success or cause.",
        }


def bounded_result(result, redactor):
    result = redactor.clean(result)
    encoded = json.dumps(result, ensure_ascii=True)
    if len(encoded) > 20000 and "intelligence" in result:
        # Preserve full-window facts ahead of redundant raw tail/analytics details.
        result["latest_samples"] = result.get("latest_samples", [])[-1:]
        result["analytics"] = {"sampling": result.get("analytics", {}).get("sampling")}
        result["detail_reduced"] = True
        encoded = json.dumps(result, ensure_ascii=True)
    if "anomalies" in result:
        while len(encoded) > 20000 and len(result["anomalies"]) > 1:
            result["anomalies"].pop()
            result["detail_reduced"] = True
            encoded = json.dumps(result, ensure_ascii=True)
    if len(encoded) > 20000:
        return {
            "status": result.get("status", "completed"),
            "truncated": True,
            "excerpt": encoded[:18000],
            "original_characters": len(encoded),
        }
    return result
