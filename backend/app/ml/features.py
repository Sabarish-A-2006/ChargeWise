from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES: List[str] = [
    "current_percentage",
    "target_battery_percentage",
    "percentage_gap",
    "charging_duration",
    "average_charging_rate",
    "recent_charging_rate",
    "rate_ratio",
    "naive_eta_minutes",
    "temperature",
    "temperature_missing",
    "time_of_day_sin",
    "time_of_day_cos",
    "day_of_week",
    "is_cv_taper_zone",
    "taper_percentage_gap",
]

CATEGORICAL_FEATURES: List[str] = ["device_type"]

ALL_ENGINEERED_FEATURES: List[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create leakage-free domain features from observation-time columns only."""
    data = df.copy()

    # Clamp & sanitize numeric inputs
    current_pct = pd.to_numeric(data["current_percentage"], errors="coerce").clip(0.0, 100.0)
    target_pct = pd.to_numeric(data["target_battery_percentage"], errors="coerce").clip(1.0, 100.0)
    gap = (target_pct - current_pct).clip(lower=0.0)

    duration = pd.to_numeric(data["charging_duration"], errors="coerce").clip(lower=0.0)
    avg_rate = pd.to_numeric(data["average_charging_rate"], errors="coerce").clip(lower=0.05, upper=10.0)
    recent_rate = pd.to_numeric(data["recent_charging_rate"], errors="coerce").clip(lower=0.05, upper=10.0)

    temp = pd.to_numeric(data["temperature"], errors="coerce")
    time_of_day = pd.to_numeric(data["time_of_day"], errors="coerce").fillna(12.0) % 24.0
    day_of_week = pd.to_numeric(data["day_of_week"], errors="coerce").fillna(0).clip(0, 6)

    blended_rate = (0.65 * recent_rate + 0.35 * avg_rate).clip(lower=0.08)
    taper_start = 78.0
    taper_gap = (target_pct - np.maximum(current_pct, taper_start)).clip(lower=0.0)

    out = pd.DataFrame(
        {
            "current_percentage": current_pct,
            "target_battery_percentage": target_pct,
            "percentage_gap": gap,
            "charging_duration": duration,
            "average_charging_rate": avg_rate,
            "recent_charging_rate": recent_rate,
            "rate_ratio": (recent_rate / avg_rate).clip(0.1, 5.0),
            "naive_eta_minutes": (gap / blended_rate).clip(0.0, 600.0),
            "temperature": temp,
            "temperature_missing": temp.isna().astype(float),
            "time_of_day_sin": np.sin(2.0 * np.pi * time_of_day / 24.0),
            "time_of_day_cos": np.cos(2.0 * np.pi * time_of_day / 24.0),
            "day_of_week": day_of_week,
            "is_cv_taper_zone": (current_pct >= taper_start).astype(float),
            "taper_percentage_gap": taper_gap,
            "device_type": data["device_type"].fillna("other").astype(str).str.lower(),
        }
    )
    return out[ALL_ENGINEERED_FEATURES]


def build_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    """Build preprocessing pipeline. Always fit on training split ONLY."""
    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))

    return ColumnTransformer(
        transformers=[
            ("num", Pipeline(steps=num_steps), NUMERIC_FEATURES),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="constant", fill_value="other")),
                        ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
    )
