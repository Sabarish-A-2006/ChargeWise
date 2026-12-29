from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

DeviceType = Literal["laptop", "smartphone", "tablet", "wearable", "other"]


class DeviceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    device_type: DeviceType = "laptop"
    os_platform: Optional[str] = Field(default=None, max_length=64)
    model_name: Optional[str] = Field(default=None, max_length=120)
    battery_capacity_wh: Optional[float] = Field(default=None, gt=0, le=500)
    target_percentage: int = Field(default=80, ge=50, le=100)
    polling_interval_seconds: int = Field(default=30, ge=5, le=600)
    allow_temperature: bool = True
    allow_health_metrics: bool = True


class DeviceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    device_type: Optional[DeviceType] = None
    os_platform: Optional[str] = Field(default=None, max_length=64)
    model_name: Optional[str] = Field(default=None, max_length=120)
    battery_capacity_wh: Optional[float] = Field(default=None, gt=0, le=500)
    target_percentage: Optional[int] = Field(default=None, ge=50, le=100)
    monitoring_enabled: Optional[bool] = None
    allow_temperature: Optional[bool] = None
    allow_health_metrics: Optional[bool] = None
    polling_interval_seconds: Optional[int] = Field(default=None, ge=5, le=600)


class DeviceCredentialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    key_prefix: str
    label: str
    is_active: bool
    last_used_at: Optional[datetime] = None
    created_at: datetime


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    device_type: str
    os_platform: Optional[str] = None
    model_name: Optional[str] = None
    battery_capacity_wh: Optional[float] = None
    target_percentage: int
    is_demo: bool
    is_local_host: bool = False
    monitoring_enabled: bool
    allow_temperature: bool
    allow_health_metrics: bool
    polling_interval_seconds: int
    last_battery_percentage: Optional[float] = None
    last_is_charging: Optional[bool] = None
    last_power_plugged: Optional[bool] = None
    last_fully_charged: Optional[bool] = None
    last_temperature_c: Optional[float] = None
    last_battery_health_pct: Optional[float] = None
    last_cycle_count: Optional[int] = None
    battery_chip: Optional[str] = None
    battery_condition: Optional[str] = None
    design_capacity_mah: Optional[int] = None
    full_charge_capacity_mah: Optional[int] = None
    nominal_charge_capacity_mah: Optional[int] = None
    current_capacity_mah: Optional[int] = None
    last_voltage_mv: Optional[float] = None
    last_amperage_ma: Optional[float] = None
    last_power_watts: Optional[float] = None
    last_time_remaining_minutes: Optional[int] = None
    last_charging_rate_pct_per_min: Optional[float] = None
    last_seen_at: Optional[datetime] = None
    last_data_source: Optional[str] = None
    agent_version: Optional[str] = None
    connection_status: str = "never_seen"  # live | stale | never_seen
    created_at: datetime
    updated_at: datetime
    latest_prediction_eta_minutes: Optional[float] = None
    latest_prediction_completion_at: Optional[datetime] = None
    latest_prediction_confidence: Optional[float] = None
    latest_prediction_state: Optional[str] = None
    latest_prediction_source: Optional[str] = None


class DeviceCreatedResponse(BaseModel):
    device: DeviceOut
    api_key: str
    key_prefix: str
    note: str = "Store this API key securely. It will only be displayed once."


class PairingTokenCreate(BaseModel):
    suggested_name: Optional[str] = Field(default=None, max_length=100)
    suggested_type: DeviceType = "laptop"


class PairingTokenResponse(BaseModel):
    pairing_token: str
    expires_at: datetime
    suggested_name: Optional[str] = None
    suggested_type: str
    qr_payload: str


class PairingClaimRequest(BaseModel):
    pairing_token: str = Field(..., min_length=10, max_length=256)
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    device_type: Optional[DeviceType] = None
    os_platform: Optional[str] = Field(default=None, max_length=64)
    model_name: Optional[str] = Field(default=None, max_length=120)
