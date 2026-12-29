from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import authenticate_device_key, get_current_user, get_owned_device
from app.database.session import get_db
from app.models.battery_reading import BatteryReading
from app.models.user import User
from app.schemas.battery import (
    BatteryIngestResponse,
    BatteryReadingIn,
    BatteryReadingOut,
)
from app.services.battery_service import ingest_battery_reading

router = APIRouter(prefix="/api/battery", tags=["Battery Telemetry"])


@router.post("/readings", response_model=BatteryIngestResponse, status_code=status.HTTP_201_CREATED)
def submit_reading(
    payload: BatteryReadingIn,
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Ingest a genuine battery reading from an authenticated device monitoring agent."""
    if not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Provide a valid X-Device-Key header from your registered device agent.",
        )
    auth = authenticate_device_key(db, x_device_key)
    assert auth is not None
    device, _cred = auth
    if not device.monitoring_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Monitoring is disabled for this device.")

    reading, active_session, prediction = ingest_battery_reading(
        db,
        device,
        payload,
        data_source="live",
        trigger_notifications=True,
    )

    return BatteryIngestResponse(
        reading=BatteryReadingOut.model_validate(reading),
        session_id=active_session.id if active_session else None,
        session_status=active_session.status if active_session else None,
        prediction_eta_minutes=prediction.estimated_remaining_minutes if prediction else None,
        prediction_completion_at=prediction.predicted_completion_at if prediction else None,
        data_source="live",
    )


@router.get("/{device_id}/latest", response_model=Optional[BatteryReadingOut])
def get_latest_reading(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    reading = db.scalar(
        select(BatteryReading)
        .where(BatteryReading.device_id == device.id)
        .order_by(BatteryReading.recorded_at.desc())
        .limit(1)
    )
    return BatteryReadingOut.model_validate(reading) if reading else None


@router.get("/{device_id}/history", response_model=List[BatteryReadingOut])
def get_reading_history(
    device_id: str,
    limit: int = Query(default=120, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    readings = list(
        db.scalars(
            select(BatteryReading)
            .where(BatteryReading.device_id == device.id)
            .order_by(BatteryReading.recorded_at.desc())
            .limit(limit)
        ).all()
    )
    readings.reverse()
    return [BatteryReadingOut.model_validate(r) for r in readings]
