from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.device import Device


class ChargingSession(Base, TimestampMixin):
    __tablename__ = "charging_sessions"
    __table_args__ = (
        Index("ix_charging_sessions_device_started", "device_id", "started_at"),
        Index("ix_charging_sessions_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reached_target_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    start_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    end_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_percentage: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    duration_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    plugged_after_target_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_charging_rate_pct_per_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    peak_temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_overnight: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    readings_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Notification dedupe flags for this session
    almost_complete_notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completion_notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    anomaly_notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    device: Mapped["Device"] = relationship("Device", back_populates="charging_sessions")
