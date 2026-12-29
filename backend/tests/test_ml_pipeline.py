from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.ml.predict import ChargingPredictor
from app.ml.train import MIN_REAL_SESSIONS, train_and_evaluate_real
from app.models.battery_reading import BatteryReading
from app.models.charging_session import ChargingSession
from app.models.device import Device
from tests.conftest import register_user


def test_real_ml_trains_only_on_real_completed_sessions(client, db_session, tmp_path: Path):
    _tok, user = register_user(client, "realml@example.com", "StrongPass123!")
    dev = Device(user_id=user["id"], name="Real MacBook", device_type="laptop", is_demo=False)
    db_session.add(dev)
    db_session.flush()

    # Empty predictor uses live OS/measured telemetry, never synthetic models
    pred_engine = ChargingPredictor(artifacts_dir=tmp_path)
    assert not pred_engine.is_loaded

    os_eta = pred_engine.predict(
        current_percentage=45.0,
        target_percentage=80,
        device_type="laptop",
        is_charging=True,
        power_plugged=True,
        os_time_remaining_minutes=100,
    )
    assert os_eta["prediction_state"] == "charging"
    assert os_eta["is_synthetic_model"] is False
    assert os_eta["model_name"] == "OS Time-to-Full Telemetry"
    assert os_eta["estimated_remaining_minutes"] > 0

    disc = pred_engine.predict(
        current_percentage=90.0,
        target_percentage=80,
        device_type="laptop",
        is_charging=False,
        power_plugged=False,
        os_time_remaining_minutes=700,
    )
    assert disc["prediction_state"] == "disconnected"
    assert "11h 40m" in disc["explanation"]

    # Seed MIN_REAL_SESSIONS real completed charging sessions with live readings
    base = datetime.now(timezone.utc) - timedelta(days=3)
    for s_idx in range(MIN_REAL_SESSIONS + 1):
        started = base + timedelta(hours=s_idx * 8)
        dur = 40.0 + s_idx * 2
        ended = started + timedelta(minutes=dur)
        sess = ChargingSession(
            device_id=dev.id,
            started_at=started,
            ended_at=ended,
            reached_target_at=ended,
            start_percentage=30.0,
            end_percentage=80.0,
            target_percentage=80,
            duration_minutes=dur,
            avg_charging_rate_pct_per_min=50.0 / dur,
            is_demo=False,
            status="completed",
            readings_count=6,
        )
        db_session.add(sess)
        db_session.flush()

        for step in range(6):
            frac = step / 5.0
            ts = started + timedelta(minutes=dur * frac)
            db_session.add(
                BatteryReading(
                    device_id=dev.id,
                    session_id=sess.id,
                    battery_percentage=30.0 + 50.0 * frac,
                    is_charging=True,
                    power_plugged=True,
                    charging_rate_pct_per_min=50.0 / dur,
                    data_source="live",
                    recorded_at=ts,
                )
            )
    db_session.commit()

    report = train_and_evaluate_real(db_session, artifacts_dir=tmp_path, seed=42)
    assert report["is_synthetic_data"] is False
    assert report["trained"] is True
    assert report["dataset_sessions"] >= MIN_REAL_SESSIONS
    assert (tmp_path / "model.joblib").exists()

    assert pred_engine.reload()
    ml_pred = pred_engine.predict(
        current_percentage=42.0,
        target_percentage=80,
        device_type="laptop",
        is_charging=True,
        power_plugged=True,
        historical_charging_rate=1.1,
        recent_charging_rate=1.1,
    )
    assert ml_pred["prediction_state"] == "charging"
    assert ml_pred["is_synthetic_model"] is False
    assert ml_pred["model_name"] == report["selected_model"]
