from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd

from app.ml.features import engineer_features

logger = logging.getLogger(__name__)

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


class ChargingPredictor:
    """Predicts charging completion time strictly from real trained models or live OS/measured telemetry.

    Zero synthetic/random bootstrap data or hardcoded device rates are used.
    """

    def __init__(self, artifacts_dir: Optional[Path] = None) -> None:
        self.artifacts_dir = Path(artifacts_dir or DEFAULT_ARTIFACTS_DIR)
        self._lock = threading.Lock()
        self._pipeline = None
        self._metadata: Optional[Dict[str, Any]] = None

    def _ensure_loaded(self) -> bool:
        if self._pipeline is not None and self._metadata is not None:
            return True
        with self._lock:
            if self._pipeline is not None and self._metadata is not None:
                return True
            model_path = self.artifacts_dir / "model.joblib"
            meta_path = self.artifacts_dir / "metadata.json"
            if not model_path.exists() or not meta_path.exists():
                return False
            self._pipeline = joblib.load(model_path)
            self._metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            logger.info("Loaded real-data ML model %s v%s", self._metadata.get("selected_model"), self._metadata.get("model_version"))
            return True

    def reload(self) -> bool:
        with self._lock:
            self._pipeline = None
            self._metadata = None
        return self._ensure_loaded()

    @property
    def is_loaded(self) -> bool:
        return self._ensure_loaded()

    @property
    def metadata(self) -> Optional[Dict[str, Any]]:
        self._ensure_loaded()
        return self._metadata

    def predict(
        self,
        *,
        current_percentage: float,
        target_percentage: int,
        device_type: str,
        is_charging: bool,
        power_plugged: bool,
        charging_duration_minutes: float = 0.0,
        historical_charging_rate: Optional[float] = None,
        recent_charging_rate: Optional[float] = None,
        temperature_c: Optional[float] = None,
        os_time_remaining_minutes: Optional[int] = None,
        observed_at: Optional[datetime] = None,
        is_stale: bool = False,
    ) -> Dict[str, Any]:
        now = observed_at or datetime.now(timezone.utc)
        loaded = self._ensure_loaded()
        meta = self._metadata or {}

        if is_stale:
            return self._status_result(
                state="stale",
                current_percentage=current_percentage,
                target_percentage=target_percentage,
                model_name="Awaiting Fresh Telemetry",
                model_version="live",
                explanation="Latest reading for this device is stale. Refresh or reconnect to get accurate status.",
            )

        if not power_plugged:
            if os_time_remaining_minutes and os_time_remaining_minutes > 0:
                hrs, mins = divmod(int(os_time_remaining_minutes), 60)
                rem_txt = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
                explanation = (
                    f"Device is running on battery power ({current_percentage:.0f}%). "
                    f"Operating system reports approximately {rem_txt} of battery runtime remaining. "
                    f"Plug in the charger to compute charging completion ETA."
                )
            else:
                explanation = (
                    f"Device is running on battery power ({current_percentage:.0f}%). "
                    "Plug in the charger to compute charging completion ETA."
                )
            return self._status_result(
                state="disconnected",
                current_percentage=current_percentage,
                target_percentage=target_percentage,
                model_name="OS Battery Telemetry",
                model_version="live",
                explanation=explanation,
                extra_snapshot={"os_time_remaining_minutes": os_time_remaining_minutes},
            )

        if current_percentage >= target_percentage:
            return self._status_result(
                state="reached_target",
                current_percentage=current_percentage,
                target_percentage=target_percentage,
                model_name="OS Battery Telemetry",
                model_version="live",
                explanation=f"Battery is at {current_percentage:.0f}%, meeting or exceeding your {target_percentage}% target.",
                completed_at=now,
            )

        if not is_charging:
            return self._status_result(
                state="paused",
                current_percentage=current_percentage,
                target_percentage=target_percentage,
                model_name="OS Battery Telemetry",
                model_version="live",
                explanation="AC power is connected, but charging is paused or held by macOS/OS battery management.",
            )

        gap = max(0.5, float(target_percentage - current_percentage))
        dev_key = (device_type or "other").lower()

        # 1. If a real-data ML model has been trained AND we have a genuine rate, use it
        if loaded and self._pipeline is not None and (historical_charging_rate or recent_charging_rate):
            hist_rate = historical_charging_rate or recent_charging_rate
            rec_rate = recent_charging_rate or historical_charging_rate
            assert hist_rate is not None and rec_rate is not None

            row = pd.DataFrame(
                [
                    {
                        "device_type": dev_key,
                        "current_percentage": float(current_percentage),
                        "target_battery_percentage": float(target_percentage),
                        "charging_duration": max(0.0, float(charging_duration_minutes)),
                        "average_charging_rate": float(hist_rate),
                        "recent_charging_rate": float(rec_rate),
                        "temperature": float(temperature_c) if temperature_c is not None else np.nan,
                        "time_of_day": now.hour + now.minute / 60.0,
                        "day_of_week": now.weekday(),
                    }
                ]
            )
            features_df = engineer_features(row)
            eta = float(np.clip(float(self._pipeline.predict(features_df)[0]), 1.0, 600.0))
            residuals = meta.get("residual_summary", {})
            spread = max(1.5, min(eta * 0.45, float(residuals.get("p90_abs_error", eta * 0.15))))
            low_eta = max(0.5, eta - spread)
            high_eta = min(600.0, eta + spread)
            rel_width = (high_eta - low_eta) / max(10.0, eta)
            confidence = float(np.clip(0.95 - 0.30 * rel_width, 0.35, 0.95))

            return {
                "current_percentage": round(current_percentage, 2),
                "target_percentage": target_percentage,
                "estimated_remaining_minutes": round(eta, 2),
                "interval_low_minutes": round(low_eta, 2),
                "interval_high_minutes": round(high_eta, 2),
                "predicted_completion_at": now + timedelta(minutes=eta),
                "confidence_score": round(confidence, 3),
                "prediction_state": "charging",
                "model_name": str(meta.get("selected_model", "Trained ML Model")),
                "model_version": str(meta.get("model_version", "2.0.0")),
                "is_synthetic_model": False,
                "features_snapshot": {
                    "source": "real_ml_model",
                    "current_percentage": round(current_percentage, 2),
                    "target_percentage": target_percentage,
                    "historical_charging_rate": round(hist_rate, 3),
                    "recent_charging_rate": round(rec_rate, 3),
                    "temperature_c": round(temperature_c, 2) if temperature_c is not None else None,
                    "os_time_remaining_minutes": os_time_remaining_minutes,
                },
                "explanation": (
                    f"Estimated {eta:.0f} min to reach {target_percentage}% ({low_eta:.0f}–{high_eta:.0f} min window) "
                    f"using your device's trained {meta.get('selected_model')} model."
                ),
            }

        # 2. Prefer genuine OS-reported time-to-full scaled accurately to target when full == 100%
        if os_time_remaining_minutes and os_time_remaining_minutes > 0:
            full_gap = max(1.0, 100.0 - current_percentage)
            ratio = min(1.0, gap / full_gap)
            eta = max(1.0, float(os_time_remaining_minutes) * ratio)
            spread = max(2.0, eta * 0.12)
            return {
                "current_percentage": round(current_percentage, 2),
                "target_percentage": target_percentage,
                "estimated_remaining_minutes": round(eta, 2),
                "interval_low_minutes": round(max(0.5, eta - spread), 2),
                "interval_high_minutes": round(eta + spread, 2),
                "predicted_completion_at": now + timedelta(minutes=eta),
                "confidence_score": 0.78,
                "prediction_state": "charging",
                "model_name": "OS Time-to-Full Telemetry",
                "model_version": "live",
                "is_synthetic_model": False,
                "features_snapshot": {
                    "source": "os_telemetry",
                    "os_time_to_full_minutes": os_time_remaining_minutes,
                    "current_percentage": round(current_percentage, 2),
                    "target_percentage": target_percentage,
                },
                "explanation": (
                    f"Directly scaled from your OS battery controller's live estimate "
                    f"({os_time_remaining_minutes} min to 100% → ~{eta:.0f} min to {target_percentage}%)."
                ),
            }

        # 3. Use real measured charging rate from current session readings
        measured_rate = recent_charging_rate or historical_charging_rate
        if measured_rate and measured_rate > 0.05:
            eta = float(np.clip(gap / measured_rate, 1.0, 600.0))
            spread = max(2.0, eta * 0.18)
            return {
                "current_percentage": round(current_percentage, 2),
                "target_percentage": target_percentage,
                "estimated_remaining_minutes": round(eta, 2),
                "interval_low_minutes": round(max(0.5, eta - spread), 2),
                "interval_high_minutes": round(eta + spread, 2),
                "predicted_completion_at": now + timedelta(minutes=eta),
                "confidence_score": 0.68,
                "prediction_state": "charging",
                "model_name": "Live Measured Rate",
                "model_version": "live",
                "is_synthetic_model": False,
                "features_snapshot": {
                    "source": "measured_rate",
                    "measured_rate_pct_per_min": round(measured_rate, 3),
                    "current_percentage": round(current_percentage, 2),
                    "target_percentage": target_percentage,
                },
                "explanation": (
                    f"Calculated from your device's real measured charging rate ({measured_rate:.2f}%/min). "
                    "Complete 5 charging sessions to train the personalized ML ensemble model."
                ),
            }

        # 4. Honest state when charging just started and OS hasn't published ETA yet
        return self._status_result(
            state="paused",
            current_percentage=current_percentage,
            target_percentage=target_percentage,
            model_name="Measuring Real Charge Rate",
            model_version="live",
            explanation="Device is charging; collecting consecutive readings to measure your charger's actual speed before showing an ETA.",
        )

    def _status_result(
        self,
        *,
        state: str,
        current_percentage: float,
        target_percentage: int,
        model_name: str,
        model_version: str,
        explanation: str,
        completed_at: Optional[datetime] = None,
        extra_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        snap: Dict[str, Any] = {
            "current_percentage": round(current_percentage, 2),
            "target_percentage": target_percentage,
            "state": state,
        }
        if extra_snapshot:
            snap.update(extra_snapshot)
        return {
            "current_percentage": round(current_percentage, 2),
            "target_percentage": target_percentage,
            "estimated_remaining_minutes": 0.0,
            "interval_low_minutes": 0.0,
            "interval_high_minutes": 0.0,
            "predicted_completion_at": completed_at,
            "confidence_score": 1.0 if state == "reached_target" else 0.0,
            "prediction_state": state,
            "model_name": model_name,
            "model_version": model_version,
            "is_synthetic_model": False,
            "features_snapshot": snap,
            "explanation": explanation,
        }


predictor = ChargingPredictor()
