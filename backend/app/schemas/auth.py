from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

AlarmSoundType = Literal["pulse_chime", "horizon_bell", "crisp_sonar", "gentle_rise", "custom"]


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    timezone: str = Field(default="UTC", max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class FirebaseLoginRequest(BaseModel):
    id_token: str = Field(..., min_length=100, max_length=8192)
    timezone: str = Field(default="UTC", max_length=64)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    # Only populated in non-production when SMTP is not configured so local testing works cleanly
    reset_token_preview: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    timezone: Optional[str] = Field(default=None, max_length=64)


class UserPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    theme: str
    default_target_percentage: int
    almost_complete_threshold: int
    reminder_interval_minutes: int
    alert_completion: bool
    alert_almost_complete: bool
    alert_disconnected: bool
    alert_connection_lost: bool
    alert_unusual_behavior: bool
    alert_scheduled_reminder: bool
    in_app_enabled: bool
    browser_push_enabled: bool
    email_enabled: bool
    telegram_enabled: bool
    telegram_chat_id: Optional[str] = None
    alarm_enabled: bool
    desktop_alarm_enabled: bool = True
    alarm_sound: str
    alarm_volume: float
    alarm_lead_minutes: int
    custom_alarm_filename: Optional[str] = None
    custom_alarm_mime: Optional[str] = None
    custom_alarm_size_bytes: Optional[int] = None
    data_retention_days: int
    share_anonymous_stats: bool


class UserPreferenceUpdate(BaseModel):
    theme: Optional[Literal["dark", "light"]] = None
    default_target_percentage: Optional[int] = Field(default=None, ge=50, le=100)
    almost_complete_threshold: Optional[int] = Field(default=None, ge=1, le=30)
    reminder_interval_minutes: Optional[int] = Field(default=None, ge=5, le=120)
    alert_completion: Optional[bool] = None
    alert_almost_complete: Optional[bool] = None
    alert_disconnected: Optional[bool] = None
    alert_connection_lost: Optional[bool] = None
    alert_unusual_behavior: Optional[bool] = None
    alert_scheduled_reminder: Optional[bool] = None
    in_app_enabled: Optional[bool] = None
    browser_push_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    telegram_enabled: Optional[bool] = None
    telegram_chat_id: Optional[str] = Field(default=None, max_length=64)
    alarm_enabled: Optional[bool] = None
    desktop_alarm_enabled: Optional[bool] = None
    alarm_sound: Optional[AlarmSoundType] = None
    alarm_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    alarm_lead_minutes: Optional[int] = Field(default=None, ge=1, le=30)
    data_retention_days: Optional[int] = Field(default=None, ge=7, le=365)
    share_anonymous_stats: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    timezone: str
    last_login_at: Optional[datetime] = None
    created_at: datetime
    preferences: Optional[UserPreferenceOut] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
