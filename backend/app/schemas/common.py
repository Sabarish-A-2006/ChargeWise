from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class MessageResponse(BaseModel):
    message: str
    detail: Optional[str] = None


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    database: str
    ml_model_loaded: bool
    ml_model_name: Optional[str] = None
    ml_is_synthetic: bool = False
    host_battery_available: bool = False
    smtp_configured: bool
    telegram_configured: bool
    web_push_configured: bool
    timestamp: datetime
    metadata: Optional[dict[str, Any]] = None
