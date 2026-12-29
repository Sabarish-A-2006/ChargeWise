from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.device import Device


class BatteryReading(Base):
    __tablename__ = "battery_readings"
    __table_args__ = (
        Index("ix_battery_readings_device_time", "device_id", "recorded_at"),
        Index("ix_battery_readings_session", "session_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("charging_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    battery_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    is_charging: Mapped[bool] = mapped_column(Boolean, nullable=False)
    power_plugged: Mapped[bool] = mapped_column(Boolean, nullable=False)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery_health_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cycle_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    charging_rate_pct_per_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    voltage_mv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    amperage_ma: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    power_watts: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    time_remaining_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    data_source: Mapped[str] = mapped_column(String(24), default="live", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    device: Mapped["Device"] = relationship("Device", back_populates="readings")
