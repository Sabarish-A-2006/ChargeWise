from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_device
from app.core.security import generate_device_api_key, generate_opaque_token, hash_token
from app.database.session import get_db
from app.models.device import Device, DeviceCredential, PairingToken
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.battery import BatteryReadingIn
from app.schemas.common import MessageResponse
from app.schemas.device import (
    DeviceCreate,
    DeviceCreatedResponse,
    DeviceCredentialOut,
    DeviceOut,
    DeviceUpdate,
    PairingClaimRequest,
    PairingTokenCreate,
    PairingTokenResponse,
)
from app.services.battery_service import ingest_battery_reading
from app.services.host_battery import read_connected_host_snapshot
from app.services.prediction_service import compute_connection_status, ensure_utc

router = APIRouter(prefix="/api/devices", tags=["Devices"])


def _snapshot_to_reading_in(snap) -> BatteryReadingIn:
    return BatteryReadingIn(
        battery_percentage=snap.battery_percentage,
        is_charging=snap.is_charging,
        power_plugged=snap.power_plugged,
        fully_charged=snap.fully_charged,
        temperature_c=snap.temperature_c,
        battery_health_pct=snap.battery_health_pct,
        cycle_count=snap.cycle_count,
        battery_chip=snap.battery_chip,
        battery_condition=snap.battery_condition,
        design_capacity_mah=snap.design_capacity_mah,
        full_charge_capacity_mah=snap.full_charge_capacity_mah,
        nominal_charge_capacity_mah=snap.nominal_charge_capacity_mah,
        current_capacity_mah=snap.current_capacity_mah,
        voltage_mv=snap.voltage_mv,
        amperage_ma=snap.amperage_ma,
        power_watts=snap.power_watts,
        time_remaining_minutes=snap.time_remaining_minutes,
        os_platform=snap.os_platform,
        agent_version="local-host-1.0",
    )


