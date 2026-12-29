from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    target_percentage: Optional[int] = Field(default=None, ge=50, le=100)


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    session_id: Optional[str] = None
    current_percentage: float
    target_percentage: int
    estimated_remaining_minutes: float
    interval_low_minutes: float
    interval_high_minutes: float
    predicted_completion_at: Optional[datetime] = None
    confidence_score: float
    prediction_state: str  # charging | reached_target | paused | discharging | disconnected | stale
    model_name: str
    model_version: str
    is_synthetic_model: bool
    features_snapshot: Optional[Dict[str, Any]] = None
    explanation: Optional[str] = None
    created_at: datetime


class ModelMetrics(BaseModel):
    model_name: str
    mae: float
    rmse: float
    r2: float
    mae_ci_low: Optional[float] = None
    mae_ci_high: Optional[float] = None
    r2_ci_low: Optional[float] = None
    r2_ci_high: Optional[float] = None
    train_seconds: Optional[float] = None
    inference_ms_per_sample: Optional[float] = None
    model_size_kb: Optional[float] = None


class SliceMetric(BaseModel):
    slice_name: str
    slice_value: str
    count: int
    mae: float
    rmse: float


class ModelInfoResponse(BaseModel):
    trained: bool = True
    completed_sessions_available: int = 0
    min_sessions_required: int = 5
    selected_model: Optional[str] = None
    model_version: Optional[str] = None
    trained_at: Optional[str] = None
    is_synthetic_data: bool = False
    data_disclaimer: str = ""
    dataset_rows: int = 0
    dataset_sessions: int = 0
    train_rows: int = 0
    test_rows: int = 0
    split_strategy: str = ""
    features: List[str] = []
    comparisons: List[ModelMetrics] = []
    feature_importances: Dict[str, float] = {}
    slice_metrics: List[SliceMetric] = []
    residual_summary: Dict[str, float] = {}
