from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    session_id: Optional[str] = None
    notification_type: str
    severity: str
    title: str
    message: str
    status: str
    is_alarm: bool
    alarm_sound: Optional[str] = None
    snoozed_until: Optional[datetime] = None
    scheduled_for: datetime
    dispatched_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    dismissed_at: Optional[datetime] = None
    delivery_channels: Optional[Dict[str, Any]] = None
    is_demo: bool
    created_at: datetime


class NotificationPatch(BaseModel):
    action: Literal["read", "unread", "dismiss", "snooze"]
    snooze_minutes: Optional[int] = Field(default=10, ge=1, le=120)


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(..., min_length=10)
    p256dh: str = Field(..., min_length=10)
    auth: str = Field(..., min_length=5)
    user_agent: Optional[str] = Field(default=None, max_length=255)


class PushConfigResponse(BaseModel):
    web_push_configured: bool
    vapid_public_key: Optional[str] = None
    smtp_configured: bool
    telegram_configured: bool
    desktop_alarm_available: bool = False
    desktop_alarm_platform: Optional[str] = None
    desktop_alarm_player: Optional[str] = None
    desktop_notifier_available: bool = False
    desktop_alarm_formats: List[str] = []
    desktop_alarm_reason: Optional[str] = None
    note: str


class TestAlarmRequest(BaseModel):
    device_id: Optional[str] = None
    title: str = Field(default="Test Charging Alarm", max_length=160)
    message: str = Field(default="This is a test alarm dispatched by the ChargeWise AI backend scheduler.", max_length=500)


class ScheduledReminderCreate(BaseModel):
    device_id: Optional[str] = None
    label: str = Field(..., min_length=2, max_length=120)
    target_percentage: int = Field(default=80, ge=10, le=100)
    is_active: bool = True
    # Legacy optional fields retained for backward compatibility (ignored by percentage trigger)
    reminder_hour: int = Field(default=0, ge=0, le=23)
    reminder_minute: int = Field(default=0, ge=0, le=59)
    days_of_week: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])


class ScheduledReminderUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=2, max_length=120)
    target_percentage: Optional[int] = Field(default=None, ge=10, le=100)
    is_active: Optional[bool] = None
    reminder_hour: Optional[int] = Field(default=None, ge=0, le=23)
    reminder_minute: Optional[int] = Field(default=None, ge=0, le=59)
    days_of_week: Optional[List[int]] = None


class ScheduledReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    label: str
    reminder_hour: int
    reminder_minute: int
    days_of_week: List[int]
    target_percentage: int
    is_active: bool
    last_triggered_at: Optional[datetime] = None
    created_at: datetime
