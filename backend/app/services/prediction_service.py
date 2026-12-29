from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.predict import predictor
from app.models.battery_reading import BatteryReading
from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.models.prediction import Prediction


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_connection_status(device: Device, now: Optional[datetime] = None) -> str:
    if device.last_seen_at is None:
        return "never_seen"
    settings = get_settings()
    ref_now = now or datetime.now(timezone.utc)
    last_seen = ensure_utc(device.last_seen_at)
    age_seconds = (ref_now - last_seen).total_seconds() if last_seen else 1e9
    stale_threshold = max(settings.STALE_DEVICE_MINUTES * 60, device.polling_interval_seconds * 4)
    if age_seconds > stale_threshold:
        return "stale"
    return "live"


def get_historical_avg_rate(db: Session, device_id: str) -> Optional[float]:
    val = db.scalar(
        select(func.avg(ChargingSession.avg_charging_rate_pct_per_min)).where(
            ChargingSession.device_id == device_id,
            ChargingSession.status.in_(["completed", "unplugged", "reached_target"]),
            ChargingSession.avg_charging_rate_pct_per_min.is_not(None),
            ChargingSession.avg_charging_rate_pct_per_min > 0.05,
        )
    )
    return float(val) if val is not None else None


def get_recent_avg_rate(db: Session, device_id: str, session_id: Optional[str]) -> Optional[float]:
    stmt = (
        select(BatteryReading.charging_rate_pct_per_min)
        .where(
            BatteryReading.device_id == device_id,
            BatteryReading.charging_rate_pct_per_min.is_not(None),
            BatteryReading.charging_rate_pct_per_min > 0.02,
        )
        .order_by(BatteryReading.recorded_at.desc())
        .limit(6)
    )
    if session_id:
        stmt = stmt.where(BatteryReading.session_id == session_id)
    rates = [float(r) for r in db.scalars(stmt).all() if r is not None]
    if not rates:
        return None
    return sum(rates) / len(rates)


def generate_prediction_for_device(
    db: Session,
    device: Device,
    *,
    target_override: Optional[int] = None,
    active_session: Optional[ChargingSession] = None,
    observed_at: Optional[datetime] = None,
) -> Prediction:
    now = ensure_utc(observed_at) or datetime.now(timezone.utc)
    target_pct = target_override if target_override is not None else device.target_percentage

    if active_session is None:
        active_session = db.scalar(
            select(ChargingSession)
            .where(ChargingSession.device_id == device.id, ChargingSession.status == "active")
            .order_by(ChargingSession.started_at.desc())
            .limit(1)
        )

    conn_status = compute_connection_status(device, now=now)
    is_stale = conn_status in ("stale", "never_seen") and device.last_battery_percentage is None
    if conn_status == "stale":
        is_stale = True

    current_pct = device.last_battery_percentage if device.last_battery_percentage is not None else 0.0
    is_charging = bool(device.last_is_charging) if device.last_is_charging is not None else False
    power_plugged = bool(device.last_power_plugged) if device.last_power_plugged is not None else False

    duration_mins = 0.0
    if active_session is not None:
        started = ensure_utc(active_session.started_at)
        if started:
            duration_mins = max(0.0, (now - started).total_seconds() / 60.0)

    hist_rate = get_historical_avg_rate(db, device.id)
    rec_rate = get_recent_avg_rate(db, device.id, active_session.id if active_session else None) or device.last_charging_rate_pct_per_min

    result = predictor.predict(
        current_percentage=current_pct,
        target_percentage=target_pct,
        device_type=device.device_type,
        is_charging=is_charging,
        power_plugged=power_plugged,
        charging_duration_minutes=duration_mins,
        historical_charging_rate=hist_rate,
        recent_charging_rate=rec_rate,
        temperature_c=device.last_temperature_c,
        os_time_remaining_minutes=device.last_time_remaining_minutes,
        observed_at=now,
        is_stale=is_stale,
    )

    prediction = Prediction(
        device_id=device.id,
        session_id=active_session.id if active_session else None,
        current_percentage=result["current_percentage"],
        target_percentage=result["target_percentage"],
        estimated_remaining_minutes=result["estimated_remaining_minutes"],
        interval_low_minutes=result["interval_low_minutes"],
        interval_high_minutes=result["interval_high_minutes"],
        predicted_completion_at=result["predicted_completion_at"],
        confidence_score=result["confidence_score"],
        prediction_state=result["prediction_state"],
        model_name=result["model_name"],
        model_version=result["model_version"],
        is_synthetic_model=result["is_synthetic_model"],
        features_snapshot=result["features_snapshot"],
        explanation=result["explanation"],
        created_at=now,
    )
    db.add(prediction)
    db.flush()
    return prediction
