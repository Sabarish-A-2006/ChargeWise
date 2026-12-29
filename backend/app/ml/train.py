"""ChargeWise AI ML training pipeline (REAL recorded device sessions ONLY).

Random/synthetic dataset generation has been removed. This pipeline trains
exclusively on genuine completed charging sessions collected from connected
devices via the Python agent or built-in local host collector.
"""
from __future__ import annotations

import json
import logging
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupShuffleSplit, ShuffleSplit
from sklearn.pipeline import Pipeline
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.evaluate import (
    bootstrap_metric_cis,
    compute_regression_metrics,
    compute_residual_summary,
    compute_slice_metrics,
)
from app.ml.features import (
    ALL_ENGINEERED_FEATURES,
    build_preprocessor,
    engineer_features,
)
from app.models.battery_reading import BatteryReading
from app.models.charging_session import ChargingSession
from app.models.device import Device

logger = logging.getLogger(__name__)

MODEL_VERSION = "2.0.0"
MIN_REAL_SESSIONS = 5
MIN_REAL_ROWS = 20
DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_feature_importances(pipeline: Pipeline) -> Dict[str, float]:
    model = pipeline.named_steps["model"]
    preprocessor = pipeline.named_steps["preprocessor"]
    if not hasattr(preprocessor, "get_feature_names_out"):
        return {}
    names = [
        name.replace("num__", "").replace("cat__", "")
        for name in preprocessor.get_feature_names_out()
    ]
    if hasattr(model, "feature_importances_"):
        raw = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        raw = np.abs(np.asarray(model.coef_, dtype=float))
    else:
        return {}
    total = float(raw.sum())
    if total <= 0:
        return {}
    normalized = {name: round(float(val / total), 4) for name, val in zip(names, raw)}
    return dict(sorted(normalized.items(), key=lambda kv: kv[1], reverse=True)[:12])


def _model_size_kb(obj: Any) -> float:
    with tempfile.NamedTemporaryFile(suffix=".joblib") as tmp:
        joblib.dump(obj, tmp.name)
        return round(Path(tmp.name).stat().st_size / 1024.0, 2)


def build_real_dataset(db: Session) -> tuple[pd.DataFrame, int]:
    """Construct observation-time training rows strictly from real completed DB sessions."""
    sessions = list(
        db.scalars(
            select(ChargingSession)
            .where(
                ChargingSession.is_demo.is_(False),
                ChargingSession.status.in_(["completed", "unplugged"]),
                ChargingSession.duration_minutes.is_not(None),
                ChargingSession.duration_minutes >= 2.0,
            )
            .order_by(ChargingSession.started_at.asc())
        ).all()
    )
    if not sessions:
        return pd.DataFrame(), 0

    devices = {d.id: d for d in db.scalars(select(Device).where(Device.is_demo.is_(False))).all()}
    rows: List[Dict[str, object]] = []
    hist_rates_by_device: Dict[str, List[float]] = {}
    usable_sessions = 0

    for sess in sessions:
        dev = devices.get(sess.device_id)
        if not dev:
            continue
        readings = list(
            db.scalars(
                select(BatteryReading)
                .where(
                    BatteryReading.session_id == sess.id,
                    BatteryReading.data_source == "live",
                )
                .order_by(BatteryReading.recorded_at.asc())
            ).all()
        )
        if len(readings) < 3:
            continue

        target_pct = float(sess.end_percentage if sess.end_percentage is not None else sess.target_percentage)
        if target_pct <= sess.start_percentage + 1.0:
            continue

        end_time = _ensure_utc(sess.reached_target_at or sess.ended_at or readings[-1].recorded_at)
        start_time = _ensure_utc(sess.started_at)
        prev_rates = hist_rates_by_device.setdefault(sess.device_id, [])
        prior_hist_rate = float(np.mean(prev_rates)) if prev_rates else None
        usable_sessions += 1

        recent_window: List[float] = []
        for r in readings:
            ts = _ensure_utc(r.recorded_at)
            remaining_min = (end_time - ts).total_seconds() / 60.0
            if remaining_min <= 0.5 or r.battery_percentage >= target_pct:
                continue
            if r.charging_rate_pct_per_min and r.charging_rate_pct_per_min > 0.02:
                recent_window.append(float(r.charging_rate_pct_per_min))
            recent_rate = float(np.mean(recent_window[-5:])) if recent_window else (prior_hist_rate or np.nan)
            avg_rate = prior_hist_rate if prior_hist_rate else (recent_rate if not np.isnan(recent_rate) else np.nan)
            if np.isnan(avg_rate) or np.isnan(recent_rate):
                continue

            rows.append(
                {
                    "device_id": sess.device_id,
                    "session_id": sess.id,
                    "device_type": dev.device_type,
                    "initial_battery_percentage": float(sess.start_percentage),
                    "current_percentage": float(r.battery_percentage),
                    "target_battery_percentage": target_pct,
                    "charging_duration": max(0.0, (ts - start_time).total_seconds() / 60.0),
                    "average_charging_rate": avg_rate,
                    "recent_charging_rate": recent_rate,
                    "temperature": float(r.temperature_c) if r.temperature_c is not None else np.nan,
                    "time_of_day": ts.hour + ts.minute / 60.0,
                    "day_of_week": ts.weekday(),
                    "remaining_charging_time": round(remaining_min, 2),
                }
            )

        if sess.avg_charging_rate_pct_per_min and sess.avg_charging_rate_pct_per_min > 0.05:
            prev_rates.append(float(sess.avg_charging_rate_pct_per_min))

    return pd.DataFrame(rows), usable_sessions


