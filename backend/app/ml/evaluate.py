from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 else 0.0
    return {"mae": round(mae, 4), "rmse": round(rmse, 4), "r2": round(r2, 4)}


def bootstrap_metric_cis(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_bootstrap: int = 200,
    seed: int = 42,
) -> Dict[str, float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    if n < 10:
        base = compute_regression_metrics(y_true, y_pred)
        return {
            "mae_ci_low": base["mae"],
            "mae_ci_high": base["mae"],
            "r2_ci_low": base["r2"],
            "r2_ci_high": base["r2"],
        }

    maes: List[float] = []
    r2s: List[float] = []
    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = y_pred[idx]
        maes.append(float(mean_absolute_error(yt, yp)))
        r2s.append(float(r2_score(yt, yp)))

    return {
        "mae_ci_low": round(float(np.percentile(maes, 2.5)), 4),
        "mae_ci_high": round(float(np.percentile(maes, 97.5)), 4),
        "r2_ci_low": round(float(np.percentile(r2s, 2.5)), 4),
        "r2_ci_high": round(float(np.percentile(r2s, 97.5)), 4),
    }


def compute_slice_metrics(
    raw_test_df: pd.DataFrame,
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> List[Dict[str, Any]]:
    slices: List[Dict[str, Any]] = []
    frame = raw_test_df.copy().reset_index(drop=True)
    frame["y_true"] = y_true
    frame["y_pred"] = y_pred

    # By device type
    for dev_type, grp in frame.groupby("device_type"):
        if len(grp) < 5:
            continue
        m = compute_regression_metrics(grp["y_true"].to_numpy(), grp["y_pred"].to_numpy())
        slices.append(
            {
                "slice_name": "device_type",
                "slice_value": str(dev_type),
                "count": int(len(grp)),
                "mae": m["mae"],
                "rmse": m["rmse"],
            }
        )

    # By state-of-charge band
    soc = frame["current_percentage"]
    frame["soc_band"] = np.where(soc < 40, "<40%", np.where(soc < 80, "40-79%", ">=80%"))
    for band in ["<40%", "40-79%", ">=80%"]:
        grp = frame[frame["soc_band"] == band]
        if len(grp) < 5:
            continue
        m = compute_regression_metrics(grp["y_true"].to_numpy(), grp["y_pred"].to_numpy())
        slices.append(
            {
                "slice_name": "soc_band",
                "slice_value": band,
                "count": int(len(grp)),
                "mae": m["mae"],
                "rmse": m["rmse"],
            }
        )

    return slices


def compute_residual_summary(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    residuals = y_true - y_pred
    abs_err = np.abs(residuals)
    return {
        "mean_error": round(float(np.mean(residuals)), 4),
        "std_error": round(float(np.std(residuals)), 4),
        "p10_error": round(float(np.percentile(residuals, 10)), 4),
        "p50_error": round(float(np.percentile(residuals, 50)), 4),
        "p90_error": round(float(np.percentile(residuals, 90)), 4),
        "median_abs_error": round(float(np.median(abs_err)), 4),
        "p90_abs_error": round(float(np.percentile(abs_err, 90)), 4),
    }
