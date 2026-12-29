from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class OverviewMetrics(BaseModel):
    total_devices: int
    live_devices: int
    demo_devices: int
    charging_devices: int
    fully_charged_devices: int
    stale_devices: int
    avg_charging_duration_minutes: float
    total_charging_sessions: int
    overnight_sessions: int
    overnight_percentage: float
    avg_plugged_after_target_minutes: float
    avg_charging_rate_pct_per_min: float
    charging_habit_score: int
    habit_score_breakdown: Dict[str, int]
    contains_demo_data: bool
    active_sessions_count: int


class TrendPoint(BaseModel):
    bucket: str
    label: str
    sessions: int
    avg_duration_minutes: float
    overnight_sessions: int
    avg_plugged_after_target_minutes: float
    avg_start_percentage: float
    avg_end_percentage: float


class DeviceComparisonItem(BaseModel):
    device_id: str
    device_name: str
    device_type: str
    is_demo: bool
    sessions_count: int
    avg_duration_minutes: float
    avg_charging_rate: float
    overnight_percentage: float
    avg_plugged_after_target_minutes: float
    current_percentage: Optional[float] = None


class DistributionBucket(BaseModel):
    label: str
    count: int


class CalendarDay(BaseModel):
    date: str
    sessions: int
    overnight_sessions: int
    total_duration_minutes: float
    intensity: int  # 0..4


class TrendsResponse(BaseModel):
    granularity: str
    days: int
    series: List[TrendPoint]
    device_comparison: List[DeviceComparisonItem]
    duration_distribution: List[DistributionBucket]
    start_battery_distribution: List[DistributionBucket]
    hour_distribution: List[DistributionBucket]
    calendar_heatmap: List[CalendarDay]
    contains_demo_data: bool


class WeeklyReport(BaseModel):
    period_start: datetime
    period_end: datetime
    sessions_this_week: int
    sessions_last_week: int
    sessions_delta_pct: Optional[float] = None
    avg_duration_minutes: float
    overnight_sessions: int
    total_plugged_after_target_minutes: float
    most_charged_device: Optional[str] = None
    habit_score: int
    highlights: List[str]
    contains_demo_data: bool


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    rule_key: str
    category: str
    priority: str
    title: str
    message: str
    evidence: Optional[dict] = None
    suggested_action: Optional[str] = None
    is_dismissed: bool
    is_demo: bool
    created_at: datetime


class AssistantAskRequest(BaseModel):
    question: str


class AssistantAskResponse(BaseModel):
    answer: str
    data_sources_used: List[str]
    suggested_followups: List[str]
    contains_demo_data: bool
