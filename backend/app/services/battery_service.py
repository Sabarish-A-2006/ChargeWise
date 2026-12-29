from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.battery_reading import BatteryReading
from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.models.notification import ScheduledReminder
from app.schemas.battery import BatteryReadingIn
from app.services.notification_service import create_notification, get_or_create_preferences
from app.services.prediction_service import (
    compute_connection_status,
    ensure_utc,
    generate_prediction_for_device,
    get_historical_avg_rate,
)
from app.websocket.manager import ws_manager


def _is_overnight_window(dt: datetime) -> bool:
    return dt.hour >= 22 or dt.hour < 6


def ingest_battery_reading(
    db: Session,
    device: Device,
    payload: BatteryReadingIn,
    *,
    data_source: str = "live",
    trigger_notifications: bool = True,
) -> tuple[BatteryReading, Optional[ChargingSession], Optional[object]]:
    """Persist reading, manage charging session lifecycle, detect anomalies, update ML prediction, and broadcast via WS."""
    now = ensure_utc(payload.recorded_at) or datetime.now(timezone.utc)
    prefs = get_or_create_preferences(db, device.user_id)

    prev_reading = db.scalar(
        select(BatteryReading)
        .where(BatteryReading.device_id == device.id)
        .order_by(BatteryReading.recorded_at.desc())
        .limit(1)
    )

    prev_plugged = device.last_power_plugged
    prev_charging = device.last_is_charging

    # Honor device-level privacy permission toggles
    temp_c = payload.temperature_c if device.allow_temperature else None
    health_pct = payload.battery_health_pct if device.allow_health_metrics else None
    cycle_count = payload.cycle_count if device.allow_health_metrics else None

    # Compute instantaneous charging rate (% / min) from previous reading
    charging_rate: Optional[float] = None
    if prev_reading is not None and payload.is_charging:
        prev_time = ensure_utc(prev_reading.recorded_at)
        if prev_time:
            dt_minutes = (now - prev_time).total_seconds() / 60.0
            if 0.2 <= dt_minutes <= 60.0:
                delta_pct = payload.battery_percentage - prev_reading.battery_percentage
                if delta_pct > 0.0:
                    charging_rate = round(min(10.0, delta_pct / dt_minutes), 4)
                elif delta_pct == 0.0 and prev_reading.charging_rate_pct_per_min:
                    # Keep slight smoothing during integer percentage quantization
                    charging_rate = round(prev_reading.charging_rate_pct_per_min * 0.9, 4)

    # Locate active session for this device
    active_session = db.scalar(
        select(ChargingSession)
        .where(ChargingSession.device_id == device.id, ChargingSession.status == "active")
        .order_by(ChargingSession.started_at.desc())
        .limit(1)
    )

    # Transition: started charging / plugged in below target
    if payload.power_plugged and (payload.is_charging or active_session is not None):
        if active_session is None:
            active_session = ChargingSession(
                device_id=device.id,
                started_at=now,
                start_percentage=payload.battery_percentage,
                end_percentage=payload.battery_percentage,
                target_percentage=device.target_percentage,
                duration_minutes=0.0,
                plugged_after_target_minutes=0.0,
                peak_temperature_c=temp_c,
                is_overnight=_is_overnight_window(now),
                is_demo=(data_source == "simulated"),
                status="active",
                readings_count=1,
            )
            db.add(active_session)
            db.flush()
        else:
            started = ensure_utc(active_session.started_at) or now
            active_session.readings_count += 1
            active_session.target_percentage = device.target_percentage
            active_session.end_percentage = payload.battery_percentage
            active_session.duration_minutes = round(max(0.0, (now - started).total_seconds() / 60.0), 2)
            if _is_overnight_window(now):
                active_session.is_overnight = True
            if temp_c is not None:
                active_session.peak_temperature_c = (
                    max(active_session.peak_temperature_c, temp_c)
                    if active_session.peak_temperature_c is not None
                    else temp_c
                )
            if active_session.duration_minutes > 0.5 and payload.battery_percentage > active_session.start_percentage:
                gained = payload.battery_percentage - active_session.start_percentage
                active_session.avg_charging_rate_pct_per_min = round(
                    gained / active_session.duration_minutes, 4
                )

            # Track time spent plugged in after hitting target percentage
            if payload.battery_percentage >= active_session.target_percentage:
                if active_session.reached_target_at is None:
                    active_session.reached_target_at = now
                else:
                    reached = ensure_utc(active_session.reached_target_at)
                    if reached:
                        active_session.plugged_after_target_minutes = round(
                            max(0.0, (now - reached).total_seconds() / 60.0), 2
                        )

    # Transition: unplugged while session active -> close session
    elif not payload.power_plugged and active_session is not None:
        started = ensure_utc(active_session.started_at) or now
        active_session.ended_at = now
        active_session.end_percentage = payload.battery_percentage
        active_session.duration_minutes = round(max(0.0, (now - started).total_seconds() / 60.0), 2)
        if active_session.reached_target_at is not None:
            reached = ensure_utc(active_session.reached_target_at)
            if reached:
                active_session.plugged_after_target_minutes = round(
                    max(0.0, (now - reached).total_seconds() / 60.0), 2
                )
            active_session.status = "completed"
        elif payload.battery_percentage >= active_session.target_percentage:
            active_session.reached_target_at = now
            active_session.status = "completed"
        else:
            active_session.status = "unplugged"
        if active_session.duration_minutes > 0.5 and payload.battery_percentage > active_session.start_percentage:
            active_session.avg_charging_rate_pct_per_min = round(
                (payload.battery_percentage - active_session.start_percentage) / active_session.duration_minutes, 4
            )
        closed_session = active_session
        active_session = None

        if trigger_notifications and prev_plugged is True:
            create_notification(
                db,
                user_id=device.user_id,
                device_id=device.id,
                session_id=closed_session.id,
                notification_type="battery_disconnected",
                severity="info",
                title=f"Charger disconnected: {device.name}",
                message=f"{device.name} was unplugged at {payload.battery_percentage:.0f}% after {closed_session.duration_minutes:.0f} min.",
                is_alarm=False,
                is_demo=(data_source == "simulated"),
            )

    # Persist reading
    reading = BatteryReading(
        device_id=device.id,
        session_id=active_session.id if active_session else None,
        battery_percentage=round(payload.battery_percentage, 2),
        is_charging=payload.is_charging,
        power_plugged=payload.power_plugged,
        temperature_c=round(temp_c, 2) if temp_c is not None else None,
        battery_health_pct=round(health_pct, 2) if health_pct is not None else None,
        cycle_count=cycle_count,
        charging_rate_pct_per_min=charging_rate,
        voltage_mv=payload.voltage_mv,
        amperage_ma=payload.amperage_ma,
        power_watts=payload.power_watts,
        time_remaining_minutes=payload.time_remaining_minutes,
        data_source="live",
        recorded_at=now,
    )
    db.add(reading)

    # Update device snapshot
    device.last_battery_percentage = reading.battery_percentage
    device.last_is_charging = reading.is_charging
    device.last_power_plugged = reading.power_plugged
    if payload.fully_charged is not None:
        device.last_fully_charged = payload.fully_charged
    device.last_temperature_c = reading.temperature_c
    if reading.battery_health_pct is not None:
        device.last_battery_health_pct = reading.battery_health_pct
    if reading.cycle_count is not None:
        device.last_cycle_count = reading.cycle_count
    if payload.battery_chip:
        device.battery_chip = payload.battery_chip
    if payload.battery_condition:
        device.battery_condition = payload.battery_condition
    if payload.design_capacity_mah is not None:
        device.design_capacity_mah = payload.design_capacity_mah
    if payload.full_charge_capacity_mah is not None:
        device.full_charge_capacity_mah = payload.full_charge_capacity_mah
    if payload.nominal_charge_capacity_mah is not None:
        device.nominal_charge_capacity_mah = payload.nominal_charge_capacity_mah
    if payload.current_capacity_mah is not None:
        device.current_capacity_mah = payload.current_capacity_mah
    if payload.voltage_mv is not None:
        device.last_voltage_mv = payload.voltage_mv
    if payload.amperage_ma is not None:
        device.last_amperage_ma = payload.amperage_ma
    if payload.power_watts is not None:
        device.last_power_watts = payload.power_watts
    device.last_time_remaining_minutes = payload.time_remaining_minutes
    if charging_rate is not None:
        device.last_charging_rate_pct_per_min = charging_rate
    elif not payload.is_charging:
        device.last_charging_rate_pct_per_min = 0.0
    device.last_seen_at = now
    device.last_data_source = "live"
    if payload.os_platform:
        device.os_platform = payload.os_platform
    if payload.agent_version:
        device.agent_version = payload.agent_version

    db.flush()

    # Recompute ML prediction immediately upon reading ingestion
    prediction = generate_prediction_for_device(
        db,
        device,
        active_session=active_session,
        observed_at=now,
    )

    # Trigger notification & anomaly rules for active charging session
    if trigger_notifications and active_session is not None:
        # 1. Target reached / completion alarm
        if payload.battery_percentage >= active_session.target_percentage and not active_session.completion_notified:
            active_session.completion_notified = True
            create_notification(
                db,
                user_id=device.user_id,
                device_id=device.id,
                session_id=active_session.id,
                notification_type="charging_complete",
                severity="success",
                title=f"Target reached: {device.name} ({payload.battery_percentage:.0f}%)",
                message=f"{device.name} reached your {active_session.target_percentage}% target. Unplug when convenient.",
                is_alarm=True,
                is_demo=(data_source == "simulated"),
            )
        # 2. Almost complete alert (within threshold or lead time)
        elif (
            not active_session.almost_complete_notified
            and not active_session.completion_notified
            and payload.is_charging
            and (
                (active_session.target_percentage - payload.battery_percentage) <= prefs.almost_complete_threshold
                or (0 < prediction.estimated_remaining_minutes <= prefs.alarm_lead_minutes)
            )
        ):
            active_session.almost_complete_notified = True
            create_notification(
                db,
                user_id=device.user_id,
                device_id=device.id,
                session_id=active_session.id,
                notification_type="charging_almost_complete",
                severity="info",
                title=f"Almost ready: {device.name} ({payload.battery_percentage:.0f}%)",
                message=f"Estimated {prediction.estimated_remaining_minutes:.0f} min remaining to hit {active_session.target_percentage}%.",
                is_alarm=prefs.alarm_enabled,
                is_demo=(data_source == "simulated"),
            )

        # 3. Anomaly detection: unusually high temperature or abnormally slow charging vs historical avg
        if not active_session.anomaly_notified:
            anomaly_msg = None
            if temp_c is not None and temp_c >= 43.0:
                anomaly_msg = f"Reported battery temperature is elevated ({temp_c:.1f}°C) while charging."
            elif charging_rate is not None and active_session.duration_minutes and active_session.duration_minutes >= 10:
                hist_rate = get_historical_avg_rate(db, device.id)
                if hist_rate and hist_rate > 0.3 and charging_rate < hist_rate * 0.4 and payload.battery_percentage < 80:
                    anomaly_msg = (
                        f"Charging speed ({charging_rate:.2f}%/min) is significantly below this device's "
                        f"historical average ({hist_rate:.2f}%/min)."
                    )
            if anomaly_msg:
                active_session.anomaly_notified = True
                create_notification(
                    db,
                    user_id=device.user_id,
                    device_id=device.id,
                    session_id=active_session.id,
                    notification_type="unusual_charging_behavior",
                    severity="warning",
                    title=f"Unusual charging pattern: {device.name}",
                    message=anomaly_msg,
                    is_alarm=False,
                    is_demo=(data_source == "simulated"),
                )

    # Disconnected transition when no active session existed but previously plugged
    elif trigger_notifications and prev_plugged is True and not payload.power_plugged:
        create_notification(
            db,
            user_id=device.user_id,
            device_id=device.id,
            notification_type="battery_disconnected",
            severity="info",
            title=f"Power disconnected: {device.name}",
            message=f"{device.name} switched to battery power at {payload.battery_percentage:.0f}%.",
            is_alarm=False,
            is_demo=(data_source == "simulated"),
        )

    # 4. Evaluate user-configured percentage-based alarms (no clock timer)
    if trigger_notifications:
        pct_alarms = list(
            db.scalars(
                select(ScheduledReminder).where(
                    ScheduledReminder.user_id == device.user_id,
                    ScheduledReminder.is_active.is_(True),
                )
            ).all()
        )
        for alarm in pct_alarms:
            if alarm.device_id is not None and alarm.device_id != device.id:
                continue
            state = dict(alarm.triggered_state or {})
            if payload.power_plugged:
                marker = active_session.id if active_session is not None else "plugged"
                if payload.battery_percentage >= alarm.target_percentage and state.get(device.id) != marker:
                    state[device.id] = marker
                    alarm.triggered_state = state
                    alarm.last_triggered_at = now
                    create_notification(
                        db,
                        user_id=device.user_id,
                        device_id=device.id,
                        session_id=active_session.id if active_session else None,
                        notification_type="scheduled_reminder",
                        severity="success",
                        title=f"{alarm.label}: {device.name} ({payload.battery_percentage:.0f}%)",
                        message=(
                            f"{device.name} reached your {alarm.target_percentage}% percentage alarm threshold "
                            "while charging. Unplug when convenient."
                        ),
                        is_alarm=True,
                        is_demo=(data_source == "simulated"),
                    )
            elif device.id in state:
                # Clear trigger state when unplugged so alarm re-arms for the next charge
                alarm.triggered_state = {k: v for k, v in state.items() if k != device.id}

    db.commit()
    db.refresh(reading)
    db.refresh(device)

    # Broadcast real-time update over WebSocket
    conn_status = compute_connection_status(device, now=now)
    ws_manager.broadcast_from_thread(
        device.user_id,
        {
            "type": "battery_update",
            "device_id": device.id,
            "device_name": device.name,
            "connection_status": conn_status,
            "reading": {
                "id": reading.id,
                "battery_percentage": reading.battery_percentage,
                "is_charging": reading.is_charging,
                "power_plugged": reading.power_plugged,
                "temperature_c": reading.temperature_c,
                "battery_health_pct": reading.battery_health_pct,
                "cycle_count": reading.cycle_count,
                "voltage_mv": reading.voltage_mv,
                "amperage_ma": reading.amperage_ma,
                "power_watts": reading.power_watts,
                "time_remaining_minutes": reading.time_remaining_minutes,
                "charging_rate_pct_per_min": reading.charging_rate_pct_per_min,
                "data_source": reading.data_source,
                "recorded_at": ensure_utc(reading.recorded_at).isoformat(),
            },
            "prediction": {
                "estimated_remaining_minutes": prediction.estimated_remaining_minutes,
                "interval_low_minutes": prediction.interval_low_minutes,
                "interval_high_minutes": prediction.interval_high_minutes,
                "predicted_completion_at": ensure_utc(prediction.predicted_completion_at).isoformat()
                if prediction.predicted_completion_at
                else None,
                "confidence_score": prediction.confidence_score,
                "prediction_state": prediction.prediction_state,
                "is_synthetic_model": prediction.is_synthetic_model,
            },
            "session_status": active_session.status if active_session else ("charging_stopped" if prev_charging else "idle"),
        },
    )

    return reading, active_session, prediction
