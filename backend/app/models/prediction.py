from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.device import Device


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_device_created", "device_id", "created_at"),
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
    current_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    target_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_remaining_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    interval_low_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    interval_high_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_completion_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    prediction_state: Mapped[str] = mapped_column(String(32), default="charging", nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    is_synthetic_model: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    features_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    explanation: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    device: Mapped["Device"] = relationship("Device", back_populates="predictions")
