from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class BatteryReadingIn(BaseModel):
    device_id: Optional[str] = None
    battery_percentage: float = Field(..., ge=0.0, le=100.0)
    is_charging: bool
    power_plugged: bool
    fully_charged: Optional[bool] = None
    temperature_c: Optional[float] = Field(default=None, ge=-20.0, le=100.0)
    battery_health_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    cycle_count: Optional[int] = Field(default=None, ge=0, le=10000)
    battery_chip: Optional[str] = Field(default=None, max_length=64)
    battery_condition: Optional[str] = Field(default=None, max_length=32)
    design_capacity_mah: Optional[int] = Field(default=None, ge=0, le=100000)
    full_charge_capacity_mah: Optional[int] = Field(default=None, ge=0, le=100000)
    nominal_charge_capacity_mah: Optional[int] = Field(default=None, ge=0, le=100000)
    current_capacity_mah: Optional[int] = Field(default=None, ge=0, le=100000)
    voltage_mv: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    amperage_ma: Optional[float] = Field(default=None, ge=-50000.0, le=50000.0)
    power_watts: Optional[float] = Field(default=None, ge=-500.0, le=500.0)
    time_remaining_minutes: Optional[int] = Field(default=None, ge=0, le=10000)
    recorded_at: Optional[datetime] = None
    os_platform: Optional[str] = Field(default=None, max_length=64)
    agent_version: Optional[str] = Field(default=None, max_length=32)


class BatteryReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    session_id: Optional[str] = None
    battery_percentage: float
    is_charging: bool
    power_plugged: bool
    temperature_c: Optional[float] = None
    battery_health_pct: Optional[float] = None
    cycle_count: Optional[int] = None
    charging_rate_pct_per_min: Optional[float] = None
    voltage_mv: Optional[float] = None
    amperage_ma: Optional[float] = None
    power_watts: Optional[float] = None
    time_remaining_minutes: Optional[int] = None
    data_source: str
    recorded_at: datetime


class BatteryIngestResponse(BaseModel):
    reading: BatteryReadingOut
    session_id: Optional[str] = None
    session_status: Optional[str] = None
    prediction_eta_minutes: Optional[float] = None
    prediction_completion_at: Optional[datetime] = None
    data_source: str


class ChargingSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    device_name: Optional[str] = None
    device_type: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    reached_target_at: Optional[datetime] = None
    start_percentage: float
    end_percentage: Optional[float] = None
    target_percentage: int
    duration_minutes: Optional[float] = None
    plugged_after_target_minutes: float
    avg_charging_rate_pct_per_min: Optional[float] = None
    peak_temperature_c: Optional[float] = None
    is_overnight: bool
    is_demo: bool
    status: str
    readings_count: int
