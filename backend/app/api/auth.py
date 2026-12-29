from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import (
    FirebaseTokenVerificationUnavailable,
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
    verify_firebase_id_token,
)
from app.database.session import get_db
from app.models.battery_reading import BatteryReading
from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.models.notification import Notification
from app.models.recommendation import Recommendation
from app.models.user import PasswordResetToken, User, UserPreference
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    FirebaseLoginRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    UserPreferenceOut,
    UserPreferenceUpdate,
)
from app.schemas.common import MessageResponse
from app.services.notification_service import _send_email_smtp, get_or_create_preferences
from app.services.prediction_service import ensure_utc
from app.services.ringtone_service import delete_user_ringtones_dir

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        timezone=payload.timezone.strip() or "UTC",
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    prefs = UserPreference(user_id=user.id)
    db.add(prefs)
    db.commit()
    db.refresh(user)
    db.refresh(prefs)

    settings = get_settings()
    token = create_access_token(user.id)
    return AuthResponse(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been deactivated.")

    user.last_login_at = datetime.now(timezone.utc)
    get_or_create_preferences(db, user.id)
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(user.id)
    return AuthResponse(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/firebase", response_model=AuthResponse)
def firebase_login(payload: FirebaseLoginRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        identity = verify_firebase_id_token(payload.id_token, settings.FIREBASE_PROJECT_ID)
    except FirebaseTokenVerificationUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in verification is temporarily unavailable. Please try again.",
        ) from exc

    if identity is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google sign-in could not be verified. Please try again.",
        )

    email = identity["email"].lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        full_name = (identity.get("name") or email.split("@", 1)[0]).strip()[:120]
        user = User(
            email=email,
            full_name=full_name or email,
            password_hash=hash_password(secrets.token_urlsafe(48)),
            timezone=payload.timezone.strip() or "UTC",
            last_login_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.flush()
    elif not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been deactivated.")

    user.last_login_at = datetime.now(timezone.utc)
    get_or_create_preferences(db, user.id)
    db.commit()
    db.refresh(user)

    return AuthResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(_user: User = Depends(get_current_user)):
    # Stateless JWT logout; frontend clears stored token.
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_or_create_preferences(db, user.id)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.timezone is not None:
        user.timezone = payload.timezone.strip() or "UTC"
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from current password.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return MessageResponse(message="Password updated successfully.")


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    generic_msg = "If an account exists for that email, a password reset link/token has been generated."

    if user is None:
        return ForgotPasswordResponse(message=generic_msg)

    raw_token, token_hash = generate_opaque_token(24)
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES),
    )
    db.add(reset)
    db.commit()

    preview = None
    if settings.smtp_configured:
        _send_email_smtp(
            user.email,
            "Password Reset Request",
            f"Use this reset token within {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes:\n\n{raw_token}",
        )
    elif settings.ENVIRONMENT != "production":
        preview = raw_token

    return ForgotPasswordResponse(message=generic_msg, reset_token_preview=preview)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.token.strip())
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    now = datetime.now(timezone.utc)
    if record is None or record.used_at is not None or (ensure_utc(record.expires_at) or now) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token is invalid or expired.")

    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = now
    db.commit()
    return MessageResponse(message="Password has been reset. You can now sign in with your new password.")


@router.get("/preferences", response_model=UserPreferenceOut)
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = get_or_create_preferences(db, user.id)
    db.commit()
    db.refresh(prefs)
    return UserPreferenceOut.model_validate(prefs)


@router.patch("/preferences", response_model=UserPreferenceOut)
def update_preferences(
    payload: UserPreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = get_or_create_preferences(db, user.id)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("alarm_sound") == "custom" and not prefs.custom_alarm_storage_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a custom ringtone audio file before selecting Custom Ringtone.",
        )
    for field, value in updates.items():
        setattr(prefs, field, value)
    db.commit()
    db.refresh(prefs)
    return UserPreferenceOut.model_validate(prefs)


@router.get("/export-data")
def export_user_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    devices = list(db.scalars(select(Device).where(Device.user_id == user.id)).all())
    dev_ids = [d.id for d in devices]
    sessions = (
        list(db.scalars(select(ChargingSession).where(ChargingSession.device_id.in_(dev_ids))).all())
        if dev_ids
        else []
    )
    readings_count = (
        len(list(db.scalars(select(BatteryReading.id).where(BatteryReading.device_id.in_(dev_ids))).all()))
        if dev_ids
        else 0
    )
    notifications = list(db.scalars(select(Notification).where(Notification.user_id == user.id)).all())
    recs = list(db.scalars(select(Recommendation).where(Recommendation.user_id == user.id)).all())

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "timezone": user.timezone,
            "created_at": ensure_utc(user.created_at).isoformat(),
        },
        "devices": [
            {
                "id": d.id,
                "name": d.name,
                "device_type": d.device_type,
                "target_percentage": d.target_percentage,
                "is_demo": d.is_demo,
            }
            for d in devices
        ],
        "charging_sessions": [
            {
                "id": s.id,
                "device_id": s.device_id,
                "started_at": ensure_utc(s.started_at).isoformat(),
                "ended_at": ensure_utc(s.ended_at).isoformat() if s.ended_at else None,
                "start_percentage": s.start_percentage,
                "end_percentage": s.end_percentage,
                "duration_minutes": s.duration_minutes,
                "is_demo": s.is_demo,
            }
            for s in sessions
        ],
        "total_battery_readings": readings_count,
        "notifications_count": len(notifications),
        "recommendations_count": len(recs),
    }


@router.delete("/account", response_model=MessageResponse)
def delete_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = user.id
    db.delete(user)
    db.commit()
    delete_user_ringtones_dir(user_id)
    return MessageResponse(message="Account and all associated data have been permanently deleted.")
