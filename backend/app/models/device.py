from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.battery_reading import BatteryReading
    from app.models.charging_session import ChargingSession
    from app.models.notification import Notification
    from app.models.prediction import Prediction
    from app.models.user import User


class Device(Base, TimestampMixin):
    __tablename__ = "devices"
    __table_args__ = (
        Index("ix_devices_user_type", "user_id", "device_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    device_type: Mapped[str] = mapped_column(String(32), default="laptop", nullable=False)
    os_platform: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    battery_capacity_wh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_percentage: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_local_host: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    monitoring_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_temperature: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_health_metrics: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    polling_interval_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    # Cached latest telemetry summary (updated atomically on reading ingestion)
    last_battery_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_is_charging: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    last_power_plugged: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    last_fully_charged: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    last_temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_battery_health_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_cycle_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    battery_chip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    battery_condition: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    design_capacity_mah: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    full_charge_capacity_mah: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    nominal_charge_capacity_mah: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_capacity_mah: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_voltage_mv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_amperage_ma: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_power_watts: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_time_remaining_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_charging_rate_pct_per_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_data_source: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    connection_lost_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    agent_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    owner: Mapped["User"] = relationship("User", back_populates="devices")
    credentials: Mapped[List["DeviceCredential"]] = relationship(
        "DeviceCredential",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    readings: Mapped[List["BatteryReading"]] = relationship(
        "BatteryReading",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    charging_sessions: Mapped[List["ChargingSession"]] = relationship(
        "ChargingSession",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    predictions: Mapped[List["Prediction"]] = relationship(
        "Prediction",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification",
        back_populates="device",
        cascade="all, delete-orphan",
    )


class DeviceCredential(Base, TimestampMixin):
    __tablename__ = "device_credentials"
    __table_args__ = (
        Index("ix_device_creds_prefix_active", "key_prefix", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(64), default="Primary Agent Key", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    device: Mapped["Device"] = relationship("Device", back_populates="credentials")


class PairingToken(Base, TimestampMixin):
    """Short-lived token used for QR-based device registration."""

    __tablename__ = "pairing_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    suggested_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    suggested_type: Mapped[str] = mapped_column(String(32), default="laptop", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    claimed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    claimed_device_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
