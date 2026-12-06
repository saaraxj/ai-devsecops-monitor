import hashlib
from uuid import uuid4

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from skops import io as safe_model_io
from sqlalchemy import select

from app.analytics.data import load_session
from app.analytics.rules import RuleConfig, detect, episodes, event
from app.analytics.statistics import number, prepare, seconds
from app.db.models import BaselineModel, utc_now

FEATURES = {
    "process": ["cpu_percent", "rss_bytes", "threads"],
    "system": [
        "cpu_percent",
        "ram_percent",
        "upload_bytes_per_second",
        "download_bytes_per_second",
        "disk_read_bytes_per_second",
        "disk_write_bytes_per_second",
    ],
}
PIPELINE_VERSION = 1
# Only backend-trained artifacts are accepted. These two explicit skops types
# are required by the sklearn forest; never trust a model supplied by a client.
TRUSTED_MODEL_TYPES = ["numpy.dtype", "sklearn.tree._tree.Tree"]


class BaselineValidationError(ValueError):
    """Safe, backend-authored baseline guidance for API consumers."""


class ModelManager:
    def __init__(self, database):
        self.database = database
        self.cache = {}

    def latest(self, mode):
        with self.database.session() as db:
            return db.scalar(
                select(BaselineModel)
                .where(BaselineModel.mode == mode)
                .order_by(BaselineModel.created_at.desc(), BaselineModel.id.desc())
                .limit(1)
            )

    def status(self, mode):
        model = self.latest(mode)
        compatible = bool(
            model
            and model.metadata_json.get("pipeline_version") == PIPELINE_VERSION
            and model.metadata_json.get("sklearn_version") == sklearn.__version__
            and model.metadata_json.get("payload_sha256")
            == hashlib.sha256(model.payload).hexdigest()
        )
        return {
            "mode": mode,
            "ready": compatible,
            "model_id": model.id if model else None,
            "metadata": model.metadata_json if model else None,
            "reason": None
            if compatible
            else "No compatible baseline model; rule-based detection remains available.",
        }

    def train(self, mode, session_ids, contamination=0.05, seed=42):
        records, sources = [], []
        for session_id in session_ids:
            session, rows = load_session(self.database, mode, session_id)
            if session["state"] != "stopped":
                raise BaselineValidationError(
                    "Choose successfully stopped, predominantly normal baseline sessions"
                )
            rows = prepare(rows, mode, session["sample_interval_seconds"] * 3)
            if any(
                anomaly["severity"] in ("High", "Critical")
                for anomaly in detect(rows, mode, session["sample_interval_seconds"], RuleConfig())
            ):
                raise BaselineValidationError(
                    "Baseline contains high-severity rule events; select normal historical runs"
                )
            if len(records) + len(rows) > MAX_TRAINING_ROWS:
                raise BaselineValidationError(f"Training is limited to {MAX_TRAINING_ROWS} rows")
            records.extend(rows)
            sources.append(
                {
                    "id": session_id,
                    "started_at": session["started_at"],
                    "stopped_at": session["stopped_at"],
                }
            )
        if len(records) > MAX_TRAINING_ROWS:
            raise BaselineValidationError(
                f"Training is limited to {MAX_TRAINING_ROWS} rows; select fewer baselines"
            )
        frame = pd.DataFrame(
            [{field: number(row.get(field)) for field in FEATURES[mode]} for row in records],
            columns=FEATURES[mode],
            dtype=float,
        )
        features = [field for field in FEATURES[mode] if frame[field].notna().mean() >= 0.5]
        if not features:
            raise BaselineValidationError("No sufficiently available baseline features")
        frame = frame[features]
        frame = frame.loc[frame.notna().sum(axis=1) >= max(1, (len(features) + 1) // 2)]
        if len(frame) < 50 or not (frame.nunique() > 1).any():
            raise BaselineValidationError(
                "Need at least 50 usable, varying baseline samples (not evaluation anomalies)"
            )
        pipeline = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "forest",
                    IsolationForest(
                        n_estimators=100, contamination=contamination, random_state=seed, n_jobs=1
                    ),
                ),
            ]
        )
        pipeline.fit(frame.to_numpy())
        payload = safe_model_io.dumps(pipeline)
        # No arbitrary pickle/model-file imports; only supported safe sklearn types.
        safe_model_io.loads(payload, trusted=TRUSTED_MODEL_TYPES)
        metadata = {
            "payload_sha256": hashlib.sha256(payload).hexdigest(),
            "pipeline_version": PIPELINE_VERSION,
            "sklearn_version": sklearn.__version__,
            "features": features,
            "feature_space": FEATURES[mode],
            "baseline_sessions": sources,
            "training_rows": len(frame),
            "contamination": contamination,
            "seed": seed,
            "n_estimators": 100,
            "preprocessing": "median imputation, StandardScaler",
            "medians": pipeline.named_steps["imputer"].statistics_.tolist(),
            "scaler_mean": pipeline.named_steps["scaler"].mean_.tolist(),
            "scaler_scale": pipeline.named_steps["scaler"].scale_.tolist(),
            "normal_baseline_confirmed": True,
        }
        model_id = str(uuid4())
        with self.database.session.begin() as db:
            db.add(
                BaselineModel(
                    id=model_id,
                    mode=mode,
                    created_at=utc_now(),
                    metadata_json=metadata,
                    payload=payload,
                )
            )
        self.cache = {model_id: pipeline}  # Bounded cache; older artifacts remain in SQLite.
        return model_id

    def infer(self, mode, session, rows):
        status = self.status(mode)
        if not status["ready"]:
            return [], status
        metadata = status["metadata"]
        for baseline in metadata["baseline_sessions"]:
            if baseline["id"] == session["id"] or (
                seconds(session["started_at"]) < seconds(baseline["stopped_at"])
                and seconds(session["stopped_at"]) > seconds(baseline["started_at"])
            ):
                return [], {
                    **status,
                    "inference": "excluded_baseline_overlap",
                    "reason": "Evaluation session is a training source or overlaps its window.",
                }
        model_id = status["model_id"]
        try:
            pipeline = self.cache.get(model_id)
            if pipeline is None:
                with self.database.session() as db:
                    artifact = db.get(BaselineModel, model_id).payload
                pipeline = safe_model_io.loads(artifact, trusted=TRUSTED_MODEL_TYPES)
                self.cache = {model_id: pipeline}
            features = metadata["features"]
            usable, values = [], []
            for index, row in enumerate(rows):
                observed = [number(row.get(field)) for field in features]
                if sum(value is not None for value in observed) >= max(1, (len(features) + 1) // 2):
                    usable.append(index)
                    values.append([value if value is not None else np.nan for value in observed])
            if not usable:
                return [], {
                    **status,
                    "inference": "insufficient_features",
                    "reason": "No sufficiently observed inference rows",
                }
            scores = pipeline.decision_function(np.array(values))
        except Exception:
            return [], {
                **status,
                "ready": False,
                "reason": "Stored model unavailable or incompatible; rules still ran.",
            }
        by_index = dict(zip(usable, map(float, scores), strict=True))
        flags = [by_index.get(index, 0) < 0 for index in range(len(rows))]
        findings = []
        for start, end in episodes(rows, flags, session["sample_interval_seconds"] * 3):
            worst = min(range(start, end + 1), key=by_index.__getitem__)
            findings.append(
                event(
                    rows,
                    start,
                    end,
                    "multivariate_outlier",
                    features,
                    "Medium",
                    {
                        "model_id": model_id,
                        "score_threshold": 0,
                        "minimum_score_at": rows[worst]["timestamp"],
                        "feature_values_at_minimum_score": {
                            field: number(rows[worst].get(field)) for field in features
                        },
                        "imputed_features": sorted(
                            {
                                field
                                for row in rows[start : end + 1]
                                for field in features
                                if number(row.get(field)) is None
                            }
                        ),
                    },
                    "Isolation Forest identified a statistical outlier, not a confirmed cause.",
                    "Isolation Forest",
                    min(by_index[index] for index in range(start, end + 1)),
                )
            )
        return findings, {
            **status,
            "inference": "complete",
            "scored_rows": len(usable),
            "skipped_rows": len(rows) - len(usable),
        }


MAX_TRAINING_ROWS = 100000