def train_and_evaluate_real(
    db: Session,
    artifacts_dir: Optional[Path] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    out_dir = Path(artifacts_dir or DEFAULT_ARTIFACTS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_df, usable_sessions = build_real_dataset(db)
    if usable_sessions < MIN_REAL_SESSIONS or len(raw_df) < MIN_REAL_ROWS:
        raise ValueError(
            f"Insufficient real charging data to train ({usable_sessions}/{MIN_REAL_SESSIONS} completed sessions, "
            f"{len(raw_df)}/{MIN_REAL_ROWS} observation rows). Keep the connected device plugged in across several sessions."
        )

    X_raw = engineer_features(raw_df)
    y = raw_df["remaining_charging_time"].to_numpy(dtype=float)
    sessions_arr = raw_df["session_id"].astype(str).to_numpy()
    devices_arr = raw_df["device_id"].astype(str).to_numpy()

    # Split by device if >=2 real devices exist; otherwise by charging session to avoid leakage
    if len(set(devices_arr)) >= 2:
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
        train_idx, test_idx = next(splitter.split(X_raw, y, groups=devices_arr))
        split_strategy = "GroupShuffleSplit by device_id (real device telemetry)"
    elif len(set(sessions_arr)) >= 4:
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
        train_idx, test_idx = next(splitter.split(X_raw, y, groups=sessions_arr))
        split_strategy = "GroupShuffleSplit by session_id (single real device, zero session overlap)"
    else:
        splitter = ShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
        train_idx, test_idx = next(splitter.split(X_raw, y))
        split_strategy = "ShuffleSplit (real observations)"

    X_train, X_test = X_raw.iloc[train_idx], X_raw.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]
    raw_test_df = raw_df.iloc[test_idx].copy()

    candidates = [
        ("Baseline Mean", Pipeline([("preprocessor", build_preprocessor(scale_numeric=True)), ("model", DummyRegressor(strategy="mean"))])),
        ("Baseline Ridge Linear", Pipeline([("preprocessor", build_preprocessor(scale_numeric=True)), ("model", Ridge(alpha=2.0))])),
        (
            "Random Forest Regressor",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(scale_numeric=False)),
                    ("model", RandomForestRegressor(n_estimators=120, max_depth=12, min_samples_leaf=2, random_state=seed, n_jobs=-1)),
                ]
            ),
        ),
        (
            "Gradient Boosting Regressor",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(scale_numeric=False)),
                    ("model", GradientBoostingRegressor(n_estimators=140, learning_rate=0.05, max_depth=3, min_samples_leaf=3, random_state=seed)),
                ]
            ),
        ),
    ]

    comparisons: List[Dict[str, Any]] = []
    fitted_models: Dict[str, Pipeline] = {}
    predictions_map: Dict[str, np.ndarray] = {}

    for name, pipeline in candidates:
        t0 = time.perf_counter()
        pipeline.fit(X_train, y_train)
        train_sec = round(time.perf_counter() - t0, 3)

        t1 = time.perf_counter()
        preds = np.clip(pipeline.predict(X_test), 0.5, 600.0)
        inf_ms = round(((time.perf_counter() - t1) / max(1, len(X_test))) * 1000.0, 4)

        metrics = compute_regression_metrics(y_test, preds)
        cis = bootstrap_metric_cis(y_test, preds, n_bootstrap=180, seed=seed)
        comparisons.append(
            {
                "model_name": name,
                **metrics,
                **cis,
                "train_seconds": train_sec,
                "inference_ms_per_sample": inf_ms,
                "model_size_kb": _model_size_kb(pipeline),
            }
        )
        fitted_models[name] = pipeline
        predictions_map[name] = preds

    ml_comparisons = [c for c in comparisons if c["model_name"] != "Baseline Mean"]
    best_entry = min(ml_comparisons, key=lambda c: (c["rmse"], c["mae"], c["inference_ms_per_sample"]))
    best_name = best_entry["model_name"]
    best_pipeline = fitted_models[best_name]
    best_preds = predictions_map[best_name]

    joblib.dump(best_pipeline, out_dir / "model.joblib")

    metadata: Dict[str, Any] = {
        "trained": True,
        "selected_model": best_name,
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "is_synthetic_data": False,
        "data_disclaimer": "Trained exclusively on genuine recorded charging sessions from your connected devices.",
        "dataset_rows": int(len(raw_df)),
        "dataset_sessions": usable_sessions,
        "train_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "split_strategy": split_strategy,
        "features": ALL_ENGINEERED_FEATURES,
        "comparisons": comparisons,
        "feature_importances": _extract_feature_importances(best_pipeline),
        "slice_metrics": compute_slice_metrics(raw_test_df, y_test, best_preds),
        "residual_summary": compute_residual_summary(y_test, best_preds),
        "selected_metrics": best_entry,
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    from app.database.session import SessionLocal

    db = SessionLocal()
    try:
        report = train_and_evaluate_real(db)
        print(f"Saved real-data model: {report['selected_model']} (RMSE={report['selected_metrics']['rmse']} min)")
    finally:
        db.close()