def serialize_device(db: Session, device: Device) -> DeviceOut:
    latest_pred = db.scalar(
        select(Prediction)
        .where(Prediction.device_id == device.id)
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    out = DeviceOut.model_validate(device)
    out.connection_status = compute_connection_status(device)
    if latest_pred:
        out.latest_prediction_eta_minutes = latest_pred.estimated_remaining_minutes
        out.latest_prediction_completion_at = latest_pred.predicted_completion_at
        out.latest_prediction_confidence = latest_pred.confidence_score
        out.latest_prediction_state = latest_pred.prediction_state
        out.latest_prediction_source = latest_pred.model_name
    return out


@router.get("", response_model=List[DeviceOut])
def list_devices(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    devices = list(
        db.scalars(
            select(Device)
            .where(Device.user_id == user.id, Device.is_demo.is_(False))
            .order_by(Device.is_local_host.desc(), Device.created_at.desc())
        ).all()
    )
    return [serialize_device(db, d) for d in devices]


@router.post("/connect-local", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def connect_local_host_device(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Connect and immediately poll the real host machine running ChargeWise AI."""
    snap = read_connected_host_snapshot()
    if snap is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No accessible hardware battery detected on this host machine. Use the remote Python agent for other devices.",
        )

    device = db.scalar(
        select(Device).where(
            Device.user_id == user.id,
            Device.is_local_host.is_(True),
            Device.is_demo.is_(False),
        )
    )
    if device is None:
        device = Device(
            user_id=user.id,
            name=(snap.device_name or snap.model_name or "Connected Device").strip(),
            device_type="laptop",
            os_platform=snap.os_platform,
            model_name=snap.model_name,
            target_percentage=80,
            is_demo=False,
            is_local_host=True,
            monitoring_enabled=True,
            polling_interval_seconds=30,
            agent_version="local-host-1.0",
        )
        db.add(device)
        db.flush()
    else:
        device.os_platform = snap.os_platform or device.os_platform
        device.model_name = snap.model_name or device.model_name
        device.monitoring_enabled = True

    ingest_battery_reading(
        db,
        device,
        _snapshot_to_reading_in(snap),
        data_source="live",
        trigger_notifications=True,
    )
    db.refresh(device)
    return serialize_device(db, device)


@router.post("/{device_id}/poll-local", response_model=DeviceOut)
def poll_local_host_device(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trigger an immediate real OS battery read for a connected local host device."""
    device = get_owned_device(device_id, user, db)
    if not device.is_local_host:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only the locally connected host device can be polled directly by the backend.",
        )
    snap = read_connected_host_snapshot()
    if snap is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to read host battery telemetry right now.",
        )
    ingest_battery_reading(
        db,
        device,
        _snapshot_to_reading_in(snap),
        data_source="live",
        trigger_notifications=True,
    )
    db.refresh(device)
    return serialize_device(db, device)


@router.post("", response_model=DeviceCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = Device(
        user_id=user.id,
        name=payload.name.strip(),
        device_type=payload.device_type,
        os_platform=payload.os_platform,
        model_name=payload.model_name,
        battery_capacity_wh=payload.battery_capacity_wh,
        target_percentage=payload.target_percentage,
        polling_interval_seconds=payload.polling_interval_seconds,
        allow_temperature=payload.allow_temperature,
        allow_health_metrics=payload.allow_health_metrics,
        is_demo=False,
    )
    db.add(device)
    db.flush()

    raw_key, prefix, key_hash = generate_device_api_key()
    cred = DeviceCredential(
        device_id=device.id,
        key_prefix=prefix,
        key_hash=key_hash,
        label="Primary Agent Key",
    )
    db.add(cred)
    db.commit()
    db.refresh(device)

    return DeviceCreatedResponse(
        device=serialize_device(db, device),
        api_key=raw_key,
        key_prefix=prefix,
    )


@router.post("/pairing-tokens", response_model=PairingTokenResponse, status_code=status.HTTP_201_CREATED)
def create_pairing_token(
    payload: PairingTokenCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_token, token_hash = generate_opaque_token(20)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    pt = PairingToken(
        user_id=user.id,
        token_hash=token_hash,
        suggested_name=payload.suggested_name,
        suggested_type=payload.suggested_type,
        expires_at=expires_at,
    )
    db.add(pt)
    db.commit()

    base_url = str(request.base_url).rstrip("/")
    qr_payload = json.dumps(
        {
            "app": "ChargeWise AI",
            "api_url": base_url,
            "pairing_token": raw_token,
            "suggested_name": payload.suggested_name,
            "suggested_type": payload.suggested_type,
            "expires_at": expires_at.isoformat(),
        }
    )
    return PairingTokenResponse(
        pairing_token=raw_token,
        expires_at=expires_at,
        suggested_name=payload.suggested_name,
        suggested_type=payload.suggested_type,
        qr_payload=qr_payload,
    )


@router.post("/pair", response_model=DeviceCreatedResponse, status_code=status.HTTP_201_CREATED)
def claim_pairing_token(payload: PairingClaimRequest, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.pairing_token.strip())
    pt = db.scalar(select(PairingToken).where(PairingToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if pt is None or pt.claimed_at is not None or (ensure_utc(pt.expires_at) or now) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pairing token is invalid, used, or expired.")

    device = Device(
        user_id=pt.user_id,
        name=(payload.name or pt.suggested_name or "Paired Device").strip(),
        device_type=payload.device_type or pt.suggested_type or "laptop",
        os_platform=payload.os_platform,
        model_name=payload.model_name,
        is_demo=False,
    )
    db.add(device)
    db.flush()

    raw_key, prefix, key_hash = generate_device_api_key()
    cred = DeviceCredential(
        device_id=device.id,
        key_prefix=prefix,
        key_hash=key_hash,
        label="QR Paired Key",
    )
    db.add(cred)
    pt.claimed_at = now
    pt.claimed_device_id = device.id
    db.commit()
    db.refresh(device)

    return DeviceCreatedResponse(
        device=serialize_device(db, device),
        api_key=raw_key,
        key_prefix=prefix,
    )


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    return serialize_device(db, device)


@router.patch("/{device_id}", response_model=DeviceOut)
def update_device(
    device_id: str,
    payload: DeviceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(device, field, value)
    db.commit()
    db.refresh(device)
    return serialize_device(db, device)


@router.delete("/{device_id}", response_model=MessageResponse)
def delete_device(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    db.delete(device)
    db.commit()
    return MessageResponse(message=f"Device '{device.name}' deleted.")


@router.get("/{device_id}/credentials", response_model=List[DeviceCredentialOut])
def list_credentials(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    creds = list(
        db.scalars(
            select(DeviceCredential)
            .where(DeviceCredential.device_id == device.id)
            .order_by(DeviceCredential.created_at.desc())
        ).all()
    )
    return [DeviceCredentialOut.model_validate(c) for c in creds]


@router.post("/{device_id}/rotate-key", response_model=DeviceCreatedResponse)
def rotate_device_key(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    now = datetime.now(timezone.utc)
    active_creds = db.scalars(
        select(DeviceCredential).where(
            DeviceCredential.device_id == device.id,
            DeviceCredential.is_active.is_(True),
        )
    ).all()
    for c in active_creds:
        c.is_active = False
        c.revoked_at = now

    raw_key, prefix, key_hash = generate_device_api_key()
    cred = DeviceCredential(
        device_id=device.id,
        key_prefix=prefix,
        key_hash=key_hash,
        label="Rotated Agent Key",
    )
    db.add(cred)
    db.commit()
    db.refresh(device)

    return DeviceCreatedResponse(
        device=serialize_device(db, device),
        api_key=raw_key,
        key_prefix=prefix,
        note="Previous keys were revoked. Store this new API key securely — it is displayed once.",
    )
