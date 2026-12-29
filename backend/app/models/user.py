from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.device import Device
    from app.models.notification import Notification, ScheduledReminder
    from app.models.recommendation import Recommendation


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    preferences: Mapped["UserPreference"] = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    devices: Mapped[List["Device"]] = relationship(
        "Device",
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    recommendations: Mapped[List["Recommendation"]] = relationship(
        "Recommendation",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    scheduled_reminders: Mapped[List["ScheduledReminder"]] = relationship(
        "ScheduledReminder",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reset_tokens: Mapped[List["PasswordResetToken"]] = relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    push_subscriptions: Mapped[List["PushSubscription"]] = relationship(
        "PushSubscription",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    theme: Mapped[str] = mapped_column(String(16), default="dark", nullable=False)
    default_target_percentage: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    almost_complete_threshold: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    reminder_interval_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    # Alert type toggles
    alert_completion: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_almost_complete: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_disconnected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_connection_lost: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_unusual_behavior: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_scheduled_reminder: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Channels
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    browser_push_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    telegram_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    telegram_chat_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Alarm audio settings
    alarm_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    desktop_alarm_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alarm_sound: Mapped[str] = mapped_column(String(32), default="pulse_chime", nullable=False)
    alarm_volume: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    alarm_lead_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    custom_alarm_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    custom_alarm_storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    custom_alarm_mime: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    custom_alarm_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Privacy & data retention
    data_retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    share_anonymous_stats: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="preferences")


class PasswordResetToken(Base, TimestampMixin):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="reset_tokens")


class PushSubscription(Base, TimestampMixin):
    __tablename__ = "push_subscriptions"
    __table_args__ = (
        Index("ix_push_sub_user_active", "user_id", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    endpoint: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    p256dh: Mapped[str] = mapped_column(String(255), nullable=False)
    auth: Mapped[str] = mapped_column(String(255), nullable=False)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="push_subscriptions")
